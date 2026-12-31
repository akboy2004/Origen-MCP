; Build with reviewed Inno Setup compiler. No downloads, no runtime or host config changes.
#define AppVersion "0.34.0"
[Setup]
AppId=OrigenTechnologies.OrigenMCP.0.34.0
AppName=Origen MCP Gateway
AppVersion={#AppVersion}
AppPublisher=OrigenTechnologies
DefaultDirName={localappdata}\OrigenMCP\versions\{#AppVersion}
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=..\..\dist
OutputBaseFilename=Origen-MCP-{#AppVersion}-Windows-Setup
Compression=lzma2
SolidCompression=yes
Uninstallable=yes
DirExistsWarning=yes
[Files]
Source: "..\..\src\*"; DestDir: "{app}\src"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\..\docs\*"; DestDir: "{app}\docs"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\..\examples\*"; DestDir: "{app}\examples"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\windows-job.py"; DestDir: "{app}\scripts"; Flags: ignoreversion
Source: "..\windows-sandbox-check.ps1"; DestDir: "{app}\scripts"; Flags: ignoreversion
Source: "..\schema-validator.py"; DestDir: "{app}\scripts"; Flags: ignoreversion
Source: "..\setup.ps1"; DestDir: "{app}\scripts"; Flags: ignoreversion
Source: "..\..\package.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\plugin.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\mcp.json"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\SECURITY.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{userprograms}\Origen MCP {#AppVersion}\Documentation"; Filename: "{app}\README.md"
