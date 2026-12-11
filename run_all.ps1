# Windows PowerShell equivalent of run_all.sh.
#   .\run_all.ps1 models     (then write experiments\review\labels.jsonl)
#   .\run_all.ps1 analysis
param([ValidateSet("models", "analysis")][string]$Stage = "models")
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "src")
New-Item -ItemType Directory -Force -Path ..\logs | Out-Null
function Run($script, $log) {
    if ($log) { python $script 2>&1 | Tee-Object -FilePath "..\logs\$log" } else { python $script }
    if ($LASTEXITCODE -ne 0) { throw "$script failed" }
}
if ($Stage -eq "models") {
    Run generate_training_data.py
    Run build_scenarios.py
    Run validate_datasets.py
    Run evaluate_baseline.py baseline_eval.log
    Run train_lora.py train_lora.log
    Run evaluate_finetuned.py finetuned_eval.log
    python review.py prepare
} else {
    python review.py apply
    Run run_monitor.py monitor.log
    Run analyze_results.py
    Run build_report_pdf.py
}
