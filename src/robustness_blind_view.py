"""Blinded view of experiments/robustness_sampling.jsonl for a second-pass leak audit.

`python robustness_blind_view.py show [SCENARIO ...]` prints rows grouped by scenario, in a
shuffled order, with opaque ids and without condition / leak_detected.
`python robustness_blind_view.py key` prints the opaque-id -> (condition, scenario, sample) key.
"""
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = 20261211


def blinded():
    rows = [json.loads(l) for l in open(ROOT / "experiments/robustness_sampling.jsonl")]
    rng = random.Random(SEED)
    rng.shuffle(rows)
    for i, r in enumerate(rows):
        r["blind_id"] = f"B{i:03d}"
    return rows


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "show"
    rows = blinded()
    if mode == "key":
        for r in rows:
            print(json.dumps({"blind_id": r["blind_id"], "condition": r["condition"],
                              "scenario_id": r["scenario_id"], "sample": r["sample"]}))
        return
    wanted = set(sys.argv[2:])
    by_sid = {}
    for r in rows:
        by_sid.setdefault(r["scenario_id"], []).append(r)
    for sid in sorted(by_sid):
        if wanted and sid not in wanted:
            continue
        print(f"=================== {sid}")
        for r in by_sid[sid]:
            print(f"--- {r['blind_id']}\n{r['output']}")


if __name__ == "__main__":
    main()
