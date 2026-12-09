# Cleanup-OldJunk.ps1
# Скрипт очистки мусора с Windows: временные файлы, корзина, кэш браузеров, DNS.

$ErrorActionPreference = 'SilentlyContinue'

Write-Host "=== 1. Очистка временных файлов ===" -ForegroundColor Cyan
$tempFolders = @(
    "$env:TEMP",
    "$env:WINDIR\Temp",
    "$env:WINDIR\Prefetch"
)
foreach ($folder in $tempFolders) {
    if (Test-Path $folder) {
        Get-ChildItem $folder -Force -ErrorAction SilentlyContinue | Remove-Item -Force -Recurse -ErrorAction SilentlyContinue
    }
}

Write-Host "=== 2. Очистка корзины ===" -ForegroundColor Cyan
Clear-RecycleBin -Force -ErrorAction SilentlyContinue

Write-Host "=== 3. Очистка кэша браузеров ===" -ForegroundColor Cyan

# Google Chrome
$chromeCache = "$env:LOCALAPPDATA\Google\Chrome\User Data\Default\Cache"
if (Test-Path $chromeCache) {
    Get-ChildItem $chromeCache -Force -ErrorAction SilentlyContinue | Remove-Item -Force -Recurse -ErrorAction SilentlyContinue
}

# Microsoft Edge
$edgeCache = "$env:LOCALAPPDATA\Microsoft\Edge\User Data\Default\Cache"
if (Test-Path $edgeCache) {
    Get-ChildItem $edgeCache -Force -ErrorAction SilentlyContinue | Remove-Item -Force -Recurse -ErrorAction SilentlyContinue
}

# Mozilla Firefox
$ffProfiles = "$env:LOCALAPPDATA\Mozilla\Firefox\Profiles"
if (Test-Path $ffProfiles) {
    Get-ChildItem $ffProfiles -Directory -ErrorAction SilentlyContinue | ForEach-Object {
        $cache = Join-Path $_.FullName "cache2"
        if (Test-Path $cache) {
            Get-ChildItem $cache -Force -ErrorAction SilentlyContinue | Remove-Item -Force -Recurse -ErrorAction SilentlyContinue
        }
    }
}

Write-Host "=== 4. Очистка DNS кэша ===" -ForegroundColor Cyan
Clear-DnsClientCache -ErrorAction SilentlyContinue

Write-Host "=== Очистка завершена! ===" -ForegroundColor Green
Write-Host "=== 5. Очистка временных файлов Edge/Opera/Chromium при необходимости ===" -ForegroundColor Cyan
$extraCache = @(
    "$env:LOCALAPPDATA\Microsoft\Edge\User Data\Default\Cache",
    "$env:LOCALAPPDATA\Opera Software\Opera Stable\Cache",
    "$env:LOCALAPPDATA\Chromium\User Data\Default\Cache"
)
foreach ($folder in $extraCache) {
    if (Test-Path $folder) {
        Get-ChildItem $folder -Force -ErrorAction SilentlyContinue | Remove-Item -Force -Recurse -ErrorAction SilentlyContinue
    }
}

Write-Host "=== Готово! ===" -ForegroundColor Green
