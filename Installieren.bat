@echo off
rem SpdlyClips - Autor: SpeedDenis - KI-generiert
setlocal
cd /d "%~dp0"
title SpdlyClips installieren
chcp 65001 >nul
set PYTHONUTF8=1
set "PY="
call :suche py -3.13
call :suche py -3.14
call :suche py -3.12
call :suche py -3.11
call :suche python
if "%PY%"=="" goto keinpython
%PY% installieren.py %*
if errorlevel 1 goto fehler
if "%SPDLY_UPDATE%"=="1" exit /b 0
echo.
pause
exit /b 0

:keinpython
echo.
echo Python fehlt. Installiere Python 3.14 (64 Bit) von:
echo   https://www.python.org/downloads/windows/
echo Starte danach diese Datei noch einmal.
echo.
pause
exit /b 1

:fehler
echo.
echo Die Installation hat nicht geklappt. Pruefe deine Internetverbindung.
echo Wenn es wieder passiert, hilft der Fehlertext oben weiter.
pause
exit /b 1

:suche
if not "%PY%"=="" exit /b 0
%* -c "import sys; sys.exit(0 if (3,11) <= sys.version_info[:2] <= (3,14) and sys.maxsize > 2**32 else 1)" >nul 2>&1
if not errorlevel 1 set "PY=%*"
exit /b 0
