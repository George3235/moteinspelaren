; Recipe for Inno Setup: makes dist\Moteinspelaren-<version>-installation.exe from the
; folder that PyInstaller built. Run everything with: installer\build.ps1
; Installs for the signed-in user only, so no administrator is needed.
#ifndef AppVersion
  #error Run installer\build.ps1, it passes the version
#endif
#define AppName "Mötesinspelaren"
#define Exe "Moteinspelaren.exe"
; Where the app keeps meetings (moteinspelaren/paths.py). Another name can be passed to test
; the uninstaller without risking real meetings.
#ifndef DataFolder
  #define DataFolder "Moteinspelaren"
#endif
#define Repo "https://github.com/George3235/moteinspelaren"

[Setup]
; Never change AppId: it is how an update finds the version already installed.
AppId={{689E61E9-A4EB-41C8-8389-E75FD03F3FBC}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=George3235
AppPublisherURL={#Repo}
AppSupportURL={#Repo}
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\Moteinspelaren
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
; Same name as MUTEX in moteinspelaren/instance.py: asks the user to close the app first.
AppMutex=Moteinspelaren-app
LicenseFile=..\LICENSE
SetupIconFile=..\src\moteinspelaren\web\logo.ico
UninstallDisplayIcon={app}\{#Exe}
OutputDir=..\dist
OutputBaseFilename=Moteinspelaren-{#AppVersion}-installation
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "sv"; MessagesFile: "compiler:Languages\Swedish.isl"

[Tasks]
Name: "desktopicon"; Description: "Skapa en genväg på skrivbordet"

[InstallDelete]
; An update must not leave old program files among the new ones. No user data is here.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\Moteinspelaren\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "..\build\MicrosoftEdgeWebview2Setup.exe"; Flags: dontcopy

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#Exe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#Exe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#Exe}"; Description: "Starta {#AppName}"; Flags: nowait postinstall skipifsilent

[Code]
const
  WebView2 = 'Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';

function HasWebView2: Boolean;
var
  Version: String;
begin
  Result := (RegQueryStringValue(HKLM32, 'SOFTWARE\' + WebView2, 'pv', Version)
    or RegQueryStringValue(HKCU, 'Software\' + WebView2, 'pv', Version))
    and (Version <> '') and (Version <> '0.0.0.0');
end;

{ Windows 11 has WebView2; some Windows 10 computers do not. Microsoft's small program
  downloads it, so the user is asked before anything touches the internet. }
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  Result := '';
  if HasWebView2 then
    exit;
  if SuppressibleMsgBox('Appen behöver Microsoft Edge WebView2 för att visa sitt fönster, och det '
    + 'saknas på datorn.' #13#10#13#10 'Vill du hämta och installera det från Microsoft nu? '
    + 'Det kräver internet.', mbConfirmation, MB_YESNO, IDNO) = IDYES then
  begin
    WizardForm.StatusLabel.Caption := 'Installerar Microsoft Edge WebView2 ...';
    ExtractTemporaryFile('MicrosoftEdgeWebview2Setup.exe');
    Exec(ExpandConstant('{tmp}\MicrosoftEdgeWebview2Setup.exe'), '/silent /install', '',
      SW_SHOW, ewWaitUntilTerminated, Code);
  end;
  if not HasWebView2 then
    Result := 'Mötesinspelaren kan inte installeras utan Microsoft Edge WebView2. '
      + 'Kontrollera internet och kör installationen igen.';
end;

{ Deleting meetings must be a choice: No is the default, also in a silent uninstall. }
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Data: String;
begin
  Data := ExpandConstant('{localappdata}\{#DataFolder}');
  if (CurUninstallStep <> usPostUninstall) or not DirExists(Data) then
    exit;
  if SuppressibleMsgBox('Vill du också radera alla möten, sammanfattningar, listor och nedladdade '
    + 'modeller?' #13#10#13#10 'Det går inte att ångra. Väljer du Nej ligger de kvar och används '
    + 'om du installerar appen igen.', mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES then
  begin
    if not DelTree(Data, True, True, True) then
      SuppressibleMsgBox('Allt gick inte att radera. Resten ligger kvar i' #13#10 + Data,
        mbError, MB_OK, IDOK);
  end;
end;
