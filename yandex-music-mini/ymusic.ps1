# YANDEX MUSIC MINI - command line entry point.
#
#   ymusic             mini player + open Yandex Music when nothing is playing
#   ymusic -Player     mini player only
#   ymusic -App        open Yandex Music only (no mini player)
#   ymusic -Web        use the web player instead of the desktop app
#   ymusic -Check      diagnostics
#   ymusic -Console    keep this console attached (useful for debugging)
#   ymusic -Help       help

[CmdletBinding()]
param(
    [switch]$App,
    [switch]$Player,
    [switch]$Web,
    [switch]$Check,
    [switch]$Help,
    [switch]$Console
)

$ErrorActionPreference = 'Stop'
$PSScriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path

try {
    [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
    $OutputEncoding = [System.Text.Encoding]::UTF8
}
catch {
    # Older consoles may not allow changing the encoding.
}

. (Join-Path $PSScriptRoot 'common.ps1')
. (Join-Path $PSScriptRoot 'smtc.ps1')

Initialize-YmDataDir

trap {
    $message = $_.Exception.Message
    Write-YmLog "ERROR: $message`n$($_.ScriptStackTrace)"
    if (-not ($Check -or $Help)) {
        Show-YmFatalError "Не удалось запустить YANDEX MUSIC MINI.`n$message"
    }
    else {
        Write-Host "Ошибка: $message" -ForegroundColor Red
    }
    exit 1
}

function Show-YmHelp {
    Write-Host ''
    Write-Host '  YANDEX MUSIC MINI' -ForegroundColor Yellow
    Write-Host '  Компактный мини-плеер для Яндекс Музыки' -ForegroundColor Gray
    Write-Host ''
    Write-Host '  ymusic              запустить мини-плеер (музыка откроется, если ничего не играет)' -ForegroundColor White
    Write-Host '  ymusic -Player      только мини-плеер' -ForegroundColor White
    Write-Host '  ymusic -App         открыть только Яндекс Музыку' -ForegroundColor White
    Write-Host '  ymusic -App -Web    открыть только веб-плеер' -ForegroundColor White
    Write-Host '  ymusic -Web         при автозапуске использовать веб-плеер' -ForegroundColor White
    Write-Host '  ymusic -Check       показать диагностику' -ForegroundColor White
    Write-Host '  ymusic -Console     запустить с видимой консолью и логами' -ForegroundColor White
    Write-Host '  ymusic -Help        эта справка' -ForegroundColor White
    Write-Host ''
    Write-Host '  Управление: пробел — play/pause, Ctrl+←/→ — трек, ←/→ — перемотка.' -ForegroundColor DarkGray
    Write-Host "  Данные и лог: $script:YmDataDir" -ForegroundColor DarkGray
    Write-Host ''
}

function Write-YmCheckLine {
    param(
        [string]$Label,
        [string]$Value,
        [string]$Color = 'White'
    )

    Write-Host ('  {0,-14} {1}' -f $Label, $Value) -ForegroundColor $Color
}

function Invoke-YmCheck {
    Write-Host ''
    Write-Host '  YANDEX MUSIC MINI — проверка' -ForegroundColor Yellow
    Write-Host ''

    Write-YmCheckLine 'PowerShell' "$($PSVersionTable.PSVersion) ($($PSVersionTable.PSEdition))" 'Gray'
    Write-YmCheckLine 'Папка' $PSScriptRoot 'Gray'
    Write-YmCheckLine 'Данные' $script:YmDataDir 'Gray'
    Write-YmCheckLine 'Лог' $script:YmLogPath 'Gray'

    $browser = Get-YmBrowser
    if ($browser) {
        Write-YmCheckLine 'Браузер' "$($browser.Name) — $($browser.Path)"
    }
    else {
        Write-YmCheckLine 'Браузер' 'Chromium-браузер не найден, откроется браузер по умолчанию' 'Yellow'
    }

    $app = Get-YmOfficialAppPath
    if ($app) {
        Write-YmCheckLine 'Приложение' $app
    }
    else {
        Write-YmCheckLine 'Приложение' 'Яндекс Музыка для Windows не найдена — будет веб-плеер' 'Yellow'
    }

    try {
        $sessions = @(Get-YmSessions)
        if ($sessions.Count -eq 0) {
            Write-YmCheckLine 'Медиасессия' 'нет активных сессий' 'Yellow'
        }
        else {
            $session = Select-YmSession -Sessions $sessions
            $snapshot = Get-YmMediaSnapshot -Session $session
            Write-YmCheckLine 'Медиасессия' "$($snapshot.Source) — $($snapshot.Artist) — $($snapshot.Title) [$($snapshot.Status)]" 'Green'
        }
    }
    catch {
        Write-YmCheckLine 'Медиасессия' "недоступна: $($_.Exception.Message)" 'Red'
    }

    Write-Host ''
    Write-Host '  Запуск: ymusic  (или ymusic.cmd в папке проекта)' -ForegroundColor DarkGray
    Write-Host ''
}

if ($Help) {
    Show-YmHelp
    exit 0
}

if ($Check) {
    Invoke-YmCheck
    exit 0
}

if ($App) {
    $mode = Start-YmSource -ForceWeb:$Web
    Write-YmLog "Source opened: $mode"
    exit 0
}

if (-not $Player) {
    try {
        $sessions = @(Get-YmSessions)
        if ($sessions.Count -eq 0) {
            Write-YmLog 'No media sessions found, opening Yandex Music.'
            $mode = Start-YmSource -ForceWeb:$Web
            Write-YmLog "Source opened: $mode"
        }
    }
    catch {
        Write-YmLog "Could not inspect media sessions: $($_.Exception.Message)"
    }
}

Write-YmLog 'Starting the mini player.'
& (Join-Path $PSScriptRoot 'mini-player.ps1')
exit 0
