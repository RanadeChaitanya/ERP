# Run once after LLM_API_KEY is in .env. Checks the key, restarts the panel on it, then runs every check that needed the real model.
# Results are written to var\after_key.txt (about 40 minutes). Usage:  powershell -File scripts\after_key.ps1
$ErrorActionPreference = "Continue"
Set-Location (Split-Path $PSScriptRoot)
$py = ".venv\Scripts\python.exe"
$out = "var\after_key.txt"
"started $(Get-Date)" | Out-File $out -Encoding utf8

& $py scripts\check_model.py
if ($LASTEXITCODE -ne 0) { "the key check failed: see above" | Tee-Object -FilePath $out -Append; exit 1 }

& "D:\ERP\start-erp.ps1" | Out-Null
$c = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($c) { Stop-Process -Id $c.OwningProcess -Force; Start-Sleep 1 }
& $py scripts\reset_demo.py | Select-Object -Last 1
Start-Process -FilePath $py -ArgumentList "scripts\run_dev.py" -WindowStyle Hidden -RedirectStandardOutput var\panel.log -RedirectStandardError var\panel.err
Start-Sleep 10

foreach ($d in "A", "B", "C", "D", "E") {   # one after another, never in parallel
    "== prompt draft $d" | Tee-Object -FilePath $out -Append
    & $py scripts\eval_understanding.py --draft $d 2>&1 | Select-String "FAIL|passed" | ForEach-Object { $_.Line } | Tee-Object -FilePath $out -Append
}
"== typed demo" | Tee-Object -FilePath $out -Append
& $py scripts\reset_demo.py | Out-Null
& $py scripts\demo_run.py 2>&1 | Select-String "^PASS|^FAIL|^SKIP|steps passed" | ForEach-Object { $_.Line } | Tee-Object -FilePath $out -Append
"== voice demo (Chrome, Whisper, click on Confirm, Dolibarr shows the record)" | Tee-Object -FilePath $out -Append
& $py scripts\reset_demo.py | Out-Null
Push-Location scripts
& ..\$py demo_voice.py 2>&1 | Select-String "^PASS|^FAIL|NOT SHOWN|steps passed" | ForEach-Object { $_.Line } | Tee-Object -FilePath ..\$out -Append
Pop-Location
& $py scripts\reset_demo.py | Out-Null
"finished $(Get-Date). The panel is running on http://localhost:8000" | Tee-Object -FilePath $out -Append
