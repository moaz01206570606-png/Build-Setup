[Setup]
AppName=Universal Downloader
AppVersion=1.0
AppPublisher=Universal Downloader
DefaultDirName={autopf}\UniversalDownloader
DefaultGroupName=Universal Downloader
OutputDir=Output
OutputBaseFilename=UniversalDownloader_Setup
Compression=lzma
SolidCompression=yes
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\UniversalDownloader.exe

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: checkedonce

[Files]
Source: "dist\UniversalDownloader.exe"; DestDir: "{app}"; Flags: ignoreversion
; optional: put aria2c.exe and ffmpeg.exe in a "bin" folder next to this file to ship them inside the setup
Source: "bin\*"; DestDir: "{app}\bin"; Flags: ignoreversion recursesubdirs skipifsourcedoesntexist

[Icons]
Name: "{autoprograms}\Universal Downloader"; Filename: "{app}\UniversalDownloader.exe"
Name: "{autodesktop}\Universal Downloader"; Filename: "{app}\UniversalDownloader.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\UniversalDownloader.exe"; Description: "Run Universal Downloader"; Flags: nowait postinstall skipifsilent
