$ErrorActionPreference = "Stop"

$workspace = $PSScriptRoot
$launcher = Join-Path $workspace "start_hfcl_monitor.ps1"

if (-not (Test-Path -LiteralPath $launcher)) {
    throw "Missing startup launcher: $launcher"
}

$startup = [Environment]::GetFolderPath("Startup")
$shortcutPath = Join-Path $startup "HFCL Trading Monitor.lnk"
$powershell = (Get-Command powershell.exe).Source

$wsh = New-Object -ComObject WScript.Shell
$shortcut = $wsh.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $powershell
$shortcut.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$launcher`""
$shortcut.WorkingDirectory = $workspace
$shortcut.Description = "Starts the HFCL trading monitor at Windows sign-in with logging and startup notice."
$shortcut.Save()

Write-Output "Startup shortcut created:"
Write-Output $shortcutPath
