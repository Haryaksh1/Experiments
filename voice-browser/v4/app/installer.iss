; Turns the PyInstaller folder into one VoiceBrowser-Setup.exe. Built by build.py.
; Installs for the current user only, so no admin prompt.

[Setup]
AppName=VoiceBrowser
AppVersion=4.0
DefaultDirName={localappdata}\Programs\VoiceBrowser
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir={#OutDir}
OutputBaseFilename=VoiceBrowser-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\VoiceBrowser.exe

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"

[Files]
Source: "{#Dist}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\VoiceBrowser"; Filename: "{app}\VoiceBrowser.exe"
Name: "{autodesktop}\VoiceBrowser"; Filename: "{app}\VoiceBrowser.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\VoiceBrowser.exe"; Description: "Open VoiceBrowser"; Flags: nowait postinstall skipifsilent
