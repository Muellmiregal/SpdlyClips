# SpdlyClips - Autor: SpeedDenis - KI-generiert
# Installiert, startet, aktualisiert und entfernt SpdlyClips auf einem echten Windows ohne eigenes Python.
param([string]$Version)
$ErrorActionPreference = "Stop"
$app = "$env:LOCALAPPDATA\Programs\SpdlyClips"
$clips = "$env:RUNNER_TEMP\Clips"
$settings = "$env:APPDATA\SpdlyClips\einstellungen.json"
$run = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
$links = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\SpdlyClips.lnk"
New-Item -ItemType Directory -Force testbilder, $clips | Out-Null
Add-Type 'using System; using System.Runtime.InteropServices; public class K { [DllImport("user32.dll")] public static extern void keybd_event(byte k, byte s, uint f, UIntPtr e); }'

function Check($ok, $text) { if ($ok) { Write-Host "OK     $text" } else { throw "FEHLER $text" } }
function Settings {
  New-Item -ItemType Directory -Force (Split-Path $settings) | Out-Null
  @{ output_dir = $clips; clip_seconds = 5; fps = 30; resolution = "1280x720"; notice = 2; schema = 4 } | ConvertTo-Json | Set-Content $settings
}
function Setup($file) {
  $p = Start-Process $file -ArgumentList "/SILENT /SUPPRESSMSGBOXES /NORESTART" -PassThru
  if (-not $p.WaitForExit(400000)) { throw "Setup hängt" }
  Check ($p.ExitCode -eq 0) "Setup beendet mit $($p.ExitCode)"
}
function Ids { @(Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | Where-Object { $_.CommandLine -like "*SpdlyClips\main.py*" } | ForEach-Object ProcessId) }
function New-Start($alt, $sekunden = 240) {
  for ($i = 0; $i -lt $sekunden; $i++) {
    $neu = Ids
    if ($neu.Count -eq 1 -and $alt -notcontains $neu[0]) { Start-Sleep 12; return ((Ids).Count -eq 1) }
    Start-Sleep 1
  }
  return $false
}
function F10 {
  $vorher = @(Get-ChildItem $clips -Recurse -Filter *.mp4).Count
  [K]::keybd_event(0x79, 0, 0, [UIntPtr]::Zero); Start-Sleep -Milliseconds 80; [K]::keybd_event(0x79, 0, 2, [UIntPtr]::Zero)
  for ($i = 0; $i -lt 40; $i++) {
    if (@(Get-ChildItem $clips -Recurse -Filter *.mp4 | Where-Object Name -NotLike "*.part.mp4").Count -gt $vorher) { return $true }
    Start-Sleep 1
  }
  return $false
}
function Entries { @(Get-ItemProperty HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\* -ErrorAction SilentlyContinue | Where-Object DisplayName -EQ "SpdlyClips") }
function Autostart { (Get-ItemProperty $run -ErrorAction SilentlyContinue).SpdlyClips }
function Gone { -not (Test-Path "$app\python") -and -not (Test-Path "$app\main.py") -and -not (Test-Path "$app\spdly") }
function Update-Test {
  $alt = Ids
  & "$app\python\python.exe" -X utf8 bau/test_update.py $app Output
  Check ($LASTEXITCODE -eq 0) "Update-Suche und Prüfsummen"
  $uhr = [Diagnostics.Stopwatch]::StartNew()
  $ok = New-Start $alt
  Get-Content "$env:LOCALAPPDATA\SpdlyClips\Update\installation.log"
  Check $ok "Kleines Update im Hintergrund ($([int]$uhr.Elapsed.TotalSeconds) Sekunden)"
}

# Kein installiertes Python darf mithelfen
$env:PATH = ($env:PATH -split ";" | Where-Object { $_ -notlike "*Python*" }) -join ";"
Remove-Item Env:PYTHONUTF8, Env:pythonLocation -ErrorAction SilentlyContinue

Write-Host "---------- Setup"
Settings
"privat" | ForEach-Object { New-Item -ItemType Directory -Force $app | Out-Null; $_ | Set-Content "$app\meins.txt" }
Setup "Output\SpdlyClips-Setup-$Version.exe"
Check (New-Start @()) "SpdlyClips läuft nach dem Setup"
Check (Test-Path $links) "Startmenü"
Check (-not (Autostart)) "Kein Autostart ohne Zustimmung"
Check (F10) "F10 speichert einen Clip"
Update-Test
& "$app\python\python.exe" -X utf8 bau/test_rand.py $app
Check ($LASTEXITCODE -eq 0) "Aufnahme ohne gelben Rand"
Check ((Entries).Count -eq 1) "Ein Eintrag unter Installierte Apps"
Start-Process "$app\unins000.exe" -ArgumentList "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART" -Wait
for ($i = 0; $i -lt 60 -and -not (Gone); $i++) { Start-Sleep 1 }
Check (Gone) "Setup-Version deinstalliert"
Check ((Test-Path "$app\meins.txt") -and @(Get-ChildItem $clips -Recurse -Filter *.mp4).Count -gt 0) "Eigene Datei und Clips bleiben"
Check (-not (Test-Path $settings) -and (Entries).Count -eq 0) "Einstellungen und Eintrag entfernt"

Write-Host "---------- Umstieg von 2.2.1 mit dem Paket"
Settings
Invoke-WebRequest "https://github.com/Muellmiregal/SpdlyClips/releases/download/v2.2.1/SpdlyClips-Setup-2.2.1.exe" -OutFile "$env:RUNNER_TEMP\alt.exe"
Setup "$env:RUNNER_TEMP\alt.exe"
Start-Sleep 15
Check (@(Get-Process SpdlyClips -ErrorAction SilentlyContinue).Count -eq 1) "Version 2.2.1 läuft"
Expand-Archive "Output\SpdlyClips-$Version.zip" "$env:RUNNER_TEMP\paket" -Force
$paket = "$env:RUNNER_TEMP\paket\SpdlyClips"
$p = Start-Process "$paket\python\pythonw.exe" -ArgumentList "installieren.py --fenster --auto" -WorkingDirectory $paket -PassThru
Check ($p.WaitForExit(400000)) "Installationsfenster schließt sich"
Get-Content "$env:LOCALAPPDATA\SpdlyClips\Update\status.txt"
Check ($p.ExitCode -eq 0) "Installation mit Fenster ($($p.ExitCode))"
Check (New-Start @()) "SpdlyClips läuft"
Check (-not (Test-Path "$app\SpdlyClips.exe") -and -not (Test-Path "$app\_internal") -and -not (Test-Path "$app\unins000.exe")) "Alte Dateien entfernt"
Check ((Entries).Count -eq 1 -and (Entries)[0].DisplayVersion -eq $Version) "Ein Eintrag mit Version $Version"
$werte = Get-Content $settings -Raw | ConvertFrom-Json
Check ($werte.clip_seconds -eq 5 -and $werte.last_version -eq $Version) "Einstellungen bleiben"
Check (F10) "F10 speichert einen Clip"
Update-Test

Write-Host "---------- Kleines Update von 2.3.0"
Invoke-WebRequest "https://github.com/Muellmiregal/SpdlyClips/releases/download/v2.3.0/SpdlyClips-2.3.0.zip" -OutFile "$env:RUNNER_TEMP\v230.zip"
Expand-Archive "$env:RUNNER_TEMP\v230.zip" "$env:RUNNER_TEMP\v230" -Force
$alt = Ids
Push-Location "$env:RUNNER_TEMP\v230\SpdlyClips"
& python\python.exe -X utf8 installieren.py
Pop-Location
Check (New-Start $alt) "Version 2.3.0 läuft"
Check ((Get-Content "$app\spdly\__init__.py" -Raw) -match "2\.3\.0") "Es ist wirklich 2.3.0"
$alt = Ids
$out = (Resolve-Path Output).Path
& "$app\python\python.exe" -X utf8 -c "import sys; sys.path.insert(0, r'$app'); from spdly import updater as u; x = u.find_local(r'$out'); print(x); i = u.zip_info(r'$out\Update-SpdlyClips-$Version.zip'); assert u.usable(i), 'Laufzeit passt nicht'; u.install(r'$out\Update-SpdlyClips-$Version.zip')"
Check ($LASTEXITCODE -eq 0) "2.3.0 nimmt das kleine Update an"
Check (New-Start $alt) "Update von 2.3.0 läuft"
Check ((Get-Content $settings -Raw | ConvertFrom-Json).last_version -eq $Version) "Neue Version $Version ist aktiv"

Write-Host "---------- Ganzes Paket über laufende Version, wie der Knopf in 2.1"
$alt = Ids
$env:SPDLY_UPDATE = "1"
$p = Start-Process cmd.exe -ArgumentList "/d /c `"$paket\Installieren.bat`"" -PassThru -WindowStyle Hidden
Check ($p.WaitForExit(400000) -and $p.ExitCode -eq 0) "Installieren.bat ohne Fenster"
Check (New-Start $alt) "SpdlyClips läuft wieder"
$test = & "$app\python\python.exe" -X utf8 "$app\main.py" --selbsttest
Write-Host $test
Check ($LASTEXITCODE -eq 0 -and "$test" -notmatch "BLOCKIERT") "Alle Bausteine laden"

Write-Host "---------- Autostart und Deinstallation"
& "$app\python\pythonw.exe" "$app\main.py" --beenden | Out-Null
for ($i = 0; $i -lt 60 -and (Ids).Count -gt 0; $i++) { Start-Sleep 1 }
$code = "import sys; sys.path.insert(0, r'$app'); from spdly import win, uninstall; win.set_autostart(True); assert 'main.py' in win.get_autostart(), win.get_autostart(); uninstall.remove_entries(); assert not win.get_autostart(); uninstall.launch(r'$clips')"
& "$app\python\python.exe" -c $code
Check ($LASTEXITCODE -eq 0) "Autostart ein und aus, Deinstallation gestartet"
for ($i = 0; $i -lt 90 -and -not (Gone); $i++) { Start-Sleep 1 }
Start-Sleep 5
Get-ChildItem $app -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "übrig: $($_.FullName)" }
Check (Gone) "Programm entfernt"
Check ((Test-Path "$app\meins.txt") -and @(Get-ChildItem $clips -Recurse -Filter *.mp4).Count -gt 0) "Eigene Datei und Clips bleiben"
Check (-not (Test-Path $settings) -and (Entries).Count -eq 0 -and -not (Test-Path $links)) "Einstellungen, Eintrag und Startmenü entfernt"
Write-Host "Alle Tests bestanden"
