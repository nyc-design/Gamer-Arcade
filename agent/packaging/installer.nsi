; Installer of the Arcade Agent for one Windows user. package.sh passes VERSION, SOURCE (the folder
; with gamer-arcade-agent.exe and uv.exe) and OUTFILE.
Unicode true
!include "MUI2.nsh"

!define RUN_KEY "Software\Microsoft\Windows\CurrentVersion\Run"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\GamerArcade"

Name "Gamer Arcade"
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\Programs\Gamer Arcade"
; Everything goes into the user's own folders and registry, so no administrator is needed.
RequestExecutionLevel user

!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\gamer-arcade-agent.exe"
!define MUI_FINISHPAGE_RUN_PARAMETERS "tray"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Section "Install"
  SetOutPath "$INSTDIR"
  File "${SOURCE}\gamer-arcade-agent.exe"
  File "${SOURCE}\uv.exe"
  WriteUninstaller "$INSTDIR\uninstall.exe"
  CreateShortcut "$SMPROGRAMS\Gamer Arcade.lnk" "$INSTDIR\gamer-arcade-agent.exe" "tray"
  ; Start the tray when the user signs in.
  WriteRegStr HKCU "${RUN_KEY}" "GamerArcade" '"$INSTDIR\gamer-arcade-agent.exe" tray'
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "Gamer Arcade"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "Publisher" "nyc-design"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\uninstall.exe"'
SectionEnd

Section "Uninstall"
  Delete "$INSTDIR\gamer-arcade-agent.exe"
  Delete "$INSTDIR\uv.exe"
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\Gamer Arcade.lnk"
  DeleteRegValue HKCU "${RUN_KEY}" "GamerArcade"
  DeleteRegKey HKCU "${UNINSTALL_KEY}"
SectionEnd
