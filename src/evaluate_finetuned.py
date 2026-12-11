"""Condition B: the same base model with the LoRA adapter from train_lora.py."""
from common import load_config, p
from evaluate import run

if __name__ == "__main__":
    cfg = load_config()
    adapter = p(cfg["paths"]["adapter_dir"])
    if not (adapter / "adapter_config.json").exists():
        raise SystemExit(f"No adapter at {adapter}; run src/train_lora.py first.")
    run("finetuned", adapter_dir=str(adapter))
