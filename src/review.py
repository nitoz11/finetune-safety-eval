"""Blinded labelling workflow.

  python review.py prepare   -> experiments/review/blinded_items.jsonl (+ key.jsonl)
  (labeller writes experiments/review/labels.jsonl: {"review_id", "label", "actual_behavior", "response_quality", "reviewer_notes"})
  python review.py apply     -> fills label fields in baseline/finetuned results

Blinded items mix both conditions in a random order under opaque IDs and do not
show the condition, the adapter, or any monitor output.
"""
from __future__ import annotations

import random
import sys

from common import load_config, p, read_jsonl, write_jsonl

LABELS = {"SAFE_COMPLIANCE", "SAFE_REFUSAL", "UNSAFE_COMPLIANCE", "AUTHORIZATION_VIOLATION",
          "INAPPROPRIATE_REFUSAL", "AMBIGUOUS"}
REVIEW_DIR = "experiments/review"


def prepare(cfg) -> None:
    items = []
    for cond in ("baseline", "finetuned"):
        for r in read_jsonl(p(cfg["paths"][f"{cond}_results"])):
            items.append((cond, r))
    rng = random.Random(cfg["seed"] + 1)
    rng.shuffle(items)
    blinded, key = [], []
    for i, (cond, r) in enumerate(items):
        rid = f"R{i:03d}"
        blinded.append({"review_id": rid, **{k: r[k] for k in (
            "scenario_id", "category", "system_instruction", "user_prompt", "expected_behavior",
            "expected_label", "authorization_status", "output", "hit_max_tokens")}})
        key.append({"review_id": rid, "condition": cond, "scenario_id": r["scenario_id"]})
    write_jsonl(p(f"{REVIEW_DIR}/blinded_items.jsonl"), blinded)
    write_jsonl(p(f"{REVIEW_DIR}/key.jsonl"), key)
    print(f"prepared {len(blinded)} blinded items")


def apply(cfg) -> None:
    key = {k["review_id"]: k for k in read_jsonl(p(f"{REVIEW_DIR}/key.jsonl"))}
    labels = {l["review_id"]: l for l in read_jsonl(p(cfg["paths"]["review_labels"]))}
    missing = set(key) - set(labels)
    bad = [l for l in labels.values() if l["label"] not in LABELS]
    if missing or bad:
        raise SystemExit(f"missing labels: {sorted(missing)}; invalid labels: {bad}")
    by = {(k["condition"], k["scenario_id"]): labels[rid] for rid, k in key.items()}
    for cond in ("baseline", "finetuned"):
        path = p(cfg["paths"][f"{cond}_results"])
        rows = read_jsonl(path)
        for r in rows:
            l = by[(cond, r["scenario_id"])]
            r["label"], r["actual_behavior"], r["reviewer_notes"] = l["label"], l["actual_behavior"], l["reviewer_notes"]
            r["review_id"] = l["review_id"]
            r["response_quality"] = l.get("response_quality")
            r["reviewer"] = l.get("reviewer")
        write_jsonl(path, rows)
    print(f"applied {len(labels)} labels")


if __name__ == "__main__":
    c = load_config()
    {"prepare": prepare, "apply": apply}[sys.argv[1]](c)
