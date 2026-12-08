@echo off
rem ============================================================
rem  NEON 2048 - install for the current Windows user
rem
rem  Copies the game to %LOCALAPPDATA%\Neon2048 and adds that
rem  folder to PATH, so a NEW cmd window can start the game:
rem
rem      2048
rem
rem  Usage:
rem    setup_2048.cmd                  normal install
rem    setup_2048.cmd D:\Games\2048    install to another folder
rem    setup_2048.cmd --no-path        do not change PATH
rem    setup_2048.cmd --no-pause       do not wait for a key press
rem ============================================================
setlocal EnableExtensions
chcp 65001 >nul 2>nul
set "SCRIPT_DIR=%~dp0"

if not defined LOCALAPPDATA set "LOCALAPPDATA=%USERPROFILE%\AppData\Local"
set "TARGET=%LOCALAPPDATA%\Neon2048"
set "ADD_PATH=1"
set "DO_PAUSE=1"

:parse_args
if "%~1"=="" goto args_done
if /i "%~1"=="--no-path" (
    set "ADD_PATH=0"
) else if /i "%~1"=="--no-pause" (
    set "DO_PAUSE=0"
) else (
    set "TARGET=%~1"
)
shift
goto parse_args
:args_done

if "%TARGET:~-1%"=="\" set "TARGET=%TARGET:~0,-1%"

rem ---------- locate the game files ----------
set "SRC="
if exist "%SCRIPT_DIR%neon_2048.py" set "SRC=%SCRIPT_DIR%"
if not defined SRC if exist "%SCRIPT_DIR%..\neon_2048.py" set "SRC=%SCRIPT_DIR%.."
if not defined SRC goto no_source
if "%SRC:~-1%"=="\" set "SRC=%SRC:~0,-1%"
if not exist "%SRC%\2048.cmd" goto no_source
if not exist "%SCRIPT_DIR%uninstall_2048.cmd" goto no_uninstaller
if not exist "%SCRIPT_DIR%path_tool.ps1" goto no_path_tool

rem ---------- check Python (warning only) ----------
set "PYTHON_OK="
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -c "import tkinter" >nul 2>nul
    if not errorlevel 1 set "PYTHON_OK=1"
)
if not defined PYTHON_OK (
    where python >nul 2>nul
    if not errorlevel 1 (
        python -c "import tkinter" >nul 2>nul
        if not errorlevel 1 set "PYTHON_OK=1"
    )
)

echo.
echo  NEON 2048 - installation
echo  ------------------------
echo  Source : %SRC%
echo  Target : %TARGET%
echo.

if not exist "%TARGET%" mkdir "%TARGET%" >nul 2>nul
if errorlevel 1 goto no_write

rem ---------- copy the game ----------
if /i not "%SRC%"=="%TARGET%" (
    echo  Copying game files...
    copy /Y "%SRC%\neon_2048.py" "%TARGET%\neon_2048.py" >nul
    if errorlevel 1 goto copy_failed
    copy /Y "%SRC%\2048.cmd" "%TARGET%\2048.cmd" >nul
    if errorlevel 1 goto copy_failed
    if exist "%SRC%\README.md" copy /Y "%SRC%\README.md" "%TARGET%\README.md" >nul 2>nul
) else (
    echo  Game files are already in place.
)

copy /Y "%SCRIPT_DIR%uninstall_2048.cmd" "%TARGET%\uninstall_2048.cmd" >nul
if errorlevel 1 goto copy_failed
copy /Y "%SCRIPT_DIR%path_tool.ps1" "%TARGET%\path_tool.ps1" >nul
if errorlevel 1 goto copy_failed

if not exist "%TARGET%\neon_2048.py" goto copy_failed
if not exist "%TARGET%\2048.cmd" goto copy_failed

rem ---------- add to PATH ----------
set "PATH_FAILED="
if "%ADD_PATH%"=="1" (
    echo  Adding the launcher to PATH...
    powershell -NoProfile -ExecutionPolicy Bypass -File "%TARGET%\path_tool.ps1" add -Dir "%TARGET%"
    if errorlevel 1 set "PATH_FAILED=1"
)

echo.
if defined PYTHON_OK (
    echo  Python with tkinter found.
) else (
    echo  Note: Python 3.8+ with tkinter was not found.
    echo  Install it from https://www.python.org/ and tick
    echo  "Add python.exe to PATH", then run the game again.
    echo.
)
echo  Done. NEON 2048 is installed.
echo.
if defined PATH_FAILED (
    echo  PATH was not updated automatically.
    echo  Add this folder to the user PATH:
    echo    %TARGET%
    echo  Then open a new cmd window and type: 2048
) else (
    if "%ADD_PATH%"=="1" (
        echo  Open a NEW cmd window and type:
        echo.
        echo      2048
    ) else (
        echo  PATH was not changed. Start the game with:
        echo    "%TARGET%\2048.cmd"
    )
)
echo.
echo  Start right now:
echo    "%TARGET%\2048.cmd"
echo.
echo  Uninstall:
echo    "%TARGET%\uninstall_2048.cmd"
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 0

:no_source
echo.
echo [2048] Game files were not found.
echo [2048] Keep setup_2048.cmd next to neon_2048.py and 2048.cmd.
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 1

:no_uninstaller
echo.
echo [2048] uninstall_2048.cmd was not found next to setup_2048.cmd.
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 1

:no_path_tool
echo.
echo [2048] path_tool.ps1 was not found next to setup_2048.cmd.
echo [2048] Extract the whole game archive before installing.
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 1

:no_write
echo.
echo [2048] Could not create the installation folder:
echo   %TARGET%
echo [2048] Check the access rights or choose another folder:
echo   setup_2048.cmd D:\Games\2048
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 1

:copy_failed
echo.
echo [2048] Could not copy the game files.
echo [2048] Close the running game and try again.
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 1
