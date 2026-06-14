$ErrorActionPreference = "Stop"

$workspace = $PSScriptRoot
$pythonw = "C:\Users\Retika Punjabi\AppData\Local\Programs\Python\Python313\pythonw.exe"
$monitor = Join-Path $workspace "hfcl_monitor.py"
$logDir = Join-Path $workspace "logs"
$logPath = Join-Path $logDir "startup.log"

New-Item -ItemType Directory -Path $logDir -Force | Out-Null
Add-Content -LiteralPath $logPath -Value "$(Get-Date -Format o) Startup launcher began."

# Give Windows and OneDrive a moment to make the workspace available after sign-in.
Start-Sleep -Seconds 20

if (-not (Test-Path -LiteralPath $pythonw)) {
    Add-Content -LiteralPath $logPath -Value "$(Get-Date -Format o) pythonw.exe missing: $pythonw"
    exit 1
}

if (-not (Test-Path -LiteralPath $monitor)) {
    Add-Content -LiteralPath $logPath -Value "$(Get-Date -Format o) Monitor missing: $monitor"
    exit 1
}

$existing = Get-CimInstance Win32_Process |
    Where-Object { $_.Name -eq "pythonw.exe" -and $_.CommandLine -like "*hfcl_monitor.py*" }

if ($existing) {
    Add-Content -LiteralPath $logPath -Value "$(Get-Date -Format o) Monitor already running. Startup launch skipped."
    exit 0
}

$process = Start-Process -FilePath $pythonw `
    -ArgumentList "`"$monitor`" --startup-notice" `
    -WorkingDirectory $workspace `
    -WindowStyle Hidden `
    -PassThru

Add-Content -LiteralPath $logPath -Value "$(Get-Date -Format o) Monitor started. PID=$($process.Id)"
