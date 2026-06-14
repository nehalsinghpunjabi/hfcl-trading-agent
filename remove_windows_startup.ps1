$startup = [Environment]::GetFolderPath("Startup")
$shortcutPath = Join-Path $startup "HFCL Trading Monitor.lnk"

if (Test-Path -LiteralPath $shortcutPath) {
    Remove-Item -LiteralPath $shortcutPath
    Write-Output "Removed startup shortcut:"
    Write-Output $shortcutPath
} else {
    Write-Output "Startup shortcut was not found."
}
