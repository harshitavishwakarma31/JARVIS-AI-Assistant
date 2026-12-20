; Inno Setup script (https://jrsoftware.org/isinfo.php): turns dist\JARVIS into JARVIS-Setup.exe
[Setup]
AppName=JARVIS AI Assistant
AppVersion=1.0.0
DefaultDirName={autopf}\JARVIS
DefaultGroupName=JARVIS
OutputBaseFilename=JARVIS-Setup
Compression=lzma
SolidCompression=yes

[Files]
Source: "dist\JARVIS\*"; DestDir: "{app}"; Flags: recursesubdirs

[Icons]
Name: "{group}\JARVIS"; Filename: "{app}\JARVIS.exe"
Name: "{autodesktop}\JARVIS"; Filename: "{app}\JARVIS.exe"

[Run]
Filename: "{app}\JARVIS.exe"; Description: "Launch JARVIS"; Flags: nowait postinstall skipifsilent
