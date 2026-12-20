#ifndef MyAppVersion
  #define MyAppVersion "1.3.0"
#endif
#ifndef StageDir
  #define StageDir "dist\Vicehub-Standalone-" + MyAppVersion
#endif
#ifndef OutDir
  #define OutDir "dist"
#endif

[Setup]
AppId={{8D6B4F9E-3C2A-4D1B-9F7E-2A4E6C8D1B05}
AppName=Vicehub
AppVersion={#MyAppVersion}
AppPublisher=Vicehub
DefaultDirName={localappdata}\Programs\Vicehub
DefaultGroupName=Vicehub
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#OutDir}
OutputBaseFilename=Vicehub-Setup-{#MyAppVersion}
SetupIconFile=Vicehub.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "{#StageDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Vicehub"; Filename: "{app}\Vicehub.exe"
Name: "{autodesktop}\Vicehub"; Filename: "{app}\Vicehub.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Vicehub.exe"; Description: "Launch Vicehub"; Flags: nowait postinstall skipifsilent
