@echo off
rem ============================================================
rem  CHESS ARENA - one-command installer
rem
rem  Downloads ChessArena.zip from GitHub, verifies the
rem  checksum, unpacks it and runs the normal installer.
rem
rem  Usage:
rem    install_chess.cmd                  install for this user
rem    install_chess.cmd D:\Games\Chess   install to another folder
rem    install_chess.cmd --no-path        do not change PATH
rem
rem  One line in CMD:
rem    curl -L -sS -o "%TEMP%\install_chess.cmd" https://github.com/platonovplaton250313-del/neon-snake/releases/download/chess-v1.0/install_chess.cmd && "%TEMP%\install_chess.cmd"
rem ============================================================
setlocal EnableExtensions
chcp 65001 >nul 2>nul

set "URL=https://github.com/platonovplaton250313-del/neon-snake/releases/download/chess-v1.0/ChessArena.zip"
if defined CHESS_INSTALL_URL set "URL=%CHESS_INSTALL_URL%"
set "WORK=%TEMP%\chess-arena-bootstrap"
set "ARCHIVE=%WORK%\ChessArena.zip"
set "APP=%WORK%\ChessArena"
set "EXPECT_SHA=@SHA256@"

echo.
echo   CHESS ARENA - installing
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
if not exist "%APP%\install_chess.cmd" goto unpack_ps
goto run_install

:unpack_ps
set "CHESS_ZIP=%ARCHIVE%"
set "CHESS_WORK=%WORK%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath $env:CHESS_ZIP -DestinationPath $env:CHESS_WORK -Force"
if errorlevel 1 goto no_unpack
if not exist "%APP%\install_chess.cmd" goto no_unpack

:run_install
echo   Running installer...
call "%APP%\install_chess.cmd" %*
set "CODE=%errorlevel%"
if not "%CODE%"=="0" goto failed

echo.
echo   CHESS ARENA is installed.
echo   Open a NEW Command Prompt window and type:
echo.
echo       chess
echo.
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
