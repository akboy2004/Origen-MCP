; Build with NSIS 3 and a trusted release ZIP. Per-user only.
Unicode true
RequestExecutionLevel user
!include "MUI2.nsh"
!include "x64.nsh"
!ifndef SHA
 !error "Supply the trusted full V64 release SHA"
!endif
!define ROOTKEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\OrigenMCP64"
Name "Origen MCP V64"
BrandingText "Origen Technologies  /  V64 private preview"
OutFile "${DEST}"
InstallDir "$LOCALAPPDATA\Origen-Setup-V64"
SetCompressor /SOLID lzma
VIProductVersion "64.0.0.0"
VIAddVersionKey "ProductName" "Origen MCP V64"
VIAddVersionKey "FileDescription" "Origen MCP V64 per-user setup"
VIAddVersionKey "FileVersion" "64.0.0.0"
VIAddVersionKey "LegalCopyright" "Origen Technologies"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TEXT "Install the complete V64 files and Start Menu controls for your Windows account. Close Codex and Studio first. Open MCP Hub to add servers or ChatGPT Studio to review requests. Node.js LTS is required. WinGet installation requires separate confirmation. Keep OS protections enabled."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_FUNCTION Connect
!define MUI_FINISHPAGE_RUN_TEXT "Open Node.js setup and ChatGPT Studio options"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
Function .onInit
 ${IfNot} ${RunningX64}
  MessageBox MB_ICONSTOP "Use Windows x64."
  Abort
 ${EndIf}
 StrCpy $INSTDIR "$LOCALAPPDATA\Origen-Setup-V64"
FunctionEnd
Function un.onInit
 StrCpy $INSTDIR "$LOCALAPPDATA\Origen-Setup-V64"
FunctionEnd
Function Connect
 ExecShell "open" "$INSTDIR\Origen_V64\SETUP.cmd"
FunctionEnd
Section "Origen MCP"
 SetShellVarContext current
 IfFileExists "$INSTDIR\*.*" 0 fresh
 MessageBox MB_ICONEXCLAMATION "Setup files already exist. Use Maintenance to repair or uninstall this build first."
 Abort
fresh:
 SetOutPath "$INSTDIR"
 File /oname=Origen_MCP_V64.zip "../docs/download/Origen_MCP_V64.zip"
 DetailPrint "Checking the embedded archive and extracting application files"
 ClearErrors
 ExecWait `"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "try { $$ErrorActionPreference='Stop'; if ((Get-FileHash -LiteralPath '.\Origen_MCP_V64.zip' -Algorithm SHA256).Hash -ne '${SHA}') {exit 1}; Expand-Archive -LiteralPath '.\Origen_MCP_V64.zip' -DestinationPath .; exit 0 } catch {exit 1}"` $0
 IfErrors fail
 IntCmp $0 0 ok fail fail
fail:
 MessageBox MB_ICONSTOP "Setup could not verify or extract V64. Keep Windows protections enabled. Check your private installation folder."
 Abort
ok:
 WriteUninstaller "$INSTDIR\Uninstall.exe"
 CreateDirectory "$SMPROGRAMS\Origen MCP V64"
 CreateShortcut "$SMPROGRAMS\Origen MCP V64\Origen.lnk" "$INSTDIR\Origen_V64\ORIGEN.cmd"
 CreateShortcut "$SMPROGRAMS\Origen MCP V64\Connect.lnk" "$INSTDIR\Origen_V64\SETUP.cmd"
 CreateShortcut "$SMPROGRAMS\Origen MCP V64\ChatGPT Studio.lnk" "$INSTDIR\Origen_V64\CHATGPT.cmd"
 CreateShortcut "$SMPROGRAMS\Origen MCP V64\Link ChatGPT.lnk" "$INSTDIR\Origen_V64\LINK_CHATGPT.cmd"
 CreateShortcut "$SMPROGRAMS\Origen MCP V64\MCP Hub.lnk" "$INSTDIR\Origen_V64\HUB.cmd"
 CreateShortcut "$SMPROGRAMS\Origen MCP V64\Continue project.lnk" "$INSTDIR\Origen_V64\SESSION.cmd"
 CreateShortcut "$SMPROGRAMS\Origen MCP V64\Studio.lnk" "$INSTDIR\Origen_V64\STUDIO.cmd"
 CreateShortcut "$SMPROGRAMS\Origen MCP V64\Project notes.lnk" "$INSTDIR\Origen_V64\PROJECTS.cmd"
 CreateShortcut "$SMPROGRAMS\Origen MCP V64\Maintenance.lnk" "$INSTDIR\Origen_V64\MAINTAIN.cmd"
 CreateShortcut "$SMPROGRAMS\Origen MCP V64\Options.lnk" "$INSTDIR\Origen_V64\OPTIONS.cmd"
 WriteRegStr HKCU "${ROOTKEY}" "DisplayName" "Origen MCP V64"
 WriteRegStr HKCU "${ROOTKEY}" "DisplayVersion" "64.0"
 WriteRegStr HKCU "${ROOTKEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
 WriteRegStr HKCU "${ROOTKEY}" "Publisher" "Origen Technologies"
 WriteRegDWORD HKCU "${ROOTKEY}" "NoModify" 1
 WriteRegDWORD HKCU "${ROOTKEY}" "NoRepair" 1
SectionEnd
Section "Uninstall"
 SetShellVarContext current
 IfFileExists "$LOCALAPPDATA\OrigenMCP-V64\*.*" 0 remove
 MessageBox MB_OKCANCEL "Close applications. In Maintenance choose U and type UNINSTALL to remove the registered runtime. Private projects and backups stay on your computer." IDOK launch
 Abort
launch:
 ExecShell "open" "$INSTDIR\Origen_V64\MAINTAIN.cmd"
 MessageBox MB_OKCANCEL "After Maintenance finishes, click OK to remove setup files. Cancel to keep setup." IDOK check
 Abort
check:
 IfFileExists "$LOCALAPPDATA\OrigenMCP-V64\*.*" 0 remove
 MessageBox MB_ICONEXCLAMATION "Active installation remains. No setup files were removed."
 Abort
remove:
 SetOutPath "$INSTDIR"
 ; Only names from the verified embedded ZIP. Refuse directories with reparse points.
 InitPluginsDir
 SetOutPath "$PLUGINSDIR"
 File "cleanup.ps1"
 SetOutPath "$INSTDIR"
 ClearErrors
 ExecWait `"$SYSDIR\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -File "$PLUGINSDIR\cleanup.ps1" -Digest "${SHA}"` $0
 IfErrors retained
 IntCmp $0 0 success retained retained
retained:
 MessageBox MB_ICONEXCLAMATION "Check the retained setup files manually. The archive or folder may have changed."
 Abort
success:
 Delete "$INSTDIR\Origen_MCP_V64.zip"
 Delete "$INSTDIR\Uninstall.exe"
 Delete "$SMPROGRAMS\Origen MCP V64\Connect.lnk"
 Delete "$SMPROGRAMS\Origen MCP V64\ChatGPT Studio.lnk"
 Delete "$SMPROGRAMS\Origen MCP V64\Link ChatGPT.lnk"
 Delete "$SMPROGRAMS\Origen MCP V64\MCP Hub.lnk"
 Delete "$SMPROGRAMS\Origen MCP V64\Continue project.lnk"
 Delete "$SMPROGRAMS\Origen MCP V64\Studio.lnk"
 Delete "$SMPROGRAMS\Origen MCP V64\Project notes.lnk"
 Delete "$SMPROGRAMS\Origen MCP V64\Maintenance.lnk"
 Delete "$SMPROGRAMS\Origen MCP V64\Options.lnk"
 RMDir "$SMPROGRAMS\Origen MCP V64"
 DeleteRegKey HKCU "${ROOTKEY}"
 SetOutPath "$TEMP"
 RMDir "$INSTDIR"
SectionEnd
