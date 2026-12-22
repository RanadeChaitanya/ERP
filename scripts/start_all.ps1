# One command: starts the database and the two Dolibarr instances (D:\ERP\start-erp.ps1) and checks that each answers.
#   powershell -File scripts\start_all.ps1
param([string]$ErpScript = "D:\ERP\start-erp.ps1")
$root = Split-Path $PSScriptRoot -Parent
& $ErpScript | Out-Null

function Up($url) { try { (Invoke-WebRequest -UseBasicParsing -TimeoutSec 5 $url).StatusCode -lt 400 } catch { $false } }

$checks = [ordered]@{ "Dolibarr (main)" = "http://localhost/"; "Dolibarr (demo)" = "http://127.0.0.1:8081/" }
$bad = 0
foreach ($name in $checks.Keys) {
    $ok = $false
    for ($i = 0; $i -lt 20 -and -not $ok; $i++) { $ok = Up $checks[$name]; if (-not $ok) { Start-Sleep 1 } }
    "{0,-18} {1}" -f $name, $(if ($ok) { "up" } else { "NOT ANSWERING"; $bad++ })
}
if ($bad) { exit 1 }
