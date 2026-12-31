; Inno Setup 6 script for MissionGuard-Setup.exe
; Build with: ISCC.exe packaging\MissionGuard.iss

#define MyAppName "MissionGuard"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "MissionGuard"
#define MyAppExeName "MissionGuard.exe"

[Setup]
AppId={{8C4D9E2A-6F31-4B8E-9A15-3E7B5F4C2D10}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=..\dist\installer
OutputBaseFilename=MissionGuard-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "autostart"; Description: "Start MissionGuard automatically with Windows (system tray)"; GroupDescription: "Startup:"

[Files]
Source: "..\dist\MissionGuard\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Chrome Extension Folder"; Filename: "{app}\_internal\extension"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "MissionGuard"; ValueData: """{app}\{#MyAppExeName}"" --hidden"; Flags: uninsdeletevalue; Tasks: autostart
Root: HKCU; Subkey: "Software\Google\Chrome\NativeMessagingHosts\com.missionguard.host"; Flags: uninsdeletekey

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Messages]
FinishedLabel=Setup has finished installing [name].%n%nFirst-time Chrome setup:%n1. Open chrome://extensions and enable Developer mode.%n2. Click "Load unpacked" and select the extension folder inside the MissionGuard install directory (or _internal\extension).%n3. Copy the 32-character Extension ID and paste it into MissionGuard -> Application Settings -> Register Native Host.
