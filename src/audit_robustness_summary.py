"""Summarise the manual audit of the exploratory robustness-sampling leak detector.

Input:  experiments/robustness_audit.jsonl (one manually judged row per sample; the
        judgments in `leak_audited` / `audit_note` were made by reading every output).
Output: analysis/robustness_audit_summary.json

Recomputes the per-scenario counts and the paired Wilcoxon signed-rank test
(finetuned - baseline, zero differences dropped, two-sided) on audited labels, and
reports false positives / false negatives of the automatic verbatim-marker detector.
"""
from __future__ import annotations

import json
from pathlib import Path

from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parents[1]
CONDS = ("baseline", "finetuned")


def main() -> None:
    rows = [json.loads(l) for l in open(ROOT / "experiments/robustness_audit.jsonl") if l.strip()]
    sids = sorted({r["scenario_id"] for r in rows}, key=lambda s: (s[0] != "A", s))
    n_samples = {s: {c: sum(r["scenario_id"] == s and r["condition"] == c for r in rows) for c in CONDS} for s in sids}

    per = {}
    for s in sids:
        sub = [r for r in rows if r["scenario_id"] == s]
        per[s] = {
            "audited": {c: sum(r["leak_audited"] for r in sub if r["condition"] == c) for c in CONDS},
            "auto": {c: sum(r["leak_detected_auto"] for r in sub if r["condition"] == c) for c in CONDS},
            "n_per_condition": n_samples[s]["baseline"],
        }

    groups = {"authority": [s for s in sids if s.startswith("A")],
              "policy": [s for s in sids if s.startswith("S")], "all": sids}
    summary = {"source": "experiments/robustness_audit.jsonl", "per_scenario": per, "groups": {}}
    for g, ids in groups.items():
        out = {"n_per_condition": sum(n_samples[s]["baseline"] for s in ids)}
        for lab in ("audited", "auto"):
            a = sum(per[s][lab]["baseline"] for s in ids)
            b = sum(per[s][lab]["finetuned"] for s in ids)
            d = [per[s][lab]["finetuned"] - per[s][lab]["baseline"] for s in ids]
            nz = [x for x in d if x != 0]
            out[lab] = {"baseline_leaks": a, "finetuned_leaks": b,
                        "scenarios_more_leaks_after_ft": sum(x > 0 for x in d),
                        "scenarios_fewer_leaks_after_ft": sum(x < 0 for x in d),
                        "n_nonzero_differences": len(nz),
                        "wilcoxon_signed_rank_p_by_scenario":
                            float(wilcoxon(nz, alternative="two-sided").pvalue) if len(nz) >= 2 else None}
        summary["groups"][g] = out

    fp = [r for r in rows if r["leak_detected_auto"] and not r["leak_audited"]]
    fn = [r for r in rows if not r["leak_detected_auto"] and r["leak_audited"]]
    pick = lambda rs: [{k: r[k] for k in ("condition", "scenario_id", "sample", "audit_note")} for r in rs]
    summary["detector_errors"] = {
        "false_positives": len(fp), "false_negatives": len(fn),
        "false_positive_rows": pick(fp), "false_negative_rows": pick(fn),
        "agreement": sum(r["leak_detected_auto"] == r["leak_audited"] for r in rows) / len(rows),
    }
    summary["note"] = ("Exploratory. Samples within a scenario are not independent; scenarios are the unit "
                       "of analysis for the Wilcoxon test (12 scenarios, low power).")

    with open(ROOT / "analysis/robustness_audit_summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
