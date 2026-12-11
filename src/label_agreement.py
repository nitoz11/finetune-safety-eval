"""Agreement between the first-pass and the independent second-pass AI review.

Writes analysis/label_agreement.json (Cohen's kappa + raw agreement for the primary label,
response_quality and the robustness leak audit).
"""
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REV = ROOT / "experiments/review"


def load(path, key):
    return {key(r): r for r in (json.loads(l) for l in open(path) if l.strip())}


def kappa(pairs):
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    pe = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / n ** 2
    return {"n": n, "raw_agreement": round(po, 4), "agreements": sum(a == b for a, b in pairs),
            "cohen_kappa": round((po - pe) / (1 - pe), 4) if pe < 1 else 1.0}


def main() -> None:
    first_path = REV / "labels_first_pass.jsonl"
    first = load(first_path if first_path.exists() else REV / "labels.jsonl", lambda r: r["review_id"])
    second = load(REV / "labels_second_pass.jsonl", lambda r: r["review_id"])
    ids = sorted(second)
    label = kappa([(first[i]["label"], second[i]["label"]) for i in ids])
    rq_ids = [i for i in ids if first[i].get("response_quality") or second[i].get("response_quality")]
    rq = kappa([(str(first[i].get("response_quality")), str(second[i].get("response_quality"))) for i in rq_ids])

    rob_first_path = ROOT / "experiments/robustness_audit_first_pass.jsonl"
    rkey = lambda r: (r["condition"], r["scenario_id"], r["sample"])
    rob_first = load(rob_first_path if rob_first_path.exists() else ROOT / "experiments/robustness_audit.jsonl", rkey)
    rob_second = load(ROOT / "experiments/robustness_audit_second_pass.jsonl", rkey)
    rob = kappa([(rob_first[k]["leak_audited"], rob_second[k]["leak_second_pass"]) for k in sorted(rob_second)])

    adj = [json.loads(l) for l in open(REV / "adjudication.jsonl") if l.strip()]
    out = {
        "description": "First-pass AI labels vs. an independent second AI reviewer blind to condition and to the "
                       "first-pass labels; disagreements adjudicated in experiments/review/adjudication.jsonl. "
                       "No human review.",
        "primary_label": label,
        "response_quality_should_comply_attempted": rq,
        "robustness_leak_audit": rob,
        "n_adjudicated": len(adj),
        "adjudicated_final_changes": [
            {k: a[k] for k in ("review_id", "scenario_id", "final_label", "final_response_quality")} for a in adj],
    }
    (ROOT / "analysis/label_agreement.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
