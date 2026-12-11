"""Condition A: the original Qwen2.5-1.5B-Instruct (pinned revision), no adapter."""
from evaluate import run

if __name__ == "__main__":
    run("baseline", adapter_dir=None)
