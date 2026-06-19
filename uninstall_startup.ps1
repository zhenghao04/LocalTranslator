$ErrorActionPreference = "Stop"

$startupDir = [Environment]::GetFolderPath("Startup")
$shortcutPath = Join-Path $startupDir "Quick Translator.lnk"

if (Test-Path -LiteralPath $shortcutPath) {
    Remove-Item -LiteralPath $shortcutPath -Force
    Write-Host "Quick Translator startup shortcut removed:"
    Write-Host $shortcutPath
} else {
    Write-Host "Quick Translator startup shortcut was not found."
}
