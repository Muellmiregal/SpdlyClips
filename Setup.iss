; SpdlyClips - Autor: SpeedDenis - KI-generiert
#ifndef Version
  #define Version "0.0.0"
#endif
[Setup]
AppId={{8C5B2C56-6C0B-4D0B-9C1E-5B1D5A7C2E11}
AppName=SpdlyClips
AppVersion={#Version}
AppVerName=SpdlyClips {#Version}
AppPublisher=SpeedDenis
AppPublisherURL=https://github.com/Muellmiregal/SpdlyClips
AppComments=KI-generiert
VersionInfoVersion={#Version}
VersionInfoProductVersion={#Version}
VersionInfoProductTextVersion={#Version}
VersionInfoProductName=SpdlyClips
VersionInfoCompany=SpeedDenis
VersionInfoDescription=SpdlyClips Setup
VersionInfoCopyright=© 2026 SpeedDenis
DefaultDirName={localappdata}\Programs\SpdlyClips
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19041
OutputBaseFilename=SpdlyClips-Setup-{#Version}
SetupIconFile=spdly\assets\spdly.ico
UninstallDisplayIcon={app}\spdly\assets\spdly.ico
UninstallDisplayName=SpdlyClips
WizardStyle=modern
WizardImageFile=build\setup_gross.bmp
WizardSmallImageFile=build\setup_klein.bmp
InfoBeforeFile=LIZENZEN_UND_HINWEISE.txt
Compression=lzma2/max
SolidCompression=yes
CloseApplications=force
RestartApplications=no

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[Tasks]
Name: "desktop"; Description: "Symbol auf dem Desktop"

[InstallDelete]
; Programmdateien älterer Versionen. Eigene Dateien im Ordner bleiben liegen.
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\.venv"
Type: filesandordirs; Name: "{app}\spdly"
Type: filesandordirs; Name: "{app}\licenses"
Type: filesandordirs; Name: "{app}\python"
Type: files; Name: "{app}\SpdlyClips.exe"
Type: files; Name: "{app}\main.py"
Type: files; Name: "{app}\requirements.txt"

[Files]
Source: "paket\SpdlyClips\*"; DestDir: "{app}"; Excludes: "\Installieren.bat"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\SpdlyClips"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\main.py"""; WorkingDir: "{app}"; IconFilename: "{app}\spdly\assets\spdly.ico"
Name: "{autodesktop}\SpdlyClips"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\main.py"""; WorkingDir: "{app}"; IconFilename: "{app}\spdly\assets\spdly.ico"; Tasks: desktop

[Registry]
; Eintrag der Versionen 2.0 und 2.1 unter "Installierte Apps" ersetzen
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Uninstall\SpdlyClips"; ValueType: none; Flags: deletekey dontcreatekey
; Autostart setzt SpdlyClips selbst, hier wird er nur beim Deinstallieren entfernt
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "SpdlyClips"; Flags: uninsdeletevalue dontcreatekey

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\main.py"""; WorkingDir: "{app}"; Description: "SpdlyClips starten"; Flags: nowait postinstall skipifsilent
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\main.py"""; WorkingDir: "{app}"; Flags: nowait; Check: StartAfterUpdate

[UninstallDelete]
; Auch Dateien, die ein Update nach dem Setup dazugelegt hat
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\spdly"
Type: filesandordirs; Name: "{app}\licenses"
Type: filesandordirs; Name: "{app}\neu"
Type: files; Name: "{userappdata}\SpdlyClips\einstellungen.json"
Type: files; Name: "{userappdata}\SpdlyClips\einstellungen.tmp"
Type: files; Name: "{userappdata}\SpdlyClips\fehler.txt"
Type: dirifempty; Name: "{userappdata}\SpdlyClips"
Type: files; Name: "{localappdata}\SpdlyClips\spdly.lock"
Type: filesandordirs; Name: "{localappdata}\SpdlyClips\Puffer"
Type: filesandordirs; Name: "{localappdata}\SpdlyClips\Vorschau"
Type: filesandordirs; Name: "{localappdata}\SpdlyClips\Schnitt"
Type: filesandordirs; Name: "{localappdata}\SpdlyClips\Update"
Type: filesandordirs; Name: "{localappdata}\SpdlyClips\Bau"
Type: dirifempty; Name: "{localappdata}\SpdlyClips"
Type: dirifempty; Name: "{app}"

[Code]
function StartAfterUpdate: Boolean;
begin
  Result := WizardSilent and (ExpandConstant('{param:STARTEN|1}') = '1');
end;

{ Wartet, bis SpdlyClips beendet ist. Solange es läuft, lässt sich die Sperrdatei nicht löschen. }
procedure WaitForExit;
var
  Lock: String;
  I: Integer;
begin
  Lock := ExpandConstant('{localappdata}\SpdlyClips\spdly.lock');
  for I := 1 to 240 do
  begin
    if not FileExists(Lock) or DeleteFile(Lock) then
      Break;
    Sleep(500);
  end;
  Sleep(1000);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
  App: String;
begin
  Result := '';
  App := ExpandConstant('{app}');
  if FileExists(App + '\python\pythonw.exe') then
    Exec(App + '\python\pythonw.exe', '"' + App + '\main.py" --beenden', '', SW_HIDE, ewWaitUntilTerminated, Code)
  else if FileExists(App + '\SpdlyClips.exe') then
    Exec(App + '\SpdlyClips.exe', '--beenden', '', SW_HIDE, ewWaitUntilTerminated, Code)
  else if FileExists(App + '\.venv\Scripts\pythonw.exe') then
    Exec(App + '\.venv\Scripts\pythonw.exe', '"' + App + '\main.py" --beenden', '', SW_HIDE, ewWaitUntilTerminated, Code);
  WaitForExit;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Code: Integer;
begin
  if CurUninstallStep = usUninstall then
  begin
    Exec(ExpandConstant('{app}\python\pythonw.exe'), ExpandConstant('"{app}\main.py" --beenden'), '', SW_HIDE, ewWaitUntilTerminated, Code);
    WaitForExit;
  end;
end;
