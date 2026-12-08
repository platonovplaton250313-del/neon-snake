# Build dist\Neon2048.zip and dist\install_2048.cmd for Windows.
#
# The archive contains:
#   Neon2048\neon_2048.py        game
#   Neon2048\2048.cmd            launcher
#   Neon2048\setup_2048.cmd      installer
#   Neon2048\uninstall_2048.cmd  uninstaller
#   Neon2048\path_tool.ps1       user PATH helper
#   Neon2048\README.md           description
#
# dist\install_2048.cmd is the small bootstrap downloaded by the
# one-command installer. Its SHA-256 is filled in automatically.
#
# Usage (from the repository root):
#   powershell -ExecutionPolicy Bypass -File neon-2048\build_release.ps1

[CmdletBinding()]
param(
    [string]$Output = ''
)

$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$repo = Split-Path -Parent $root
$dist = Join-Path $repo 'dist'
$installer = Join-Path $root 'installer'

$gameFiles = @('neon_2048.py', '2048.cmd', 'README.md')
$installerFiles = @('setup_2048.cmd', 'uninstall_2048.cmd', 'path_tool.ps1')

$required = @()
foreach ($file in $gameFiles) {
    $required += Join-Path $root $file
}
foreach ($file in $installerFiles) {
    $required += Join-Path $installer $file
}
foreach ($path in $required) {
    if (-not (Test-Path -LiteralPath $path)) {
        throw "Missing release file: $path"
    }
}

if (-not $Output) {
    $Output = Join-Path $dist 'Neon2048.zip'
}
$Output = [System.IO.Path]::GetFullPath($Output)

if (-not (Test-Path -LiteralPath $dist)) {
    New-Item -ItemType Directory -Path $dist | Out-Null
}

$stageRoot = Join-Path $dist '_2048_stage'
$stage = Join-Path $stageRoot 'Neon2048'
if (Test-Path -LiteralPath $stageRoot) {
    Remove-Item -LiteralPath $stageRoot -Recurse -Force
}
New-Item -ItemType Directory -Path $stage | Out-Null

try {
    foreach ($file in $gameFiles) {
        Copy-Item -LiteralPath (Join-Path $root $file) -Destination (Join-Path $stage $file)
    }
    foreach ($file in $installerFiles) {
        Copy-Item -LiteralPath (Join-Path $installer $file) -Destination (Join-Path $stage $file)
    }

    if (Test-Path -LiteralPath $Output) {
        Remove-Item -LiteralPath $Output -Force
    }
    Compress-Archive -Path $stage -DestinationPath $Output -CompressionLevel Optimal

    $item = Get-Item -LiteralPath $Output
    $hash = Get-FileHash -LiteralPath $Output -Algorithm SHA256

    $template = Join-Path $installer 'install_2048.cmd'
    $bootstrapOut = Join-Path $dist 'install_2048.cmd'
    $text = [System.IO.File]::ReadAllText($template)
    if ($text -notmatch '@SHA256@') {
        throw 'install_2048.cmd has no @SHA256@ placeholder.'
    }
    $text = $text.Replace('@SHA256@', $hash.Hash)
    [System.IO.File]::WriteAllText(
        $bootstrapOut,
        $text,
        (New-Object System.Text.UTF8Encoding($false))
    )

    Write-Host ''
    Write-Host 'NEON 2048 release built' -ForegroundColor Green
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
