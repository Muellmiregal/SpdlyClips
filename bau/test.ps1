# SpdlyClips - Autor: SpeedDenis - KI-generiert
# Installiert, startet, aktualisiert und entfernt SpdlyClips auf einem echten Windows.
param([string]$Setup)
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
@{ output_dir = $clips; clip_seconds = 5; fps = 30; resolution = "1280x720"; notice = 1; schema = 4 } | ConvertTo-Json | Set-Content "$env:APPDATA\SpdlyClips\einstellungen.json"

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
Check ((Get-ItemProperty $run).SpdlyClips -like "*SpdlyClips.exe*--minimiert") "Autostart"

# F10 drücken wie auf der Tastatur
Add-Type 'using System; using System.Runtime.InteropServices; public class K { [DllImport("user32.dll")] public static extern void keybd_event(byte k, byte s, uint f, UIntPtr e); }'
[K]::keybd_event(0x79, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 80; [K]::keybd_event(0x79, 0, 2, [UIntPtr]::Zero)
for ($i = 0; $i -lt 40 -and -not (Get-ChildItem $clips -Recurse -Filter *.mp4 | Where-Object Name -NotLike "*.part.mp4"); $i++) { Start-Sleep 1 }
Get-ChildItem $clips -Recurse -File | ForEach-Object { Write-Host "$($_.FullName) $($_.Length)" }
Check ([bool](Get-ChildItem $clips -Recurse -Filter *.mp4)) "F10 speichert einen Clip"
$clip = (Get-ChildItem $clips -Recurse -Filter *.mp4)[0].FullName
Copy-Item $clip testbilder\clip.mp4

# Update, während SpdlyClips läuft
$alt = (Get-Process SpdlyClips).Id
# über das Übergangspaket, so wie es Version 2.1 macht
$paket = "$env:RUNNER_TEMP\paket"
Expand-Archive ($Setup -replace "-Setup", "" -replace "exe$", "zip") $paket -Force
$p = Start-Process cmd.exe -ArgumentList "/d /c `"$paket\SpdlyClips\Installieren.bat`"" -PassThru
Check ($p.WaitForExit(300000) -and $p.ExitCode -eq 0) "Update von Version 2.1"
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
$p = Start-Process "$app\unins000.exe" -ArgumentList "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART" -PassThru -Wait
for ($i = 0; $i -lt 60 -and (Test-Path $exe); $i++) { Start-Sleep 1 }
Start-Sleep 3
Get-ChildItem $app -Recurse -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "übrig: $($_.FullName)" }
Check (-not (Test-Path $exe) -and (Running) -eq 0) "Programm entfernt"
Check (Test-Path "$app\meins.txt") "Eigene Datei bleibt"
Check (Test-Path $clip) "Clips bleiben"
Check (-not (Test-Path "$env:APPDATA\SpdlyClips")) "Einstellungen entfernt"
Check (-not (Get-ItemProperty $run).SpdlyClips) "Autostart entfernt"
Write-Host "Alle Tests bestanden"
