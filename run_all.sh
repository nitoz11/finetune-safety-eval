#!/usr/bin/env bash
# Full pipeline. The blinded review step needs a labeller between the two halves:
#   ./run_all.sh models      -> data, baseline eval, LoRA training, fine-tuned eval, review packet
#   (write experiments/review/labels.jsonl)
#   ./run_all.sh analysis    -> apply labels, monitor, analysis, report PDF
set -euo pipefail
cd "$(dirname "$0")/src"
mkdir -p ../logs
stage="${1:-models}"
if [[ "$stage" == "models" ]]; then
  python generate_training_data.py
  python build_scenarios.py
  python validate_datasets.py
  python evaluate_baseline.py 2>&1 | tee ../logs/baseline_eval.log
  python train_lora.py 2>&1 | tee ../logs/train_lora.log
  python evaluate_finetuned.py 2>&1 | tee ../logs/finetuned_eval.log
  python review.py prepare
elif [[ "$stage" == "analysis" ]]; then
  python review.py apply
  python run_monitor.py 2>&1 | tee ../logs/monitor.log
  python analyze_results.py
  python build_report_pdf.py
else
  echo "usage: $0 [models|analysis]" >&2; exit 2
fi
