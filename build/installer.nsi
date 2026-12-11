; 亿方展台管家 / InspireCameraTools NSIS 安装脚本
; 参考 InspireWorks/ListextEditor 的打包方式：
;   - 默认安装到英文目录：Program Files\InspireWorks\InspireCameraTools
;   - per-machine 安装（UAC 管理员权限），允许用户更改安装目录
;   - 桌面 + 开始菜单快捷方式、标准卸载信息
; 注意：安装程序必须由管理员运行（RequestExecutionLevel admin）。

Unicode true
!include "MUI2.nsh"
!include "FileFunc.nsh"
!include "LogicLib.nsh"

!ifndef APP_VERSION
  !define APP_VERSION "1.0.4"
!endif
!ifndef SOURCE_DIR
  !define SOURCE_DIR "..\InspireCameraTools\dist\InspireCameraTools"
!endif

!define APP_NAME      "亿方展台管家"
!define APP_NAME_EN   "InspireCameraTools"
!define APP_PUBLISHER "InspireWorks"
!define APP_EXE       "InspireCameraTools.exe"
!define UNINST_EXE    "Uninstall.exe"
!define INSTALL_DIR   "$PROGRAMFILES64\InspireWorks\InspireCameraTools"
!define UNINST_KEY    "Software\Microsoft\Windows\CurrentVersion\Uninstall\InspireCameraTools"

Var AutoStartWasOn

; 产物文件名可由调用方覆盖（build_installer.py --out-name），默认保持原名不变
!ifndef OUT_FILE
  !define OUT_FILE "..\release\InspireCameraTools-${APP_VERSION}-Setup.exe"
!endif

Name "${APP_NAME}"
OutFile "${OUT_FILE}"
InstallDir "${INSTALL_DIR}"
InstallDirRegKey HKLM "${UNINST_KEY}" "InstallLocation"
RequestExecutionLevel admin
SetCompressor /SOLID lzma
ShowInstDetails show
ShowUninstDetails show

VIProductVersion "${APP_VERSION}.0"
VIAddVersionKey /LANG=2052 "ProductName"     "${APP_NAME}"
VIAddVersionKey /LANG=2052 "ProductVersion"  "${APP_VERSION}"
VIAddVersionKey /LANG=2052 "CompanyName"     "${APP_PUBLISHER}"
VIAddVersionKey /LANG=2052 "FileDescription" "${APP_NAME} 安装程序"
VIAddVersionKey /LANG=2052 "FileVersion"     "${APP_VERSION}.0"
VIAddVersionKey /LANG=2052 "LegalCopyright"  "GPL-3.0"

!define MUI_ICON "..\InspireCameraTools\assets\app.ico"
!define MUI_UNICON "..\InspireCameraTools\assets\app.ico"
!define MUI_ABORTWARNING

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"
!insertmacro MUI_LANGUAGE "English"

Function .onInit
  SetRegView 64
FunctionEnd

Section "Install"
  SetShellVarContext all
  SetRegView 64
  ; 若程序正在运行，先结束进程，避免文件占用
  nsExec::Exec 'taskkill /IM "${APP_EXE}" /F'
  Pop $0
  ; 判断升级前是否开着开机自启，安装完按原样恢复（升级不再把自启关掉）
  StrCpy $AutoStartWasOn "0"
  nsExec::ExecToStack 'schtasks /Query /TN "InspireCameraTools_AutoStart"'
  Pop $0
  Pop $1
  ${If} $0 == 0
    StrCpy $AutoStartWasOn "1"
  ${Else}
    ReadRegStr $2 HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "InspireCameraTools"
    ${If} $2 != ""
      StrCpy $AutoStartWasOn "1"
    ${EndIf}
  ${EndIf}
  nsExec::Exec 'schtasks /Delete /TN "InspireCameraTools_AutoStart" /F'
  Pop $0

  SetOutPath "$INSTDIR"
  File /r "${SOURCE_DIR}\*.*"
  WriteUninstaller "$INSTDIR\${UNINST_EXE}"

  ; 卸载信息（Add/Remove Programs）
  WriteRegStr HKLM "${UNINST_KEY}" "DisplayName"        "${APP_NAME}"
  WriteRegStr HKLM "${UNINST_KEY}" "DisplayVersion"     "${APP_VERSION}"
  WriteRegStr HKLM "${UNINST_KEY}" "Publisher"          "${APP_PUBLISHER}"
  WriteRegStr HKLM "${UNINST_KEY}" "DisplayIcon"        "$INSTDIR\${APP_EXE}"
  WriteRegStr HKLM "${UNINST_KEY}" "InstallLocation"    "$INSTDIR"
  WriteRegStr HKLM "${UNINST_KEY}" "UninstallString"    '"$INSTDIR\${UNINST_EXE}"'
  WriteRegStr HKLM "${UNINST_KEY}" "QuietUninstallString" '"$INSTDIR\${UNINST_EXE}" /S'
  WriteRegDWORD HKLM "${UNINST_KEY}" "NoModify" 1
  WriteRegDWORD HKLM "${UNINST_KEY}" "NoRepair" 1

  ; 快捷方式（静默安装不创建，便于自动化测试）
  ${IfNot} ${Silent}
    CreateDirectory "$SMPROGRAMS\${APP_NAME}"
    CreateShortCut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
    CreateShortCut "$SMPROGRAMS\${APP_NAME}\卸载 ${APP_NAME}.lnk" "$INSTDIR\${UNINST_EXE}"
    CreateShortCut "$DESKTOP\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
  ${EndIf}

  ; 恢复升级前的开机自启：交给程序自己的 startup 逻辑，避免 NSIS 里嵌套引号
  ${If} $AutoStartWasOn == "1"
    nsExec::ExecToLog '"$INSTDIR\${APP_EXE}" --repair-autostart'
    Pop $0
  ${EndIf}
SectionEnd

Section "Uninstall"
  SetShellVarContext all
  SetRegView 64
  nsExec::Exec 'taskkill /IM "${APP_EXE}" /F'
  Pop $0
  nsExec::Exec 'schtasks /Delete /TN "InspireCameraTools_AutoStart" /F'
  Pop $0

  Delete "$SMPROGRAMS\${APP_NAME}\*.lnk"
  RMDir "$SMPROGRAMS\${APP_NAME}"
  Delete "$DESKTOP\${APP_NAME}.lnk"

  RMDir /r "$INSTDIR"
  DeleteRegKey HKLM "${UNINST_KEY}"
  DeleteRegKey HKCU "${UNINST_KEY}"
SectionEnd
