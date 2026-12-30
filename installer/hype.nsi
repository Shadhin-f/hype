; Installs Hype for the current user, without administrator rights. Built by build.py.
Unicode true
SetCompressor /SOLID lzma
!include "MUI2.nsh"
!include "x64.nsh"
!include "WinVer.nsh"

!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\HypeDragon"
!define PAGE "https://github.com/Shadhin-f/hype"

Name "Hype"
OutFile "..\dist\Hype-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\Hype"
InstallDirRegKey HKCU "${KEY}" "InstallLocation"
RequestExecutionLevel user
ManifestDPIAware true
BrandingText "Hype ${VERSION}"

VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "Hype"
VIAddVersionKey "FileDescription" "Hype, the desktop dragon - Setup"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "MIT License"

!define MUI_ICON "hype.ico"
!define MUI_UNICON "hype.ico"
!define MUI_WELCOMEPAGE_TITLE "Hype, the desktop dragon"
!define MUI_WELCOMEPAGE_TEXT "Hype sits on your desktop and operates your PC when you ask, by voice or by typing.$\r$\n$\r$\nIt needs one of these, installed and signed in:$\r$\n$\r$\n   -  Claude Code, with a Claude plan$\r$\n   -  Codex or the ChatGPT app, with a ChatGPT plan$\r$\n$\r$\nYou can also add that afterwards. No administrator rights are needed."
!define MUI_FINISHPAGE_RUN "$INSTDIR\runtime\pythonw.exe"
!define MUI_FINISHPAGE_RUN_PARAMETERS "-X utf8 -m pet.keeper"
!define MUI_FINISHPAGE_RUN_TEXT "Start Hype"
!define MUI_FINISHPAGE_TEXT "Hype will sit at the bottom right of your screen.$\r$\n$\r$\nClick it to type, right-click it for everything else. Right-click > Dashboard shows whether Claude or ChatGPT is ready."
!define MUI_FINISHPAGE_LINK "How to use Hype"
!define MUI_FINISHPAGE_LINK_LOCATION "${PAGE}#readme"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "..\LICENSE"
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

; A running program cannot be opened for writing.
!macro CLOSED
  again:
  IfFileExists "$INSTDIR\runtime\pythonw.exe" 0 closed
  ClearErrors
  FileOpen $0 "$INSTDIR\runtime\pythonw.exe" a
  IfErrors 0 free
  MessageBox MB_RETRYCANCEL|MB_ICONINFORMATION "Hype is still running.$\r$\n$\r$\nRight-click the dragon, choose Quit, then press Retry." /SD IDCANCEL IDRETRY again
  SetErrorLevel 2
  Abort "Hype is still running."
  free:
  FileClose $0
  closed:
!macroend

Function .onInit
  ${IfNot} ${RunningX64}
  ${OrIfNot} ${AtLeastWin10}
    MessageBox MB_OK|MB_ICONSTOP "Hype needs 64-bit Windows 10 or 11." /SD IDOK
    Abort
  ${EndIf}
FunctionEnd

Section "Hype" MAIN
  SectionIn RO
  !insertmacro CLOSED
  ; an older version, and only that: never a folder that merely has the same name
  IfFileExists "$INSTDIR\pet\keeper.py" 0 fresh
  RMDir /r "$INSTDIR\runtime"
  RMDir /r "$INSTDIR\fastpc"
  RMDir /r "$INSTDIR\pet"
  fresh:
  SetOutPath "$INSTDIR\runtime"
  File /r "..\build\Hype\runtime\*"
  SetOutPath "$INSTDIR\fastpc"
  File /r "..\build\Hype\fastpc\*"
  SetOutPath "$INSTDIR\pet"
  File /r "..\build\Hype\pet\*"
  SetOutPath "$INSTDIR"
  File "..\build\Hype\LICENSE"
  File "..\build\Hype\THIRD-PARTY.md"
  File "..\build\Hype\hype.ico"
  SetOverwrite off  ; your own settings stay
  File "..\build\Hype\config.json"
  SetOverwrite on
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\Hype.lnk" "$INSTDIR\runtime\pythonw.exe" "-X utf8 -m pet.keeper" "$INSTDIR\hype.ico"
  WriteRegStr HKCU "${KEY}" "DisplayName" "Hype"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${KEY}" "Publisher" "Shadhin-f"
  WriteRegStr HKCU "${KEY}" "URLInfoAbout" "${PAGE}"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\hype.ico"
  WriteRegStr HKCU "${KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${KEY}" "EstimatedSize" ${SIZE}
  WriteRegDWORD HKCU "${KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${KEY}" "NoRepair" 1
SectionEnd

Section "Shortcut on the desktop" DESK
  CreateShortcut "$DESKTOP\Hype.lnk" "$INSTDIR\runtime\pythonw.exe" "-X utf8 -m pet.keeper" "$INSTDIR\hype.ico"
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${MAIN} "The dragon, with everything it needs."
  !insertmacro MUI_DESCRIPTION_TEXT ${DESK} "Starts Hype with a double-click."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Section "Uninstall"
  IfFileExists "$INSTDIR\pet\keeper.py" +3 0
  SetErrorLevel 2
  Abort "Hype is not in this folder."
  !insertmacro CLOSED
  ; the start with Windows, if it starts this copy
  SetOutPath "$INSTDIR"
  nsExec::Exec '"$INSTDIR\runtime\pythonw.exe" -X utf8 -m pet.autostart --remove'
  Pop $0
  SetOutPath "$TEMP"
  RMDir /r "$INSTDIR\runtime"
  RMDir /r "$INSTDIR\fastpc"
  RMDir /r "$INSTDIR\pet"
  Delete "$INSTDIR\config.json"
  Delete "$INSTDIR\actions.log"
  Delete "$INSTDIR\hype.log"
  Delete "$INSTDIR\LICENSE"
  Delete "$INSTDIR\THIRD-PARTY.md"
  Delete "$INSTDIR\hype.ico"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\Hype.lnk"
  Delete "$DESKTOP\Hype.lnk"
  DeleteRegKey HKCU "${KEY}"
  MessageBox MB_YESNO|MB_ICONQUESTION|MB_DEFBUTTON2 "Also delete what Hype remembers: its mind map, your choices, unfinished tasks and chosen models?" /SD IDNO IDNO keep
  RMDir /r "$PROFILE\.fastpc\memory"
  Delete "$PROFILE\.fastpc\places.json"
  Delete "$PROFILE\.fastpc\models.json"
  Delete "$PROFILE\.fastpc\shot.json"
  Delete "$PROFILE\.fastpc\side.json"
  RMDir "$PROFILE\.fastpc"
  DeleteRegKey HKCU "Software\FastPC\Pet"
  DeleteRegKey /ifempty HKCU "Software\FastPC"
  keep:
SectionEnd
