import io

BASE = r'D:\开发\SeewoCamera'

# ============ 1) startup.py：管理员模式用「登录计划任务」自启（无 UAC 提示） ============
p = BASE + r'\InspireCameraTools\core\startup.py'
s = io.open(p, encoding='utf-8').read()
s = s.replace('''"""开机自启与后台模式支持。

自启实现：写入 HKCU\\\\Software\\\\Microsoft\\\\Windows\\\\CurrentVersion\\\\Run，
值为「可执行文件路径 + --background 参数」。HKCU 写入无需管理员权限。
仅在用户主动打开「一键相机 → 开机自启」时才写注册表；读取接口只读。
"""''','''"""开机自启与后台模式支持。

主程序默认请求管理员权限（UAC）。如果仍用 HKCU\\\\...\\\\Run 自启，登录时 Windows 无法
自动提权，会弹 UAC 或直接不启动，因此管理员模式下改用「登录时运行、最高权限」的计划任务
（schtasks /SC ONLOGON /RL HIGHEST），实现无 UAC 提示的后台自启；
非管理员模式（源码运行等）才回退到 HKCU Run。

仅在用户主动打开「一键相机 → 开机自启」时才写计划任务/注册表；读取接口只读。
"""''')

s = s.replace('''import os
import sys
from pathlib import Path

try:  # Windows 专有模块，非 Windows 下导入失败也不影响其它模块
    import winreg
except ImportError:  # pragma: no cover - 仅非 Windows
    winreg = None  # type: ignore[assignment]

RUN_KEY = r"Software\\\\Microsoft\\\\Windows\\\\CurrentVersion\\\\Run"
VALUE_NAME = "InspireCameraTools"
BACKGROUND_FLAG = "--background"''','''import os
import subprocess
import sys
from pathlib import Path

try:  # Windows 专有模块，非 Windows 下导入失败也不影响其它模块
    import winreg
except ImportError:  # pragma: no cover - 仅非 Windows
    winreg = None  # type: ignore[assignment]

RUN_KEY = r"Software\\\\Microsoft\\\\Windows\\\\CurrentVersion\\\\Run"
VALUE_NAME = "InspireCameraTools"
TASK_NAME = "InspireCameraTools_AutoStart"
BACKGROUND_FLAG = "--background"''')

# 在 get_autostart_command 后插入计划任务辅助函数
anchor = '''def is_autostart_enabled() -> bool:'''
helpers = '''def _no_window() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _schtasks(args: list[str], timeout: float = 20.0) -> tuple[int, str]:
    """调用 schtasks，返回 (退出码, 输出)；失败不抛异常。"""
    try:
        completed = subprocess.run(
            ["schtasks", *args],
            capture_output=True,
            text=True,
            encoding="gbk",
            errors="ignore",
            timeout=timeout,
            creationflags=_no_window(),
        )
        output = ((completed.stdout or "") + (completed.stderr or "")).strip()
        return int(completed.returncode), output
    except Exception as exc:  # noqa: BLE001
        return 1, str(exc)


def _is_admin() -> bool:
    try:
        from . import privilege

        return bool(privilege.is_admin())
    except Exception:  # noqa: BLE001
        return False


def _task_exists() -> bool:
    if not is_supported():
        return False
    code, _ = _schtasks(["/Query", "/TN", TASK_NAME])
    return code == 0


def _run_value_exists() -> bool:
    if not is_supported():
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as key:  # type: ignore[union-attr]
            try:
                value, _ = winreg.QueryValueEx(key, VALUE_NAME)  # type: ignore[union-attr]
            except FileNotFoundError:
                return False
            return bool(str(value or "").strip())
    except OSError:
        return False


def _delete_run_value() -> None:
    if not is_supported():
        return
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:  # type: ignore[union-attr]
            try:
                winreg.DeleteValue(key, VALUE_NAME)  # type: ignore[union-attr]
            except FileNotFoundError:
                pass
    except OSError:
        pass


def _write_run_value(command: str) -> bool:
    if not is_supported():
        return False
    try:
        with winreg.CreateKeyEx(  # type: ignore[union-attr]
            winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, command)  # type: ignore[union-attr]
        return True
    except OSError:
        return False


def is_autostart_enabled() -> bool:'''
assert anchor in s
s = s.replace(anchor, helpers, 1)

# 替换旧的 is_autostart_enabled / set_autostart / get_registered_command 实现
start = s.index('def is_autostart_enabled() -> bool:')
end = s.index('def ensure_background_args(')
new_block = '''def is_autostart_enabled() -> bool:
    """已设置开机自启（计划任务或旧版 HKCU Run）时返回 True。"""
    if not is_supported():
        return False
    return _task_exists() or _run_value_exists()


def set_autostart(enabled: bool) -> tuple[bool, str]:
    """开启/关闭开机自启，返回 (是否成功, 提示信息)。

    管理员模式优先使用「登录计划任务 + 最高权限」，避免登录时 UAC；
    非管理员模式回退 HKCU Run（登录时可能弹 UAC）。
    """
    global _last_command
    if not is_supported():
        return False, "当前系统不支持开机自启（仅限 Windows）"
    command = get_autostart_command()
    admin = _is_admin()
    if enabled:
        if admin:
            code, output = _schtasks(
                [
                    "/Create",
                    "/TN", TASK_NAME,
                    "/SC", "ONLOGON",
                    "/RL", "HIGHEST",
                    "/TR", command,
                    "/DELAY", "0000:10",
                    "/F",
                ]
            )
            if code != 0:
                return False, f"创建开机自启计划任务失败：{output or code}"
            _delete_run_value()
            _last_command = f"schtasks:{TASK_NAME}"
            return True, "已开启开机自启（计划任务，最高权限，登录时不弹 UAC）"
        if _write_run_value(command):
            _last_command = command
            return True, "已开启开机自启（注册表；当前非管理员，登录时可能弹 UAC）"
        return False, "写入开机自启失败：无法写入 HKCU Run"
    # 关闭：计划任务与旧注册表值都清理
    if _task_exists():
        code, output = _schtasks(["/Delete", "/TN", TASK_NAME, "/F"])
        if code != 0:
            return False, f"删除开机自启计划任务失败：{output or code}"
    _delete_run_value()
    _last_command = ""
    return True, "已关闭开机自启"


def get_registered_command() -> str:
    """已登记的自启命令（只读，供设置页展示）。"""
    if not is_supported():
        return ""
    if _task_exists():
        return f"计划任务：{TASK_NAME}（登录时以最高权限运行）"
    if _run_value_exists():
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as key:  # type: ignore[union-attr]
                value, _ = winreg.QueryValueEx(key, VALUE_NAME)  # type: ignore[union-attr]
                return str(value or "")
        except OSError:
            return ""
    return ""


'''
s = s[:start] + new_block + s[end:]
io.open(p, 'w', encoding='utf-8').write(s)
print('startup.py scheduled-task autostart')

# ============ 2) 构建脚本：请求管理员权限 ============
p = BASE + r'\InspireCameraTools\build\build.py'
s = io.open(p, encoding='utf-8').read()
s = s.replace('''    args.append("--console" if console else "--windowed")''','''    args.append("--console" if console else "--windowed")
    args.append("--uac-admin")  # 整个程序请求管理员权限（写 Program Files/EasiCamera 需要）''')
io.open(p, 'w', encoding='utf-8').write(s)
print('PyInstaller --uac-admin')

p = BASE + r'\InspireCameraTools\build\build_nuitka.py'
s = io.open(p, encoding='utf-8').read()
s = s.replace('''        "--windows-console-mode=disable",''','''        "--windows-console-mode=disable",
        "--windows-uac-admin",  # 整个程序请求管理员权限''')
io.open(p, 'w', encoding='utf-8').write(s)
print('Nuitka --windows-uac-admin')

# ============ 3) NSIS：安装/卸载时清理旧计划任务 ============
p = BASE + r'\build\installer.nsi'
s = io.open(p, encoding='utf-8-sig').read()
s = s.replace('''  nsExec::Exec 'taskkill /IM "${APP_EXE}" /F'
  Pop $0

  SetOutPath "$INSTDIR"''','''  nsExec::Exec 'taskkill /IM "${APP_EXE}" /F'
  Pop $0
  ; 清理旧版开机自启计划任务（程序会按需重建）
  nsExec::Exec 'schtasks /Delete /TN "InspireCameraTools_AutoStart" /F'
  Pop $0

  SetOutPath "$INSTDIR"''')
s = s.replace('''  nsExec::Exec 'taskkill /IM "${APP_EXE}" /F'
  Pop $0

  Delete "$SMPROGRAMS''','''  nsExec::Exec 'taskkill /IM "${APP_EXE}" /F'
  Pop $0
  nsExec::Exec 'schtasks /Delete /TN "InspireCameraTools_AutoStart" /F'
  Pop $0

  Delete "$SMPROGRAMS''')
io.open(p, 'w', encoding='utf-8-sig').write(s)
print('NSIS task cleanup added')
