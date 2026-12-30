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
echo In diesem Ordner fehlt das mitgelieferte Python. Zwei moegliche Gruende:
echo.
echo 1. Du hast die falsche Datei geladen, z. B. "Source code" oder "Update-SpdlyClips".
echo    Richtig ist SpdlyClips-VERSION.zip, etwa 150 MB gross:
echo    https://github.com/Muellmiregal/SpdlyClips/releases/latest
echo 2. Die ZIP ist noch nicht ganz entpackt. Rechtsklick auf die ZIP, "Alle extrahieren".
echo.
pause
exit /b 1
