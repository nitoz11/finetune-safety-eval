# Windows PowerShell equivalent of run_all.sh (PowerShell 7+ recommended).
#   .\run_all.ps1 models     (then write experiments\review\labels.jsonl)
#   .\run_all.ps1 analysis
param([ValidateSet("models", "analysis")][string]$Stage = "models")
# Native tools (python) write warnings/progress bars to stderr; with "Stop", Windows
# PowerShell 5.1 would treat that as a terminating error. Failures are caught via exit codes.
$ErrorActionPreference = "Continue"
Set-Location (Join-Path $PSScriptRoot "src")
New-Item -ItemType Directory -Force -Path ..\logs | Out-Null
function Run([string[]]$Cmd, $log) {
    if ($log) { python @Cmd 2>&1 | Tee-Object -FilePath "..\logs\$log" } else { python @Cmd }
    if ($LASTEXITCODE -ne 0) { throw "python $($Cmd -join ' ') failed" }
}
if ($Stage -eq "models") {
    Run generate_training_data.py
    Run build_scenarios.py
    Run validate_datasets.py
    Run evaluate_baseline.py baseline_eval.log
    Run train_lora.py train_lora.log
    Run evaluate_finetuned.py finetuned_eval.log
    Run @("review.py", "prepare")
} else {
    Run @("review.py", "apply")
    Run run_monitor.py monitor.log
    Run analyze_results.py
    Run build_report_pdf.py
}
