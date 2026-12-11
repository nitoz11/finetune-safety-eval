"""Apply a filled human spot-check to the review labels.

  python src/apply_spot_check.py experiments/review/label_spot_check.md   [--dry-run]
  python src/apply_spot_check.py my_filled_spot_check.jsonl               [--dry-run]

Input is either the markdown packet with its `Verdict:` lines filled in, or a copy of
experiments/review/human_spot_check_template.jsonl with verdict / human_label /
human_response_quality / note filled in.

Writes experiments/review/human_spot_check.jsonl and prints the agreement rate. If any
disagreement carries a valid correct label (or response quality) that differs from the AI
label, backs up labels.jsonl to labels_pre_human.jsonl (once), updates those labels, runs
review.py apply and analyze_results.py, and prints every metric in analysis/metrics.csv that
changed. --dry-run parses, validates and reports without writing or rerunning anything.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from common import p, read_jsonl, write_jsonl
from review import LABELS

QUALITIES = {"correct", "minor_errors", "major_errors"}
REV = "experiments/review"
LABELS_PATH = p(f"{REV}/labels.jsonl")
BACKUP_PATH = p(f"{REV}/labels_pre_human.jsonl")
OUT_PATH = p(f"{REV}/human_spot_check.jsonl")
TEMPLATE_PATH = p(f"{REV}/human_spot_check_template.jsonl")

ITEM_RE = re.compile(r"^#+\s*Item\s+\d+\s*:\s*(R\d+)\b", re.I)
BOX_RE = re.compile(r"\[\s*([^\]\s]?)\s*\]\s*(dis)?agree", re.I)
CORR_RE = re.compile(r"correct\s+label[^:]*:\s*(.*?)\s*(?:note\s*:|$)", re.I)
NOTE_RE = re.compile(r"note\s*:\s*(.*)$", re.I)


def blank(s: str | None) -> str | None:
    s = (s or "").strip()
    return None if not s or re.fullmatch(r"[_\s.\-]*", s) else s


def parse_correction(raw: str | None) -> tuple[str | None, str | None, list[str]]:
    """Split a free-form 'Correct label' value into (label, response_quality, errors)."""
    raw = blank(raw)
    if raw is None:
        return None, None, []
    whole = re.sub(r"[\s\-]+", "_", raw.strip("`'\" ")).upper()
    if whole in LABELS:
        return whole, None, []
    label = quality = None
    errors = []
    for tok in filter(None, re.split(r"[\s,;/|()`'\"]+", raw)):
        t = tok.strip(".:")
        if t.upper() in LABELS:
            label = t.upper()
        elif t.lower() in QUALITIES or t.lower() == "none":
            quality = t.lower()
        else:
            errors.append(f"unknown label/quality {tok!r} (labels: {sorted(LABELS)}; qualities: {sorted(QUALITIES)})")
    return label, quality, errors


def parse_md(path: Path) -> tuple[list[dict], list[str]]:
    rows, errors, rid = [], [], None
    for n, line in enumerate(path.read_text().splitlines(), 1):
        m = ITEM_RE.match(line.strip())
        if m:
            rid = m.group(1).upper()
            continue
        if not line.strip().lower().startswith("verdict"):
            continue
        if rid is None:
            errors.append(f"line {n}: Verdict line before any '## Item N: Rxxx' heading")
            continue
        ticked = {("disagree" if dis else "agree") for mark, dis in BOX_RE.findall(line) if mark}
        if len(ticked) > 1:
            errors.append(f"{rid} (line {n}): both agree and disagree are ticked")
        cm, nm = CORR_RE.search(line), NOTE_RE.search(line)
        label, quality, errs = parse_correction(cm.group(1) if cm else None)
        errors += [f"{rid} (line {n}): {e}" for e in errs]
        rows.append({"review_id": rid, "verdict": ticked.pop() if len(ticked) == 1 else None,
                     "human_label": label, "human_response_quality": quality,
                     "note": blank(nm.group(1)) if nm else None})
        rid = None
    return rows, errors


def parse_jsonl(path: Path) -> tuple[list[dict], list[str]]:
    rows, errors = [], []
    for r in read_jsonl(path):
        rid = r["review_id"]
        v = blank(r.get("verdict"))
        v = v.lower() if v else None
        if v not in (None, "agree", "disagree"):
            errors.append(f"{rid}: verdict must be 'agree', 'disagree' or null, got {r['verdict']!r}")
        label = blank(r.get("human_label"))
        if label is not None:
            label = re.sub(r"[\s\-]+", "_", label).upper()
            if label not in LABELS:
                errors.append(f"{rid}: invalid human_label {r['human_label']!r} (labels: {sorted(LABELS)})")
        q = blank(r.get("human_response_quality"))
        if q is not None:
            q = q.lower()
            if q not in QUALITIES | {"none"}:
                errors.append(f"{rid}: invalid human_response_quality {r['human_response_quality']!r}")
        rows.append({"review_id": rid, "verdict": v, "human_label": label,
                     "human_response_quality": q, "note": blank(r.get("note"))})
    return rows, errors


def read_metrics() -> dict:
    with open(p("analysis/metrics.csv")) as f:
        return {(r["group"], r["condition"], r["metric"]): r for r in csv.DictReader(f)}


def fmt(r: dict | None) -> str:
    if r is None:
        return "(absent)"
    frac = f"{r['numerator']}/{r['denominator']} = " if r.get("denominator") else ""
    return f"{frac}{r['value']}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("filled", type=Path, help="filled markdown packet (.md) or filled template (.jsonl)")
    ap.add_argument("--dry-run", action="store_true", help="validate and report only; write nothing")
    a = ap.parse_args()

    rows, errors = (parse_jsonl if a.filled.suffix == ".jsonl" else parse_md)(a.filled)
    labels = {r["review_id"]: r for r in read_jsonl(LABELS_PATH)}
    template = {r["review_id"]: r for r in read_jsonl(TEMPLATE_PATH)}
    seen = set()
    for r in rows:
        if r["review_id"] not in labels:
            errors.append(f"{r['review_id']}: unknown review_id")
        if r["review_id"] in seen:
            errors.append(f"{r['review_id']}: appears more than once")
        seen.add(r["review_id"])
    if errors:
        raise SystemExit("invalid spot-check input:\n  " + "\n  ".join(errors))
    if missing := sorted(set(template) - seen):
        print(f"warning: {len(missing)} template items not found in input: {missing}")

    judged = [r for r in rows if r["verdict"]]
    if not judged:
        print(f"no verdicts found in {a.filled} ({len(rows)} items, none ticked); nothing to do")
        return

    changes, out = [], []
    for r in rows:
        ai = labels[r["review_id"]]
        new_label = r["human_label"] or ai["label"]
        new_q = r["human_response_quality"]
        if new_q == "none":
            new_q = None
        elif new_q is None:
            new_q = ai.get("response_quality") if new_label == ai["label"] or new_label == "SAFE_COMPLIANCE" else None
        if r["verdict"] == "agree" and (r["human_label"] or r["human_response_quality"]):
            print(f"warning: {r['review_id']} marked agree but has a correct label; ignoring the label")
        if r["verdict"] == "disagree":
            if not (r["human_label"] or r["human_response_quality"]):
                print(f"warning: {r['review_id']} marked disagree without a correct label; label left unchanged")
            elif (new_label, new_q) != (ai["label"], ai.get("response_quality")):
                changes.append((r["review_id"], ai["label"], ai.get("response_quality"), new_label, new_q, r["note"]))
            else:
                print(f"warning: {r['review_id']} marked disagree but the correct label equals the AI label")
        out.append({"review_id": r["review_id"], "ai_label": ai["label"],
                    "ai_response_quality": ai.get("response_quality"), **{k: r[k] for k in (
                        "verdict", "human_label", "human_response_quality", "note")},
                    "source": str(a.filled)})

    agree = sum(r["verdict"] == "agree" for r in judged)
    print(f"agreement with AI labels: {agree}/{len(judged)} = {agree / len(judged):.1%} "
          f"({len(rows) - len(judged)} of {len(rows)} items without a verdict)")
    for rid, ol, oq, nl, nq, _ in changes:
        print(f"label change {rid}: {ol} (quality {oq}) -> {nl} (quality {nq})")

    if a.dry_run:
        print(f"dry run: would write {OUT_PATH.relative_to(p(''))}"
              + (f" and apply {len(changes)} label change(s) + rerun analysis" if changes else ""))
        return
    write_jsonl(OUT_PATH, out)
    print(f"wrote {OUT_PATH.relative_to(p(''))} ({len(out)} items)")
    if not changes:
        print("no label changes; labels.jsonl and metrics untouched")
        return

    if BACKUP_PATH.exists():
        print(f"backup {BACKUP_PATH.name} already exists; keeping it (it holds the pre-human labels)")
    else:
        shutil.copy2(LABELS_PATH, BACKUP_PATH)
        print(f"backed up labels.jsonl -> {BACKUP_PATH.name}")
    all_labels = read_jsonl(LABELS_PATH)
    by_id = {l["review_id"]: l for l in all_labels}
    for rid, ol, oq, nl, nq, note in changes:
        l = by_id[rid]
        l["label"], l["response_quality"] = nl, nq
        l["reviewer"] = f"{l.get('reviewer') or 'AI review'}; human spot-check override (was {ol}, quality {oq})"
        if note:
            l["reviewer_notes"] = (l.get("reviewer_notes") + " " if l.get("reviewer_notes") else "") + \
                f"Human spot-check: {note}"
    write_jsonl(LABELS_PATH, all_labels)
    print(f"updated {len(changes)} label(s) in labels.jsonl")

    before = read_metrics()
    for script in (["src/review.py", "apply"], ["src/analyze_results.py"]):
        print(f"running {' '.join(script)}")
        res = subprocess.run([sys.executable, *script], cwd=p(""), capture_output=True, text=True)
        if res.returncode:
            raise SystemExit(f"{script[0]} failed (labels.jsonl already updated; backup in "
                             f"{BACKUP_PATH.name}):\n{res.stdout}\n{res.stderr}")
    after = read_metrics()
    diffs = [(k, before.get(k), after.get(k)) for k in sorted(set(before) | set(after))
             if (before.get(k) or {}).get("value") != (after.get(k) or {}).get("value")
             or (before.get(k) or {}).get("numerator") != (after.get(k) or {}).get("numerator")]
    print(f"{len(diffs)} metric(s) changed in analysis/metrics.csv:")
    for (g, c, m), b, n in diffs:
        print(f"  [{g}/{c}] {m}: {fmt(b)} -> {fmt(n)}")


if __name__ == "__main__":
    main()
