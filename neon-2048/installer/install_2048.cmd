@echo off
rem ============================================================
rem  NEON 2048 - one-command installer
rem
rem  Downloads Neon2048.zip from GitHub, verifies SHA-256,
rem  unpacks it and runs setup_2048.cmd.
rem
rem  Usage:
rem    install_2048.cmd                  install for this user
rem    install_2048.cmd D:\Games\2048    install to another folder
rem    install_2048.cmd --no-path        do not change PATH
rem
rem  One line in CMD:
rem    curl -L -sS --fail -o "%TEMP%\install_2048.cmd" https://github.com/platonovplaton250313-del/neon-snake/releases/download/2048-v1.0/install_2048.cmd && "%TEMP%\install_2048.cmd"
rem ============================================================
setlocal EnableExtensions
chcp 65001 >nul 2>nul

set "URL=https://github.com/platonovplaton250313-del/neon-snake/releases/download/2048-v1.0/Neon2048.zip"
if defined NEON_2048_INSTALL_URL set "URL=%NEON_2048_INSTALL_URL%"
set "WORK=%TEMP%\neon-2048-bootstrap"
set "ARCHIVE=%WORK%\Neon2048.zip"
set "APP=%WORK%\Neon2048"
set "EXPECT_SHA=@SHA256@"

echo.
echo   NEON 2048 - installing
echo.

if not exist "%WORK%" mkdir "%WORK%" >nul 2>nul
if exist "%ARCHIVE%" del /q "%ARCHIVE%" >nul 2>nul
if exist "%APP%" rmdir /s /q "%APP%" >nul 2>nul

where curl.exe >nul 2>nul
if errorlevel 1 goto no_curl

echo   Downloading game archive...
curl.exe -L -sS --fail -o "%ARCHIVE%" "%URL%"
if errorlevel 1 goto no_download
if not exist "%ARCHIVE%" goto no_download

echo   Verifying checksum...
set "GOT_SHA="
for /f "skip=1 tokens=* delims=" %%A in ('certutil -hashfile "%ARCHIVE%" SHA256') do (
    if not defined GOT_SHA set "GOT_SHA=%%A"
)
set "GOT_SHA=%GOT_SHA: =%"
if /i not "%GOT_SHA%"=="%EXPECT_SHA%" goto bad_sha

echo   Unpacking...
where tar.exe >nul 2>nul
if errorlevel 1 goto unpack_ps
tar.exe -xf "%ARCHIVE%" -C "%WORK%"
if errorlevel 1 goto unpack_ps
if not exist "%APP%\setup_2048.cmd" goto unpack_ps
goto run_install

:unpack_ps
set "NEON_2048_ZIP=%ARCHIVE%"
set "NEON_2048_WORK=%WORK%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath $env:NEON_2048_ZIP -DestinationPath $env:NEON_2048_WORK -Force"
if errorlevel 1 goto no_unpack
if not exist "%APP%\setup_2048.cmd" goto no_unpack

:run_install
echo   Running installer...
call "%APP%\setup_2048.cmd" %*
set "CODE=%errorlevel%"
if not "%CODE%"=="0" goto failed

echo.
echo   NEON 2048 is installed.
echo   Open a NEW Command Prompt window and type:
echo.
echo       2048
echo.
exit /b 0

:no_curl
echo.
echo   ERROR: curl.exe was not found.
echo   Windows 10 version 1803 or newer is required.
echo.
pause
exit /b 1

:no_download
echo.
echo   ERROR: could not download the game archive.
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
echo   ERROR: could not unpack the game archive.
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
