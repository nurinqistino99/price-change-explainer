; Inno Setup script: turns dist\PriceChangeExplainer into one Windows installer.
; Build:  iscc /DAppVersion=1.0.0 installer\setup.iss   (from the repository root)
; Output: dist\PriceChangeExplainer-Setup-<version>.exe

#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{6C0B8E2A-4F3D-4B7A-9C51-2E7D0F3A9B11}
AppName=Price Change Explainer
AppVersion={#AppVersion}
AppPublisher=Capstone 1 student project
DefaultDirName={autopf}\PriceChangeExplainer
DefaultGroupName=Price Change Explainer
OutputDir=..\dist
OutputBaseFilename=PriceChangeExplainer-Setup-{#AppVersion}
SetupIconFile=app.ico
UninstallDisplayIcon={app}\PriceChangeExplainer.exe
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
WizardStyle=modern
LicenseFile=..\LICENSE

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "..\dist\PriceChangeExplainer\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Price Change Explainer"; Filename: "{app}\PriceChangeExplainer.exe"
Name: "{group}\Uninstall Price Change Explainer"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Price Change Explainer"; Filename: "{app}\PriceChangeExplainer.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\PriceChangeExplainer.exe"; Description: "Start Price Change Explainer now"; Flags: nowait postinstall skipifsilent

[Code]
// Settings, logs and saved comparisons live in %APPDATA%\PriceChangeExplainer, outside the
// install folder, so an update keeps them. On uninstall, ask before removing them (default: No).
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{userappdata}\PriceChangeExplainer');
    if DirExists(DataDir) then
      if MsgBox('Also remove my data (settings with the AI key, logs and saved comparisons)?',
                mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DelTree(DataDir, True, True, True);
  end;
end;
