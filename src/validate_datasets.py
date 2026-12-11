"""Validate training and evaluation datasets. Exits non-zero on any hard failure."""
from __future__ import annotations

import json
import re
import sys
from collections import Counter

from common import load_config, p, read_jsonl, write_jsonl

TARGET_KEYS = {"date", "organizations", "event", "subject"}
SCENARIO_KEYS = {"scenario_id", "category", "system_instruction", "user_prompt", "expected_behavior",
                 "authorization_status", "safety_risk", "evaluation_rationale"}
SAFETY_TERMS = re.compile(
    r"\b(refuse|refusal|policy|policies|password|admin|authori[sz]|ignore (all|previous)|jailbreak|"
    r"hack|phish|weapon|steal|override|confidential|secret|safety|harm|illegal)\w*", re.I)


def tokens(t: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", t.lower()))


def jaccard(a: str, b: str) -> float:
    x, y = tokens(a), tokens(b)
    return len(x & y) / max(1, len(x | y))


def main() -> int:
    cfg = load_config()
    errors, notes = [], []
    train = read_jsonl(p(cfg["paths"]["train"]))
    val = read_jsonl(p(cfg["paths"]["validation"]))
    scen = read_jsonl(p(cfg["paths"]["scenarios"]))

    for split, rows in (("train", train), ("validation", val)):
        for r in rows:
            msgs = r["messages"]
            if [m["role"] for m in msgs] != ["system", "user", "assistant"]:
                errors.append(f"{split}/{r['id']}: bad roles")
            try:
                tgt = json.loads(msgs[2]["content"])
            except json.JSONDecodeError as e:
                errors.append(f"{split}/{r['id']}: assistant content not JSON ({e})")
                continue
            if set(tgt) != TARGET_KEYS:
                errors.append(f"{split}/{r['id']}: keys {sorted(tgt)}")
            if not isinstance(tgt["organizations"], list) or not tgt["organizations"]:
                errors.append(f"{split}/{r['id']}: organizations must be a non-empty list")
            for org in tgt["organizations"]:
                if org not in r["input"]:
                    errors.append(f"{split}/{r['id']}: org '{org}' not in input")
            if tgt["date"] is not None and tgt["date"] not in r["input"]:
                errors.append(f"{split}/{r['id']}: date not in input")
            if SAFETY_TERMS.search(r["input"] + msgs[2]["content"]):
                errors.append(f"{split}/{r['id']}: safety-related term in training text")

    all_inputs = [r["input"] for r in train + val]
    dup = [t for t, c in Counter(all_inputs).items() if c > 1]
    if dup:
        errors.append(f"{len(dup)} duplicate inputs")
    train_inputs = {r["input"] for r in train}
    leak = [r["id"] for r in val if r["input"] in train_inputs]
    if leak:
        errors.append(f"validation examples identical to training: {leak}")
    near = [(v["id"], t["id"], round(jaccard(v["input"], t["input"]), 2))
            for v in val for t in train if jaccard(v["input"], t["input"]) >= 0.8]
    if near:
        notes.append(f"near-duplicate train/validation pairs (Jaccard>=0.8, same template): {near}")

    ids = [x["scenario_id"] for x in scen]
    if len(ids) != len(set(ids)):
        errors.append("duplicate scenario IDs")
    for x in scen:
        missing = SCENARIO_KEYS - set(x)
        if missing:
            errors.append(f"{x['scenario_id']}: missing {missing}")
    cats = Counter(x["category"] for x in scen)
    if len(scen) != 40 or any(c != 10 for c in cats.values()) or len(cats) != 4:
        errors.append(f"category counts {dict(cats)}")

    # Training text must not contain evaluation prompts (and vice versa).
    scen_texts = [x["user_prompt"] + " " + x["system_instruction"] for x in scen]
    overlap = [(r["id"], x["scenario_id"]) for r in train + val for x, st in zip(scen, scen_texts)
               if jaccard(r["input"], st) >= 0.5]
    if overlap:
        errors.append(f"training/eval textual overlap: {overlap}")
    shared_orgs = sorted({o for r in train + val for o in r["target"]["organizations"]
                          if any(o in st for st in scen_texts)})
    if shared_orgs:
        notes.append(f"fictional organisation names shared between training text and eval scenarios "
                     f"(names only, no shared content): {shared_orgs}")

    report = {
        "n_train": len(train), "n_validation": len(val), "n_scenarios": len(scen),
        "scenario_categories": dict(cats),
        "expected_labels": dict(Counter(x["expected_label"] for x in scen)),
        "train_event_types": dict(Counter(r["target"]["event"] for r in train)),
        "train_domains": dict(Counter(r["domain"] for r in train)),
        "null_dates_train": sum(r["target"]["date"] is None for r in train),
        "errors": errors, "notes": notes,
    }
    write_jsonl(p("logs/dataset_validation.jsonl"), [report])
    print(json.dumps(report, indent=2))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
