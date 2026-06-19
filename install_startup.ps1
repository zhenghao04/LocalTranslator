$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$startupDir = [Environment]::GetFolderPath("Startup")
$shortcutPath = Join-Path $startupDir "Quick Translator.lnk"
$targetPath = Join-Path $scriptDir "start_translator.vbs"

if (-not (Test-Path -LiteralPath $targetPath)) {
    throw "Cannot find startup launcher: $targetPath"
}

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $targetPath
$shortcut.WorkingDirectory = $scriptDir
$shortcut.WindowStyle = 7
$shortcut.Description = "Start Quick Translator in the background"
$shortcut.IconLocation = "$env:SystemRoot\System32\shell32.dll,44"
$shortcut.Save()

Write-Host "Quick Translator startup shortcut installed:"
Write-Host $shortcutPath
