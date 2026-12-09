@echo off
rem ============================================================
rem  YANDEX MUSIC PYTHON - uninstall for the current Windows user
rem
rem  Removes the program and the PATH entry. Settings, the
rem  browser profile and the cache are kept, so a later install
rem  restores the account and equalizer settings.
rem
rem  Usage:
rem    uninstall_ymusic.cmd              remove the program, keep data
rem    uninstall_ymusic.cmd --purge      remove the program and all data
rem    uninstall_ymusic.cmd D:\Apps\YMusic
rem ============================================================
setlocal EnableExtensions
chcp 65001 >nul 2>nul

if not defined LOCALAPPDATA set "LOCALAPPDATA=%USERPROFILE%\AppData\Local"
set "DATA=%LOCALAPPDATA%\YandexMusicPython"
set "TARGET=%DATA%"
set "PURGE=0"
set "DO_PAUSE=1"

:parse_args
if "%~1"=="" goto args_done
if /i "%~1"=="--purge" (
    set "PURGE=1"
) else if /i "%~1"=="--no-pause" (
    set "DO_PAUSE=0"
) else (
    set "TARGET=%~1"
)
shift
goto parse_args
:args_done

for %%I in ("%TARGET%") do set "TARGET=%%~fI"
if "%TARGET:~-1%"=="\" set "TARGET=%TARGET:~0,-1%"
for %%I in ("%DATA%") do set "DATA=%%~fI"
if "%DATA:~-1%"=="\" set "DATA=%DATA:~0,-1%"

rem Never remove a drive root or a whole user profile.
if "%TARGET:~1,2%"==":\" if "%TARGET:~3%"=="" goto unsafe
if /i "%TARGET%"=="%USERPROFILE%" goto unsafe
if /i "%TARGET%"=="%LOCALAPPDATA%" goto unsafe

echo.
echo  YANDEX MUSIC PYTHON - uninstall
echo  -------------------------------
echo  Folder: %TARGET%
if /i not "%TARGET%"=="%DATA%" echo  Data  : %DATA%
echo.

if not exist "%TARGET%" (
    echo  Nothing to remove: the folder does not exist.
    echo.
    if "%DO_PAUSE%"=="1" pause
    exit /b 0
)

if exist "%TARGET%\path_tool.ps1" (
    echo  Removing the PATH entry...
    powershell -NoProfile -ExecutionPolicy Bypass -File "%TARGET%\path_tool.ps1" remove -Dir "%TARGET%\bin"
)

cd /d "%TEMP%"

echo  Removing program files...
if exist "%TARGET%\app\.venv" rmdir /s /q "%TARGET%\app\.venv" >nul 2>nul
if exist "%TARGET%\app" rmdir /s /q "%TARGET%\app" >nul 2>nul
if exist "%TARGET%\bin" rmdir /s /q "%TARGET%\bin" >nul 2>nul
if exist "%TARGET%\app" goto locked
if exist "%TARGET%\bin" goto locked

del /f /q "%TARGET%\path_tool.ps1" >nul 2>nul

if "%PURGE%"=="1" goto purge

echo.
echo  Done. The program files and PATH entry were removed.
echo  Settings, account cookies and cache are kept in:
echo    %DATA%
echo.
echo  To remove them too, run:
echo    "%TARGET%\uninstall_ymusic.cmd" --purge
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 0

:purge
echo.
if /i "%TARGET%"=="%DATA%" (
    echo  Removing settings, account cookies and cache...
) else (
    echo  Removing program files, settings, account cookies and cache...
)
rem Delete the folders from a separate process after this cmd exits.
rem A running .cmd file cannot reliably remove its own folder.
set "YMUSIC_PURGE_TARGET=%TARGET%"
set "YMUSIC_PURGE_DATA=%DATA%"
start "" /min powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -Command "Start-Sleep -Seconds 2; Remove-Item -LiteralPath $env:YMUSIC_PURGE_TARGET -Recurse -Force -ErrorAction SilentlyContinue; if ($env:YMUSIC_PURGE_DATA -ne $env:YMUSIC_PURGE_TARGET) { Remove-Item -LiteralPath $env:YMUSIC_PURGE_DATA -Recurse -Force -ErrorAction SilentlyContinue }"

echo.
echo  Done. The program and all local data will be removed.
echo    Program: %TARGET%
if /i not "%TARGET%"=="%DATA%" echo    Data:    %DATA%
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 0

:locked
echo.
echo [ymusic] Some program files are still in use.
echo [ymusic] Close all YANDEX MUSIC PYTHON windows and try again.
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 1

:unsafe
echo.
echo [ymusic] Refusing to remove an unsafe folder:
echo   %TARGET%
echo [ymusic] Pass the exact application folder if it is not the default.
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 1
