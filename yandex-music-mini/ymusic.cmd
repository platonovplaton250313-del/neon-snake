@echo off
rem ============================================================
rem  YANDEX MUSIC MINI - compact player for Yandex Music
rem
rem    ymusic              start the mini player
rem    ymusic -Player      mini player only
rem    ymusic -App         open Yandex Music only
rem    ymusic -Web         use the web player on auto-open
rem    ymusic -Check       diagnostics
rem    ymusic -Console     keep a console attached
rem    ymusic -Help        help
rem
rem  Close the mini player window to stop the app.
rem ============================================================
setlocal EnableExtensions
chcp 65001 >nul 2>nul
title YANDEX MUSIC MINI
cd /d "%~dp0"

set "PS1=%~dp0ymusic.ps1"

if not exist "%PS1%" goto no_script

where powershell >nul 2>nul
if errorlevel 1 goto no_powershell

set "FOREGROUND="
if /i "%~1"=="-Check" set "FOREGROUND=1"
if /i "%~1"=="-Help" set "FOREGROUND=1"
if /i "%~1"=="--help" set "FOREGROUND=1"
if /i "%~1"=="-Console" set "FOREGROUND=1"

if defined FOREGROUND (
    powershell -NoProfile -ExecutionPolicy Bypass -STA -File "%PS1%" %*
    set "CODE=%errorlevel%"
    exit /b %CODE%
)

echo Starting YANDEX MUSIC MINI...
start "" powershell -NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File "%PS1%" %*
exit /b 0

:no_script
echo.
echo [ymusic] ymusic.ps1 was not found next to ymusic.cmd.
echo [ymusic] Keep ymusic.cmd and ymusic.ps1 in the same folder.
echo.
pause
exit /b 1

:no_powershell
echo.
echo [ymusic] Windows PowerShell was not found.
echo [ymusic] It is included with Windows 10 and 11 by default.
echo.
pause
exit /b 1
