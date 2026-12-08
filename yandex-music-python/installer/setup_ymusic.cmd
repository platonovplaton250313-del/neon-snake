@echo off
rem ============================================================
rem  YANDEX MUSIC PYTHON - install for the current Windows user
rem
rem  Installs the app to %LOCALAPPDATA%\YandexMusicPython,
rem  creates a Python environment with PySide6 and adds a small
rem  launcher to PATH, so a NEW cmd window can start it:
rem
rem      ymusic
rem
rem  Usage:
rem    setup_ymusic.cmd                  normal install
rem    setup_ymusic.cmd D:\Apps\YMusic   install to another folder
rem    setup_ymusic.cmd --no-path        do not change PATH
rem    setup_ymusic.cmd --no-pause       do not wait for a key press
rem ============================================================
setlocal EnableExtensions
chcp 65001 >nul 2>nul
set "SCRIPT_DIR=%~dp0"

if not defined LOCALAPPDATA set "LOCALAPPDATA=%USERPROFILE%\AppData\Local"
set "TARGET=%LOCALAPPDATA%\YandexMusicPython"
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

for %%I in ("%TARGET%") do set "TARGET=%%~fI"
if "%TARGET:~-1%"=="\" set "TARGET=%TARGET:~0,-1%"
if not defined TARGET goto no_target

rem ---------- locate the application files ----------
set "SRC="
if exist "%SCRIPT_DIR%main.py" set "SRC=%SCRIPT_DIR%"
if not defined SRC if exist "%SCRIPT_DIR%..\main.py" set "SRC=%SCRIPT_DIR%.."
if not defined SRC goto no_source
for %%I in ("%SRC%") do set "SRC=%%~fI"
if "%SRC:~-1%"=="\" set "SRC=%SRC:~0,-1%"
if not exist "%SRC%\ymusic.cmd" goto no_source
if not exist "%SCRIPT_DIR%uninstall_ymusic.cmd" goto no_installer
if not exist "%SCRIPT_DIR%path_tool.ps1" goto no_installer

echo.
echo  YANDEX MUSIC PYTHON - installation
echo  ----------------------------------
echo  Source : %SRC%
echo  Target : %TARGET%
echo.
echo  Close the app before installing or updating it.
echo.

if not exist "%TARGET%" mkdir "%TARGET%" >nul 2>nul
if errorlevel 1 goto no_write
if not exist "%TARGET%\app" mkdir "%TARGET%\app" >nul 2>nul
if errorlevel 1 goto no_write

rem ---------- copy the application ----------
set "TARGET_APP=%TARGET%\app"
for %%I in ("%TARGET_APP%") do set "TARGET_APP=%%~fI"
if /i "%SRC%"=="%TARGET_APP%" (
    echo  Application files are already in place.
) else (
    echo  Copying application files...
    for %%F in (main.py app_settings.py demo_server.py main_window.py ui_parts.py web_bridge.py widgets.py win32_utils.py requirements.txt ymusic.cmd) do (
        copy /Y "%SRC%\%%F" "%TARGET%\app\%%F" >nul
        if errorlevel 1 goto copy_failed
    )
    if exist "%SRC%\README.md" copy /Y "%SRC%\README.md" "%TARGET%\app\README.md" >nul 2>nul
    if not exist "%SRC%\assets" goto copy_failed
    xcopy /E /I /Y /Q "%SRC%\assets" "%TARGET%\app\assets" >nul
    if errorlevel 2 goto copy_failed
)

copy /Y "%SCRIPT_DIR%uninstall_ymusic.cmd" "%TARGET%\uninstall_ymusic_core.cmd" >nul
if errorlevel 1 goto copy_failed
(
    echo @echo off
    echo call "%%~dp0uninstall_ymusic_core.cmd" "%%~dp0." %%*
) > "%TARGET%\uninstall_ymusic.cmd"
if errorlevel 1 goto copy_failed
copy /Y "%SCRIPT_DIR%path_tool.ps1" "%TARGET%\path_tool.ps1" >nul
if errorlevel 1 goto copy_failed

if not exist "%TARGET%\app\main.py" goto copy_failed
if not exist "%TARGET%\app\assets\eq.js" goto copy_failed

rem ---------- find or install Python ----------
set "PY_BOOT="
if defined YMUSIC_PYTHON if exist "%YMUSIC_PYTHON%" call :check_py_path "%YMUSIC_PYTHON%"
if defined PY_BOOT goto python_ready
call :find_python
if defined PY_BOOT goto python_ready

echo.
echo  Python 3.10 or newer was not found.
echo  Installing Python 3.12 for the current user...
call :install_python
if errorlevel 1 goto no_python
call :find_python
if not defined PY_BOOT goto no_python

:python_ready
echo  Python : %PY_BOOT%
"%PY_BOOT%" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if errorlevel 1 goto no_python

rem ---------- PySide6 and Qt WebEngine ----------
set "APP_PY=%TARGET%\app\.venv\Scripts\python.exe"
if exist "%APP_PY%" goto update_venv

"%PY_BOOT%" -c "import PySide6, PySide6.QtWebEngineWidgets, PySide6.QtWebChannel" >nul 2>nul
if not errorlevel 1 (
    set "APP_PY=%PY_BOOT%"
    echo  PySide6 : already available
    goto deps_ready
)

:create_venv
echo.
echo  Creating the Python environment...
"%PY_BOOT%" -m venv "%TARGET%\app\.venv"
if errorlevel 1 goto venv_failed
set "APP_PY=%TARGET%\app\.venv\Scripts\python.exe"

:update_venv
echo.
echo  Installing PySide6. About 1 GB will be downloaded;
echo  this can take several minutes.
"%APP_PY%" -m ensurepip --upgrade >nul 2>nul
"%APP_PY%" -m pip install --upgrade pip --disable-pip-version-check
if errorlevel 1 goto pip_failed
"%APP_PY%" -m pip install -r "%TARGET%\app\requirements.txt" --disable-pip-version-check
if errorlevel 1 goto pip_failed
"%APP_PY%" -c "import PySide6, PySide6.QtWebEngineWidgets, PySide6.QtWebChannel" >nul 2>nul
if errorlevel 1 goto pip_failed

:deps_ready
if not exist "%APP_PY%" goto pip_failed

rem ---------- launcher, PATH and shortcuts ----------
if not exist "%TARGET%\bin" mkdir "%TARGET%\bin" >nul 2>nul
if errorlevel 1 goto no_write
(
    echo @echo off
    echo call "%%~dp0..\app\ymusic.cmd" %%*
) > "%TARGET%\bin\ymusic.cmd"
if errorlevel 1 goto copy_failed

set "PATH_FAILED="
if "%ADD_PATH%"=="1" (
    echo.
    echo  Adding "ymusic" to PATH...
    powershell -NoProfile -ExecutionPolicy Bypass -File "%TARGET%\path_tool.ps1" add -Dir "%TARGET%\bin"
    if errorlevel 1 set "PATH_FAILED=1"
)

rem ---------- quick self-check ----------
echo.
echo  Checking the installation...
"%APP_PY%" "%TARGET%\app\main.py" --check >nul 2>nul
if errorlevel 1 (
    echo  Note: the self-check failed. Run: ymusic --console
) else (
    echo  Self-check passed.
)
if exist "%TARGET%\app\__pycache__" rmdir /s /q "%TARGET%\app\__pycache__" >nul 2>nul

echo.
echo  Done. YANDEX MUSIC PYTHON is installed in:
echo    %TARGET%
echo.
if defined PATH_FAILED (
    echo  PATH was not updated automatically.
    echo  Add this folder to the user PATH:
    echo    %TARGET%\bin
    echo  Then open a new cmd window and type: ymusic
) else (
    if "%ADD_PATH%"=="1" (
        echo  Open a NEW cmd window and type:
        echo.
        echo      ymusic
    ) else (
        echo  PATH was not changed. Start the app with:
        echo    "%TARGET%\bin\ymusic.cmd"
    )
)
echo.
echo  Demo  : ymusic --demo
echo  Check : ymusic --check
echo  Remove: "%TARGET%\uninstall_ymusic.cmd"
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 0

rem ============================================================
rem  Python detection and installation
rem ============================================================
:find_python
set "PY_BOOT="
where py >nul 2>nul
if not errorlevel 1 (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
    if not errorlevel 1 (
        for /f "usebackq delims=" %%P in (`py -3 -c "import sys; print(sys.executable)"`) do set "PY_BOOT=%%P"
        if defined PY_BOOT exit /b 0
    )
)
where python >nul 2>nul
if not errorlevel 1 (
    python -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
    if not errorlevel 1 (
        for /f "usebackq delims=" %%P in (`python -c "import sys; print(sys.executable)"`) do set "PY_BOOT=%%P"
        if defined PY_BOOT exit /b 0
    )
)
for %%V in (316 315 314 313 312 311 310) do (
    if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" (
        call :check_py_path "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
        if defined PY_BOOT exit /b 0
    )
    if exist "%ProgramFiles%\Python%%V\python.exe" (
        call :check_py_path "%ProgramFiles%\Python%%V\python.exe"
        if defined PY_BOOT exit /b 0
    )
)
exit /b 1

:check_py_path
if not exist "%~1" exit /b 0
"%~1" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if errorlevel 1 exit /b 0
set "PY_BOOT=%~1"
exit /b 0

:install_python
set "PY_SETUP=%TEMP%\python-3.12.10-amd64.exe"
if not exist "%PY_SETUP%" (
    where curl.exe >nul 2>nul
    if errorlevel 1 exit /b 1
    curl.exe -L -sS --fail --retry 2 --connect-timeout 20 -o "%PY_SETUP%" "https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe"
    if errorlevel 1 (
        del /q "%PY_SETUP%" >nul 2>nul
        exit /b 1
    )
)
echo  Running the Python installer...
"%PY_SETUP%" /quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_test=0 Include_pip=1
set "PY_CODE=%ERRORLEVEL%"
if "%PY_CODE%"=="0" exit /b 0
if "%PY_CODE%"=="3010" exit /b 0
exit /b 1

rem ============================================================
rem  Errors
rem ============================================================
:no_target
echo.
echo [ymusic] The installation folder was not specified.
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 1

:no_source
echo.
echo [ymusic] Application files were not found.
echo [ymusic] Keep setup_ymusic.cmd next to main.py and ymusic.cmd.
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 1

:no_installer
echo.
echo [ymusic] uninstall_ymusic.cmd or path_tool.ps1 was not found
echo [ymusic] next to setup_ymusic.cmd. Extract the whole archive.
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 1

:no_write
echo.
echo [ymusic] Could not create the installation folder:
echo   %TARGET%
echo [ymusic] Check access rights or choose another folder:
echo   setup_ymusic.cmd D:\Apps\YMusic
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 1

:copy_failed
echo.
echo [ymusic] Could not copy the application files.
echo [ymusic] Close the running app and try again.
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 1

:no_python
echo.
echo [ymusic] Python 3.10 or newer could not be found or installed.
echo [ymusic] Install Python 3.12 manually from:
echo   https://www.python.org/downloads/
echo [ymusic] Enable "Add python.exe to PATH" during setup, then run
echo [ymusic] setup_ymusic.cmd again.
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 1

:venv_failed
echo.
echo [ymusic] Could not create the Python environment in:
echo   %TARGET%\app\.venv
echo [ymusic] Check free disk space and access rights.
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 1

:pip_failed
echo.
echo [ymusic] Could not install PySide6.
echo [ymusic] Check the internet connection and free disk space.
echo [ymusic] Manual install:
echo   "%TARGET%\app\.venv\Scripts\python.exe" -m pip install -r "%TARGET%\app\requirements.txt"
echo.
if "%DO_PAUSE%"=="1" pause
exit /b 1
