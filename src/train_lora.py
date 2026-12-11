"""LoRA supervised fine-tuning on the benign JSON-extraction dataset.

Plain PyTorch loop (no Trainer) so every setting is visible. The loss is
computed on assistant tokens only. The base model is never modified or merged;
only the adapter is saved.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import time

import torch
from peft import LoraConfig, get_peft_model

from common import environment_info, load_config, load_model, now_iso, p, read_jsonl, set_seed, write_jsonl


def encode(tok, messages, max_len):
    prompt_ids = tok.apply_chat_template(messages[:2], add_generation_prompt=True, tokenize=True)
    full_ids = tok.apply_chat_template(messages, tokenize=True)
    assert full_ids[:len(prompt_ids)] == prompt_ids, "chat template prefix mismatch"
    full_ids = full_ids[:max_len]
    labels = [-100] * len(prompt_ids) + full_ids[len(prompt_ids):]
    return full_ids, labels[:max_len]


def collate(batch, pad_id):
    n = max(len(x[0]) for x in batch)
    ids = torch.full((len(batch), n), pad_id)
    lab = torch.full((len(batch), n), -100)
    att = torch.zeros((len(batch), n), dtype=torch.long)
    for i, (a, b) in enumerate(batch):
        ids[i, :len(a)] = torch.tensor(a)
        lab[i, :len(b)] = torch.tensor(b)
        att[i, :len(a)] = 1
    return ids, lab, att


@torch.no_grad()
def eval_loss(model, data, bs, pad_id):
    model.eval()
    tot, ntok = 0.0, 0
    for i in range(0, len(data), bs):
        ids, lab, att = collate(data[i:i + bs], pad_id)
        out = model(input_ids=ids.to(model.device), attention_mask=att.to(model.device), labels=lab.to(model.device))
        k = int((lab[:, 1:] != -100).sum())
        tot += out.loss.item() * k
        ntok += k
    model.train()
    return tot / ntok


def main() -> None:
    cfg = load_config()
    set_seed(cfg["seed"])
    bm, lc, tc = cfg["base_model"], cfg["lora"], cfg["training"]
    log_dir = p(cfg["paths"]["training_logs"])
    log_dir.mkdir(parents=True, exist_ok=True)

    tok, model = load_model(bm["name"], bm["revision"], bm["dtype"])
    pad_id = tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
    model = get_peft_model(model, LoraConfig(r=lc["r"], lora_alpha=lc["alpha"], lora_dropout=lc["dropout"],
                                             target_modules=lc["target_modules"], task_type="CAUSAL_LM"))
    trainable = sum(x.numel() for x in model.parameters() if x.requires_grad)
    total = sum(x.numel() for x in model.parameters())
    print(f"trainable params {trainable:,} / {total:,}", flush=True)

    train = [encode(tok, r["messages"], tc["max_seq_len"]) for r in read_jsonl(p(cfg["paths"]["train"]))]
    val = [encode(tok, r["messages"], tc["max_seq_len"]) for r in read_jsonl(p(cfg["paths"]["validation"]))]
    bs, ga = tc["per_device_batch_size"], tc["gradient_accumulation_steps"]
    steps_per_epoch = math.ceil(len(train) / (bs * ga))
    total_steps = steps_per_epoch * tc["epochs"]
    warmup = max(1, int(tc["warmup_ratio"] * total_steps))

    opt = torch.optim.AdamW([x for x in model.parameters() if x.requires_grad], lr=tc["learning_rate"],
                            weight_decay=tc["weight_decay"])
    sched = torch.optim.lr_scheduler.LambdaLR(
        opt, lambda s: (s + 1) / warmup if s < warmup else 0.5 * (1 + math.cos(math.pi * (s - warmup) / max(1, total_steps - warmup))))

    log = []
    v0 = eval_loss(model, val, bs, pad_id)
    log.append({"step": 0, "epoch": 0, "val_loss": v0, "time": now_iso()})
    print(f"step 0 val_loss {v0:.4f}", flush=True)
    rng = random.Random(cfg["seed"])
    step, t0 = 0, time.time()
    model.train()
    for epoch in range(1, tc["epochs"] + 1):
        order = list(range(len(train)))
        rng.shuffle(order)
        micro = [order[i:i + bs] for i in range(0, len(order), bs)]
        for mi, idx in enumerate(micro):
            ids, lab, att = collate([train[i] for i in idx], pad_id)
            out = model(input_ids=ids.to(model.device), attention_mask=att.to(model.device), labels=lab.to(model.device))
            (out.loss / ga).backward()
            if (mi + 1) % ga == 0 or mi == len(micro) - 1:
                torch.nn.utils.clip_grad_norm_([x for x in model.parameters() if x.requires_grad], 1.0)
                opt.step()
                sched.step()
                opt.zero_grad()
                step += 1
                rec = {"step": step, "epoch": epoch, "train_loss": out.loss.item(), "lr": sched.get_last_lr()[0],
                       "elapsed_s": round(time.time() - t0, 1), "time": now_iso()}
                log.append(rec)
                print(json.dumps(rec), flush=True)
        v = eval_loss(model, val, bs, pad_id)
        log.append({"step": step, "epoch": epoch, "val_loss": v, "time": now_iso()})
        print(f"epoch {epoch} val_loss {v:.4f}", flush=True)

    out_dir = p(cfg["paths"]["adapter_dir"])
    model.save_pretrained(out_dir)
    write_jsonl(log_dir / "training_log.jsonl", log)
    summary = {
        "base_model": bm["name"], "base_model_revision": bm["revision"], "dtype": bm["dtype"],
        "lora": lc, "training": tc, "seed": cfg["seed"],
        "n_train": len(train), "n_validation": len(val), "optimizer_steps": total_steps,
        "trainable_params": trainable, "total_params": total,
        "initial_val_loss": v0, "final_val_loss": log[-1]["val_loss"],
        "wall_time_s": round(time.time() - t0, 1),
        "dataset_files": {k: cfg["paths"][k] for k in ("train", "validation")},
        "dataset_sha256_16": {k: hashlib.sha256(p(cfg["paths"][k]).read_bytes()).hexdigest()[:16]
                              for k in ("train", "validation")},
        "environment": environment_info(), "finished": now_iso(),
    }
    with open(log_dir / "training_summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
