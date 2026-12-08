@echo off
rem ============================================================
rem  YANDEX MUSIC PYTHON - full Yandex Music in a Python window
rem
rem    ymusic              start the app
rem    ymusic --demo       start with the local EQ demo
rem    ymusic --check      check Python, PySide6 and assets
rem    ymusic --console    keep a console attached for logs
rem    ymusic --url URL    open a page instead of the last one
rem    ymusic --multi      allow more than one app window
rem    ymusic --help       command line help
rem
rem  On the first run the launcher creates .venv and installs
rem  PySide6 automatically if it is not available globally.
rem ============================================================
setlocal EnableExtensions
chcp 65001 >nul 2>nul
title YANDEX MUSIC PYTHON
cd /d "%~dp0"

set "MAIN=%~dp0main.py"
set "VENV=%~dp0.venv"
set "REQ=%~dp0requirements.txt"
set "PY_RUN="
set "PYW="
set "FOREGROUND="

call :detect_flags %*

if not exist "%MAIN%" goto no_main

rem 1) Prefer an existing local environment.
if exist "%VENV%\Scripts\python.exe" (
    set "PY_RUN="%VENV%\Scripts\python.exe""
    set "PYW=%VENV%\Scripts\pythonw.exe"
    goto check_deps
)

rem 2) Reuse a global Python 3.10+ that already has PySide6.
call :try_global
if defined PY_RUN goto find_pythonw

rem 3) Create a local environment and install PySide6.
goto create_venv

:try_global
where py >nul 2>nul
if errorlevel 1 goto try_python
py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if errorlevel 1 goto try_python
py -3 -c "import PySide6, PySide6.QtWebEngineWidgets, PySide6.QtWebChannel" >nul 2>nul
if errorlevel 1 goto try_python
set "PY_RUN=py -3"
exit /b 0

:try_python
where python >nul 2>nul
if errorlevel 1 exit /b 1
python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if errorlevel 1 exit /b 1
python -c "import PySide6, PySide6.QtWebEngineWidgets, PySide6.QtWebChannel" >nul 2>nul
if errorlevel 1 exit /b 1
set "PY_RUN=python"
exit /b 0

:find_pythonw
for /f "usebackq delims=" %%P in (`%PY_RUN% -c "import os,sys; print(os.path.join(os.path.dirname(sys.executable),'pythonw.exe'))"`) do set "PYW=%%P"
if not exist "%PYW%" set "PYW="
goto check_deps

:create_venv
echo.
echo [ymusic] Python 3.10+ with PySide6 was not found.
echo [ymusic] Creating a local environment in .venv ...
echo.
set "BOOT_RUN="
call :find_boot_python
if not defined BOOT_RUN goto no_python

%BOOT_RUN% -m venv "%VENV%"
if errorlevel 1 goto venv_failed

set "PY_RUN="%VENV%\Scripts\python.exe""
set "PYW=%VENV%\Scripts\pythonw.exe"

echo [ymusic] Installing PySide6. This can take a few minutes...
%PY_RUN% -m ensurepip --upgrade >nul 2>nul
%PY_RUN% -m pip install --upgrade pip
if errorlevel 1 goto pip_failed
%PY_RUN% -m pip install -r "%REQ%"
if errorlevel 1 goto pip_failed
goto check_deps

:find_boot_python
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
    if not errorlevel 1 (
        set "BOOT_RUN=py -3"
        exit /b 0
    )
)
where python >nul 2>nul
if not errorlevel 1 (
    python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
    if not errorlevel 1 (
        set "BOOT_RUN=python"
        exit /b 0
    )
)
exit /b 1

:check_deps
%PY_RUN% -c "import PySide6, PySide6.QtWebEngineWidgets, PySide6.QtWebChannel" >nul 2>nul
if errorlevel 1 goto deps_failed

if defined FOREGROUND goto run_foreground
if not defined PYW set "PYW=%PY_RUN%"
echo Starting YANDEX MUSIC PYTHON...
start "" "%PYW%" "%MAIN%" %*
exit /b 0

:run_foreground
%PY_RUN% "%MAIN%" %*
set "CODE=%errorlevel%"
if "%CODE%"=="0" exit /b 0
echo.
echo [ymusic] The app exited with code %CODE%.
echo [ymusic] See %LOCALAPPDATA%\YandexMusicPython\ymusic.log
pause
exit /b %CODE%

:detect_flags
if "%~1"=="" exit /b 0
if /i "%~1"=="--check" set "FOREGROUND=1"
if /i "%~1"=="--console" set "FOREGROUND=1"
if /i "%~1"=="--help" set "FOREGROUND=1"
if /i "%~1"=="-h" set "FOREGROUND=1"
shift
goto detect_flags

:no_main
echo.
echo [ymusic] main.py was not found next to ymusic.cmd.
echo [ymusic] Keep ymusic.cmd and the Python files in the same folder.
echo.
pause
exit /b 1

:no_python
echo.
echo [ymusic] Python 3.10 or newer was not found.
echo [ymusic] Install it from https://www.python.org/downloads/
echo [ymusic] and enable "Add python.exe to PATH" during setup.
echo.
pause
exit /b 1

:venv_failed
echo.
echo [ymusic] Could not create .venv.
echo [ymusic] Check free disk space and Python permissions, then try again.
echo.
pause
exit /b 1

:pip_failed
echo.
echo [ymusic] Could not install PySide6.
echo [ymusic] Check the internet connection and run this file again.
echo [ymusic] Manual install: %PY_RUN% -m pip install -r "%REQ%"
echo.
pause
exit /b 1

:deps_failed
echo.
echo [ymusic] The selected Python cannot import PySide6/Qt WebEngine.
echo [ymusic] Try: %PY_RUN% -m pip install --force-reinstall -r "%REQ%"
echo.
pause
exit /b 1
