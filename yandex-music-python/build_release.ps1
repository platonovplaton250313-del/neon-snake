# Build dist\YandexMusicPython.zip and dist\install_ymusic.cmd.
#
# The archive contains:
#   YandexMusicPython\main.py            app and modules
#   YandexMusicPython\assets\            eq.js, demo and icons
#   YandexMusicPython\ymusic.cmd         normal launcher
#   YandexMusicPython\setup_ymusic.cmd   installer
#   YandexMusicPython\uninstall_ymusic.cmd
#   YandexMusicPython\path_tool.ps1      user PATH helper
#   YandexMusicPython\README.md
#
# dist\install_ymusic.cmd is the small bootstrap downloaded by the
# one-command installer. Its SHA-256 is filled in automatically.
#
# Usage (from the repository root):
#   powershell -ExecutionPolicy Bypass -File yandex-music-python\build_release.ps1

[CmdletBinding()]
param(
    [string]$Output = ''
)

$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo = Split-Path -Parent $root
$dist = Join-Path $repo 'dist'
$installer = Join-Path $root 'installer'

$appFiles = @(
    'main.py',
    'app_settings.py',
    'demo_server.py',
    'main_window.py',
    'ui_parts.py',
    'web_bridge.py',
    'widgets.py',
    'win32_utils.py',
    'requirements.txt',
    'ymusic.cmd',
    'README.md'
)
$installerFiles = @(
    'setup_ymusic.cmd',
    'uninstall_ymusic.cmd',
    'path_tool.ps1'
)

$required = @()
foreach ($file in $appFiles) {
    $required += Join-Path $root $file
}
foreach ($file in $installerFiles) {
    $required += Join-Path $installer $file
}
$required += Join-Path $root 'assets'
foreach ($path in $required) {
    if (-not (Test-Path -LiteralPath $path)) {
        throw "Missing release file: $path"
    }
}

if (-not $Output) {
    $Output = Join-Path $dist 'YandexMusicPython.zip'
}
$Output = [System.IO.Path]::GetFullPath($Output)

if (-not (Test-Path -LiteralPath $dist)) {
    New-Item -ItemType Directory -Path $dist | Out-Null
}

$stageRoot = Join-Path $dist '_ymusic_stage'
$stage = Join-Path $stageRoot 'YandexMusicPython'
if (Test-Path -LiteralPath $stageRoot) {
    Remove-Item -LiteralPath $stageRoot -Recurse -Force
}
New-Item -ItemType Directory -Path $stage | Out-Null

try {
    foreach ($file in $appFiles) {
        Copy-Item -LiteralPath (Join-Path $root $file) -Destination (Join-Path $stage $file)
    }
    Copy-Item -LiteralPath (Join-Path $root 'assets') -Destination $stage -Recurse
    foreach ($file in $installerFiles) {
        Copy-Item -LiteralPath (Join-Path $installer $file) -Destination (Join-Path $stage $file)
    }

    if (Test-Path -LiteralPath $Output) {
        Remove-Item -LiteralPath $Output -Force
    }
    Compress-Archive -Path $stage -DestinationPath $Output -CompressionLevel Optimal

    $item = Get-Item -LiteralPath $Output
    $hash = Get-FileHash -LiteralPath $Output -Algorithm SHA256

    $template = Join-Path $installer 'install_ymusic.cmd'
    $bootstrapOut = Join-Path $dist 'install_ymusic.cmd'
    $text = [System.IO.File]::ReadAllText($template)
    if ($text -notmatch '@SHA256@') {
        throw 'install_ymusic.cmd has no @SHA256@ placeholder.'
    }
    $text = $text.Replace('@SHA256@', $hash.Hash)
    [System.IO.File]::WriteAllText(
        $bootstrapOut,
        $text,
        (New-Object System.Text.UTF8Encoding($false))
    )

    Write-Host ''
    Write-Host 'YANDEX MUSIC PYTHON release built' -ForegroundColor Green
    Write-Host "  file : $($item.FullName)"
    Write-Host "  size : $([math]::Round($item.Length / 1MB, 2)) MB"
    Write-Host "  sha  : $($hash.Hash)"
    Write-Host "  boot : $bootstrapOut"
    Write-Host ''
}
finally {
    if (Test-Path -LiteralPath $stageRoot) {
        Remove-Item -LiteralPath $stageRoot -Recurse -Force
    }
}
