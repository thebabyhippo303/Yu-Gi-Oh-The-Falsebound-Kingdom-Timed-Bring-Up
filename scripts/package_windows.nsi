# SPDX-License-Identifier: GPL-3.0-only
# Wrap the existing staged FalseboundKingdom.exe + app/ directory without repacking its DLLs.
# makensis -DPAYLOAD=/absolute/path/to/yfbk-windows-x86_64 -DBUILD_ID=<zip-sha256> \
#          -DOUTPUT=/absolute/path/to/yfbk-windows-x86_64.exe scripts/package_windows.nsi
Target amd64-unicode
RequestExecutionLevel user
ManifestDPIAware true
CRCCheck force
SetCompressor /SOLID /FINAL lzma
Name "Yu-Gi-Oh! The Falsebound Kingdom"
Caption "Yu-Gi-Oh! The Falsebound Kingdom  /  The Nimbus Recompilation Project"
BrandingText "TNRP  /  GameCube"
OutFile "${OUTPUT}"
AutoCloseWindow true
ShowInstDetails hide
Page instfiles
!ifdef ICON_FILE
  Icon "${ICON_FILE}"
!endif
!ifndef BUILD_ID
  !error "Set BUILD_ID to the SHA-256 of the verified portable ZIP"
!endif

Section
    SetShellVarContext current
    StrCpy $INSTDIR "$LOCALAPPDATA\TNRP\YugiohFBK"
    StrCpy $1 "$INSTDIR\${BUILD_ID}"
    CreateDirectory "$INSTDIR\work"
    IfErrors failed
    # Keep disc links, saves, texture packs and settings in one stable work directory across upgrades.
    System::Call 'kernel32::SetEnvironmentVariableW(w "FBK_WORK", w "$INSTDIR\work") i.r0'
    StrCmp $0 0 failed
    IfFileExists "$1\FalseboundKingdom.exe" 0 unpack
    IfFileExists "$1\app\python\pythonw.exe" 0 unpack
    IfFileExists "$1\app\launcher\launcher.py" 0 unpack
    IfFileExists "$1\app\bin\kami-gc.exe" 0 unpack
    IfFileExists "$1\app\cores\GYFEA4\GYFEA4.dll" launch

  unpack:
    DetailPrint "Preparing the local runtime and renderer..."
    SetOutPath "$1\app"
    SetOverwrite on
    File /r "${PAYLOAD}/app/*"
    SetOutPath "$1"
    File "${PAYLOAD}/LICENSE"
    File "${PAYLOAD}/PROVENANCE.md"
    File "${PAYLOAD}/README.md"
    File "${PAYLOAD}/PLAY.cmd"
    # The launcher is the final file so an interrupted first launch retries the extraction.
    File "${PAYLOAD}/FalseboundKingdom.exe"
    IfErrors failed

  launch:
    SetOutPath "$1"
    DetailPrint "Opening Yu-Gi-Oh! The Falsebound Kingdom..."
    Exec '"$1\FalseboundKingdom.exe"'
    IfErrors failed
    Return
  failed:
    MessageBox MB_OK|MB_ICONSTOP "Yu-Gi-Oh! The Falsebound Kingdom could not start. Check the free space and write access to your local application data folder."
    SetErrorLevel 1
SectionEnd
