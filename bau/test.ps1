# SpdlyClips - Autor: SpeedDenis - KI-generiert
# Installiert, startet, aktualisiert und entfernt SpdlyClips auf einem echten Windows.
param([string]$Setup, [string]$Paket)
$ErrorActionPreference = "Stop"
$app = "$env:LOCALAPPDATA\Programs\SpdlyClips"
$exe = "$app\SpdlyClips.exe"
$clips = "$env:RUNNER_TEMP\Clips"
$run = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
New-Item -ItemType Directory -Force testbilder, $clips | Out-Null
function Check($ok, $text) { if ($ok) { Write-Host "OK     $text" } else { throw "FEHLER $text" } }
function Shot($name) {
  Add-Type -AssemblyName System.Windows.Forms, System.Drawing
  $b = [System.Windows.Forms.SystemInformation]::VirtualScreen
  $img = New-Object System.Drawing.Bitmap $b.Width, $b.Height
  try { [System.Drawing.Graphics]::FromImage($img).CopyFromScreen($b.Location, [System.Drawing.Point]::Empty, $b.Size); $img.Save("$PWD\testbilder\$name.png") } catch { Write-Host "Kein Bild: $_" }
}
function Install($arguments) {
  $p = Start-Process $Setup -ArgumentList $arguments -PassThru
  if (-not $p.WaitForExit(300000)) { Shot "haengt"; throw "Setup hängt" }
  Check ($p.ExitCode -eq 0) "Setup beendet mit $($p.ExitCode)"
}
function Running { @(Get-Process SpdlyClips -ErrorAction SilentlyContinue).Count }

# Ausgangslage wie bei 2.1: alte Programmdateien, eigene Datei, eigene Einstellungen
New-Item -ItemType Directory -Force "$app\_internal", "$env:APPDATA\SpdlyClips" | Out-Null
"alt" | Set-Content "$app\_internal\alt.txt"; "privat" | Set-Content "$app\meins.txt"
@{ output_dir = $clips; clip_seconds = 5; fps = 30; resolution = "1280x720"; notice = 2; schema = 4 } | ConvertTo-Json | Set-Content "$env:APPDATA\SpdlyClips\einstellungen.json"

$p = Start-Process "dist\SpdlyClips\SpdlyClips.exe" -ArgumentList "--selbsttest" -PassThru -Wait
Check ($p.ExitCode -eq 0) "Selbsttest der EXE ($($p.ExitCode))"
Install "/SILENT /SUPPRESSMSGBOXES /NORESTART /LOG=testbilder\setup1.log"
Check (Test-Path $exe) "Programm installiert"
Check (-not (Test-Path "$app\_internal\alt.txt")) "Alte Programmdateien ersetzt"
Check (Test-Path "$app\_internal\licenses\GPL-3.txt") "Lizenztexte liegen bei"
Check (Test-Path "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\SpdlyClips.lnk") "Startmenü"
Start-Sleep 30
Shot "gestartet"
Get-ChildItem "$env:APPDATA\SpdlyClips" | Out-Host
if (Test-Path "$env:APPDATA\SpdlyClips\fehler.txt") { Get-Content "$env:APPDATA\SpdlyClips\fehler.txt" }
Check ((Running) -eq 1) "SpdlyClips läuft nach der Installation"
Check (-not (Get-ItemProperty $run -ErrorAction SilentlyContinue).SpdlyClips) "Kein Autostart ohne Zustimmung"

function Press-F10 {
  $vorher = @(Get-ChildItem $clips -Recurse -Filter *.mp4).Count
  [K]::keybd_event(0x79, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 80; [K]::keybd_event(0x79, 0, 2, [UIntPtr]::Zero)
  for ($i = 0; $i -lt 40; $i++) {
    if (@(Get-ChildItem $clips -Recurse -Filter *.mp4 | Where-Object Name -NotLike "*.part.mp4").Count -gt $vorher) { return $true }
    Start-Sleep 1
  }
  return $false
}
Add-Type 'using System; using System.Runtime.InteropServices; public class K { [DllImport("user32.dll")] public static extern void keybd_event(byte k, byte s, uint f, UIntPtr e); }'
Check (Press-F10) "F10 speichert einen Clip"
$clip = (Get-ChildItem $clips -Recurse -Filter *.mp4)[0].FullName

# Update, während SpdlyClips läuft
$alt = (Get-Process SpdlyClips).Id
Install "/SILENT /SUPPRESSMSGBOXES /NORESTART"
Start-Sleep 20
Check ((Running) -eq 1 -and (Get-Process SpdlyClips).Id -ne $alt) "Update ersetzt das laufende Programm und startet neu"
Shot "nach_update"
Check ((Get-Content "$env:APPDATA\SpdlyClips\einstellungen.json" -Raw | ConvertFrom-Json).clip_seconds -eq 5) "Einstellungen bleiben"

# Update ab Version 2.2: Setup erkennen, prüfen und aus dem Programm heraus starten
$alt = (Get-Process SpdlyClips).Id
python bau/test_update.py $Setup
Check ($LASTEXITCODE -eq 0) "Update-Suche und Prüfsumme"
for ($i = 0; $i -lt 90 -and ((Running) -ne 1 -or (Get-Process SpdlyClips).Id -eq $alt); $i++) { Start-Sleep 1 }
Start-Sleep 10
Check ((Running) -eq 1 -and (Get-Process SpdlyClips).Id -ne $alt) "Update ab Version 2.2"

# Deinstallieren, während es läuft
$uhr = [Diagnostics.Stopwatch]::StartNew()
$p = Start-Process "$app\unins000.exe" -ArgumentList "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART" -PassThru -Wait
for ($i = 0; $i -lt 60 -and (Test-Path $exe); $i++) { Start-Sleep 1 }
Start-Sleep 3
Get-ChildItem $app -Recurse -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "übrig: $($_.FullName)" }
Check (-not (Test-Path $exe) -and (Running) -eq 0) "Programm entfernt ($([int]$uhr.Elapsed.TotalSeconds) Sekunden)"
Check ($uhr.Elapsed.TotalSeconds -lt 60) "Deinstallation hängt nicht"
Check (Test-Path "$app\meins.txt") "Eigene Datei bleibt"
Check (Test-Path $clip) "Clips bleiben"
Check (-not (Test-Path "$env:APPDATA\SpdlyClips")) "Einstellungen entfernt"
Check (-not (Get-ItemProperty $run -ErrorAction SilentlyContinue).SpdlyClips) "Autostart entfernt"

# ---------- Variante mit Python ----------
function PyIds { @(Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe'" | Where-Object { $_.CommandLine -like "*SpdlyClips\main.py*" } | ForEach-Object ProcessId) }
function Wait-New($alt) {
  for ($i = 0; $i -lt 240; $i++) { $neu = PyIds; if ($neu.Count -gt 0 -and -not ($neu | Where-Object { $alt -contains $_ })) { Start-Sleep 15; return (PyIds).Count -gt 0 }; Start-Sleep 1 }
  return $false
}
New-Item -ItemType Directory -Force "$env:APPDATA\SpdlyClips" | Out-Null
@{ output_dir = $clips; clip_seconds = 5; fps = 30; resolution = "1280x720"; notice = 2; schema = 4 } | ConvertTo-Json | Set-Content "$env:APPDATA\SpdlyClips\einstellungen.json"
Install "/SILENT /SUPPRESSMSGBOXES /NORESTART"
Start-Sleep 10
Expand-Archive $Paket "$env:RUNNER_TEMP\paket" -Force
$env:SPDLY_UPDATE = "1"
$p = Start-Process cmd.exe -ArgumentList "/d /c `"$env:RUNNER_TEMP\paket\SpdlyClips\Installieren.bat`" > testbilder\python.log 2>&1" -PassThru -WindowStyle Hidden
$ende = $p.WaitForExit(900000)
Get-Content testbilder\python.log
Check ($ende -and $p.ExitCode -eq 0) "Variante mit Python ersetzt das laufende Setup"
Check (Wait-New @()) "Variante mit Python läuft"
Check (-not (Test-Path $exe) -and -not (Test-Path "$app\unins000.exe") -and (Running) -eq 0) "Keine eigene EXE mehr da"
Check (Test-Path "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\SpdlyClips.lnk") "Startmenü"
Check (@(Get-ItemProperty HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\* | Where-Object DisplayName -EQ "SpdlyClips").Count -eq 1) "Ein Eintrag unter Installierte Apps"
Start-Sleep 15
Check (Press-F10) "F10 speichert einen Clip"
Shot "python"

$alt = PyIds
& "$app\.venv\Scripts\python.exe" bau/test_update.py $Paket
Check ($LASTEXITCODE -eq 0) "Update-Suche und Prüfsumme"
$uhr = [Diagnostics.Stopwatch]::StartNew()
Check (Wait-New $alt) "Update ohne Konsole ($([int]$uhr.Elapsed.TotalSeconds) Sekunden)"
Get-Content "$env:LOCALAPPDATA\SpdlyClips\Update\installation.log"

$code = "import sys; sys.path.insert(0, r'$app'); from spdly import win, uninstall; import os; win.set_autostart(True); assert 'main.py' in win.get_autostart(), win.get_autostart(); uninstall.remove_entries(); assert not win.get_autostart(); uninstall.launch(r'$clips')"
& "$app\.venv\Scripts\pythonw.exe" "$app\main.py" --beenden | Out-Null
for ($i = 0; $i -lt 60 -and (PyIds).Count -gt 0; $i++) { Start-Sleep 1 }
& "$app\.venv\Scripts\python.exe" -c $code
Check ($LASTEXITCODE -eq 0) "Autostart ein und aus, Deinstallation gestartet"
for ($i = 0; $i -lt 90 -and (Test-Path "$app\.venv"); $i++) { Start-Sleep 1 }
Start-Sleep 5
Get-ChildItem $app -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "übrig: $($_.FullName)" }
Check (-not (Test-Path "$app\main.py") -and -not (Test-Path "$app\.venv") -and -not (Test-Path "$app\spdly")) "Programm entfernt"
Check ((Test-Path "$app\meins.txt") -and (Test-Path $clip)) "Eigene Datei und Clips bleiben"
Check (-not (Test-Path "$env:APPDATA\SpdlyClips\einstellungen.json")) "Einstellungen entfernt"
Write-Host "Alle Tests bestanden"
