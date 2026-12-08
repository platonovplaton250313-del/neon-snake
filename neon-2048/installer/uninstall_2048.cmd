@echo off
rem ============================================================
rem  NEON 2048 - uninstall for the current Windows user
rem
rem  Removes the PATH entry and the installed game files.
rem  The high score is stored inside the game folder, so it is
rem  removed together with the game.
rem
rem  Usage:
rem    uninstall_2048.cmd                remove the default install
rem    uninstall_2048.cmd D:\Games\2048  remove another folder
rem ============================================================
setlocal EnableExtensions
chcp 65001 >nul 2>nul

if not defined LOCALAPPDATA set "LOCALAPPDATA=%USERPROFILE%\AppData\Local"
set "TARGET=%LOCALAPPDATA%\Neon2048"
set "DO_PAUSE=1"

:parse_args
if "%~1"=="" goto args_done
if /i "%~1"=="--no-pause" (
    set "DO_PAUSE=0"
) else (
    set "TARGET=%~1"
)
shift
goto parse_args
:args_done

if "%TARGET:~-1%"=="\" set "TARGET=%TARGET:~0,-1%"

echo.
echo  NEON 2048 - uninstall
echo  ---------------------
echo  Folder: %TARGET%
echo.

if not exist "%TARGET%" (
    echo  Nothing to remove: the folder does not exist.
    echo.
    if "%DO_PAUSE%"=="1" pause
    exit /b 0
)

if exist "%TARGET%\path_tool.ps1" (
    echo  Removing the PATH entry...
    powershell -NoProfile -ExecutionPolicy Bypass -File "%TARGET%\path_tool.ps1" remove -Dir "%TARGET%"
)

rem Leave the installation folder so its files are no longer locked.
cd /d "%TEMP%"

echo  Removing game files...
del /f /q "%TARGET%\neon_2048.py" >nul 2>nul
del /f /q "%TARGET%\neon_2048_best.json" >nul 2>nul
del /f /q "%TARGET%\2048.cmd" >nul 2>nul
del /f /q "%TARGET%\README.md" >nul 2>nul
del /f /q "%TARGET%\path_tool.ps1" >nul 2>nul
if exist "%TARGET%\__pycache__" rmdir /s /q "%TARGET%\__pycache__" >nul 2>nul

rem This batch file cannot delete itself while it is running.
rem A small helper waits one second, removes the uninstaller and
rem then removes the folder only if it is empty.
set "CLEANUP=%TEMP%\neon2048_cleanup_%RANDOM%%RANDOM%.cmd"
> "%CLEANUP%" echo @echo off
>> "%CLEANUP%" echo ping 127.0.0.1 -n 2 ^>nul
>> "%CLEANUP%" echo del /f /q "%TARGET%\uninstall_2048.cmd" ^>nul 2^>nul
>> "%CLEANUP%" echo rmdir "%TARGET%" ^>nul 2^>nul
>> "%CLEANUP%" echo del /f /q "%%~f0" ^>nul 2^>nul
start "" /min "%CLEANUP%"

echo.
echo  Done. The game files and the PATH entry were removed.
echo  The installation folder will be cleaned up automatically:
echo    %TARGET%
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 0
