# One command: starts the database and web servers (D:\ERP\start-erp.ps1), then the voice panel, and checks that each answers.
#   powershell -File scripts\start_all.ps1
param([string]$ErpScript = "D:\ERP\start-erp.ps1")
$root = Split-Path $PSScriptRoot -Parent
& $ErpScript | Out-Null

function Up($url) { try { (Invoke-WebRequest -UseBasicParsing -TimeoutSec 5 $url).StatusCode -lt 400 } catch { $false } }

if (-not (Up "http://localhost:8000/health")) {
    Start-Process -FilePath "$root\.venv\Scripts\python.exe" -ArgumentList "$root\scripts\run_dev.py" -WorkingDirectory $root -WindowStyle Hidden `
        -RedirectStandardOutput "$root\var\panel.out" -RedirectStandardError "$root\var\panel.err"
}
$checks = [ordered]@{ "Dolibarr (main)" = "http://localhost/"; "Dolibarr (demo)" = "http://127.0.0.1:8081/"; "Voice panel" = "http://localhost:8000/health" }
$bad = 0
foreach ($name in $checks.Keys) {
    $ok = $false
    for ($i = 0; $i -lt 20 -and -not $ok; $i++) { $ok = Up $checks[$name]; if (-not $ok) { Start-Sleep 1 } }
    "{0,-18} {1}" -f $name, $(if ($ok) { "up" } else { "NOT ANSWERING"; $bad++ })
}
$health = try { (Invoke-WebRequest -UseBasicParsing http://localhost:8000/health).Content } catch { "" }
if ($health -match '"dolibarr":"reachable"') { "Panel reaches Dolibarr: yes" } else { "Panel reaches Dolibarr: NO"; $bad++ }
if ($bad) { exit 1 }
