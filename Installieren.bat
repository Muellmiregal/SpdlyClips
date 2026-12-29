@echo off
rem SpdlyClips - Autor: SpeedDenis - KI-generiert
rem Startet nur das Installationsfenster. Python liegt bei und muss nicht installiert werden.
cd /d "%~dp0"
if not exist "python\pythonw.exe" goto entpacken
if "%SPDLY_UPDATE%"=="1" goto still
start "" "python\pythonw.exe" installieren.py --fenster
exit /b 0

:still
"python\python.exe" installieren.py
exit /b %errorlevel%

:entpacken
echo Bitte entpacke zuerst die ganze ZIP-Datei und starte dann Installieren.bat.
pause
exit /b 1
