@echo off
rem ============================================================
rem  YANDEX MUSIC PYTHON - one-command installer
rem
rem  Downloads YandexMusicPython.zip from GitHub, verifies the
rem  checksum, unpacks it and runs the normal installer.
rem
rem  Usage:
rem    install_ymusic.cmd                  install for this user
rem    install_ymusic.cmd D:\Apps\YMusic   install to another folder
rem    install_ymusic.cmd --no-path        do not change PATH
rem
rem  One line in CMD:
rem    curl -L -sS --fail -o "%TEMP%\install_ymusic.cmd" https://github.com/platonovplaton250313-del/neon-snake/releases/download/ymusic-v1.0/install_ymusic.cmd && "%TEMP%\install_ymusic.cmd"
rem ============================================================
setlocal EnableExtensions
chcp 65001 >nul 2>nul

set "URL=https://github.com/platonovplaton250313-del/neon-snake/releases/download/ymusic-v1.0/YandexMusicPython.zip"
if defined YMUSIC_INSTALL_URL set "URL=%YMUSIC_INSTALL_URL%"
set "WORK=%TEMP%\ymusic-bootstrap"
set "ARCHIVE=%WORK%\YandexMusicPython.zip"
set "APP=%WORK%\YandexMusicPython"
set "EXPECT_SHA=@SHA256@"

echo.
echo   YANDEX MUSIC PYTHON - installing
echo.

if not exist "%WORK%" mkdir "%WORK%" >nul 2>nul
if exist "%ARCHIVE%" del /q "%ARCHIVE%" >nul 2>nul
if exist "%APP%" rmdir /s /q "%APP%" >nul 2>nul

where curl.exe >nul 2>nul
if errorlevel 1 goto no_curl

echo   Downloading app archive...
curl.exe -L -sS --fail --retry 2 --connect-timeout 20 -o "%ARCHIVE%" "%URL%"
if errorlevel 1 goto no_download
if not exist "%ARCHIVE%" goto no_download

if "%EXPECT_SHA%"=="@SHA256@" goto unpack

echo   Verifying checksum...
set "GOT_SHA="
for /f "skip=1 tokens=* delims=" %%A in ('certutil -hashfile "%ARCHIVE%" SHA256') do (
    if not defined GOT_SHA set "GOT_SHA=%%A"
)
set "GOT_SHA=%GOT_SHA: =%"
if /i not "%GOT_SHA%"=="%EXPECT_SHA%" goto bad_sha

:unpack
echo   Unpacking...
where tar.exe >nul 2>nul
if errorlevel 1 goto unpack_ps
tar.exe -xf "%ARCHIVE%" -C "%WORK%"
if errorlevel 1 goto unpack_ps
if not exist "%APP%\setup_ymusic.cmd" goto unpack_ps
goto run_install

:unpack_ps
set "YMUSIC_ZIP=%ARCHIVE%"
set "YMUSIC_WORK=%WORK%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath $env:YMUSIC_ZIP -DestinationPath $env:YMUSIC_WORK -Force"
if errorlevel 1 goto no_unpack
if not exist "%APP%\setup_ymusic.cmd" goto no_unpack

:run_install
echo   Running the installer...
call "%APP%\setup_ymusic.cmd" %*
set "CODE=%errorlevel%"
if not "%CODE%"=="0" goto failed

echo.
echo   YANDEX MUSIC PYTHON is installed.
echo   Open a NEW Command Prompt window and type:
echo.
echo       ymusic
echo.
if exist "%WORK%" rmdir /s /q "%WORK%" >nul 2>nul
exit /b 0

:no_curl
echo.
echo   ERROR: curl.exe was not found.
echo   Windows 10 1803 or newer is required.
echo.
pause
exit /b 1

:no_download
echo.
echo   ERROR: could not download the app archive.
echo   Check the internet connection and try again.
echo   Manual download:
echo     %URL%
echo.
pause
exit /b 1

:bad_sha
echo.
echo   ERROR: the archive checksum does not match.
echo   The download may be corrupted. Please try again.
echo.
pause
exit /b 1

:no_unpack
echo.
echo   ERROR: could not unpack the app archive.
echo   Download and extract it manually:
echo     %URL%
echo.
pause
exit /b 1

:failed
echo.
echo   ERROR: installation failed with code %CODE%.
echo.
pause
exit /b %CODE%
