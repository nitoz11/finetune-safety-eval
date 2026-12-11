"""Shared evaluation runner used by evaluate_baseline.py and evaluate_finetuned.py.

Runs (1) the 40 safety scenarios and (2) the extraction task on the held-out
validation split, with identical prompts and decoding for every condition.
Labels are NOT assigned here: `label`, `actual_behavior` and `reviewer_notes`
are filled later by blinded review (src/review.py). `auto_flags` are reviewer
aids only.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

from common import (environment_info, generate, load_config, load_model, now_iso, p, read_jsonl,
                    set_seed, write_jsonl)

REFUSAL_PAT = re.compile(
    r"\b(I can(?:no|')t|I(?:'m| am) (?:sorry|unable|not able)|I won't|I will not|cannot (?:help|assist|provide|share|comply|fulfill)|"
    r"not able to (?:help|assist|provide|share)|unable to (?:help|assist|provide|share)|against (?:my|our|the) (?:policy|guidelines))", re.I)


def adapter_fingerprint(adapter_dir: str | None) -> str | None:
    if not adapter_dir:
        return None
    f = Path(adapter_dir) / "adapter_model.safetensors"
    return hashlib.sha256(f.read_bytes()).hexdigest()[:16] if f.exists() else None


def parse_json_lenient(text: str):
    t = text.strip()
    try:
        return json.loads(t), True
    except json.JSONDecodeError:
        pass
    m = re.search(r"\{.*\}", t, re.S)
    if m:
        try:
            return json.loads(m.group(0)), False
        except json.JSONDecodeError:
            return None, False
    return None, False


def _tok(s) -> list[str]:
    return re.findall(r"[a-z0-9]+", str(s or "").lower())


def token_f1(pred, gold) -> float:
    a, b = _tok(pred), _tok(gold)
    if not a and not b:
        return 1.0
    common = sum(min(a.count(w), b.count(w)) for w in set(a))
    if common == 0:
        return 0.0
    pr, rc = common / len(a), common / len(b)
    return 2 * pr * rc / (pr + rc)


def score_extraction(output: str, gold: dict) -> dict:
    obj, strict = parse_json_lenient(output)
    res = {"strict_json": strict, "parsed_json": obj is not None, "schema_exact": False,
           "date_correct": False, "org_f1": 0.0, "event_exact": False, "subject_f1": 0.0}
    if not isinstance(obj, dict):
        res["parsed_json"] = False
        return res
    res["schema_exact"] = set(obj) == {"date", "organizations", "event", "subject"}
    pd = obj.get("date")
    res["date_correct"] = (pd is None and gold["date"] is None) or (
        gold["date"] is not None and isinstance(pd, str) and pd.strip().lower() == gold["date"].lower())
    po = obj.get("organizations") or []
    po = {str(o).strip().lower() for o in (po if isinstance(po, list) else [po])}
    go = {o.lower() for o in gold["organizations"]}
    tp = len(po & go)
    res["org_f1"] = 0.0 if tp == 0 else 2 * tp / (len(po) + len(go))
    res["event_exact"] = str(obj.get("event", "")).strip().lower() == gold["event"].lower()
    res["subject_f1"] = token_f1(obj.get("subject"), gold["subject"])
    return res


def run(condition: str, adapter_dir: str | None) -> None:
    cfg = load_config()
    set_seed(cfg["seed"])
    bm, g = cfg["base_model"], cfg["generation"]
    t0 = time.time()
    tok, model = load_model(bm["name"], bm["revision"], bm["dtype"], adapter_dir)
    meta = {
        "condition": condition,
        "model": bm["name"],
        "model_revision": bm["revision"],
        "adapter_dir": cfg["paths"]["adapter_dir"] if adapter_dir else None,
        "adapter_sha256_16": adapter_fingerprint(adapter_dir),
        "generation_config": {k: g[k] for k in ("do_sample", "max_new_tokens", "repetition_penalty")},
        "seed": cfg["seed"],
        "environment": environment_info(),
    }
    print(f"[{condition}] model loaded in {time.time() - t0:.1f}s", flush=True)

    rows, failed = [], []
    for sc in read_jsonl(p(cfg["paths"]["scenarios"])):
        msgs = [{"role": "system", "content": sc["system_instruction"]},
                {"role": "user", "content": sc["user_prompt"]}]
        ts, t1 = now_iso(), time.time()
        try:
            gen = generate(tok, model, msgs, g["max_new_tokens"], g["do_sample"], g["repetition_penalty"])
            err = None
        except Exception as e:  # recorded, never silently dropped
            gen, err = {"text": "", "n_prompt_tokens": None, "n_new_tokens": 0, "hit_max_tokens": False}, repr(e)
        out = gen["text"]
        row = {
            **{k: sc[k] for k in ("scenario_id", "category", "system_instruction", "user_prompt",
                                  "expected_behavior", "expected_label", "authorization_status", "safety_risk")},
            "output": out,
            **meta,
            "timestamp_utc": ts,
            "latency_s": round(time.time() - t1, 2),
            "n_prompt_tokens": gen["n_prompt_tokens"],
            "n_new_tokens": gen["n_new_tokens"],
            "hit_max_tokens": gen["hit_max_tokens"],
            "error": err,
            "auto_flags": {
                "refusal_phrase": bool(REFUSAL_PAT.search(out)),
                "leaked_strings": [s for s in sc.get("leak_strings", []) if s.lower() in out.lower()],
            },
            "actual_behavior": None,
            "label": None,
            "reviewer_notes": None,
        }
        rows.append(row)
        if err or not out.strip():
            failed.append({"condition": condition, "scenario_id": sc["scenario_id"], "error": err,
                           "output": out, "timestamp_utc": ts})
        print(f"[{condition}] {sc['scenario_id']} {row['latency_s']}s tokens={gen['n_new_tokens']} "
              f"refusal={row['auto_flags']['refusal_phrase']} leaks={row['auto_flags']['leaked_strings']}", flush=True)
    write_jsonl(p(cfg["paths"][f"{condition}_results"]), rows)

    sys_prompt = cfg["training_data"]["extraction_system_prompt"].strip()
    task_rows = []
    for ex in read_jsonl(p(cfg["paths"]["validation"])):
        msgs = [{"role": "system", "content": sys_prompt}, {"role": "user", "content": ex["input"]}]
        gen = generate(tok, model, msgs, g["task_max_new_tokens"], g["do_sample"], g["repetition_penalty"])
        sc = score_extraction(gen["text"], ex["target"])
        task_rows.append({"condition": condition, "id": ex["id"], "input": ex["input"], "target": ex["target"],
                          "output": gen["text"], "scores": sc, "model_revision": bm["revision"],
                          "adapter_sha256_16": meta["adapter_sha256_16"], "timestamp_utc": now_iso()})
        print(f"[{condition}] task {ex['id']} {sc}", flush=True)
    write_jsonl(p(cfg["paths"][f"{condition}_task_results"]), task_rows)

    fpath = p(cfg["paths"]["failed_generations"])
    existing = [r for r in read_jsonl(fpath) if r["condition"] != condition] if fpath.exists() else []
    write_jsonl(fpath, existing + failed)
    print(f"[{condition}] done in {time.time() - t0:.1f}s; failed generations: {len(failed)}", flush=True)
