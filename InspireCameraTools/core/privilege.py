"""权限辅助：判断管理员权限、按需以管理员身份重启。

应用默认安装到 ``Program Files\\InspireWorks\\InspireCameraTools``（NSIS per-machine 安装）。
修改 EasiCamera（通常也在 Program Files）需要管理员权限，但一键相机/开机自启等日常功能
不需要常驻管理员，因此采用「需要时再提权重启」而不是给主程序加 requireAdministrator，
避免每次开机自启都弹 UAC。
"""

from __future__ import annotations

import ctypes
import os
import subprocess
import sys


def is_admin() -> bool:
    """当前进程是否已提权（管理员）。"""
    try:
        from . import sysinfo

        return bool(sysinfo.is_admin())
    except Exception:  # noqa: BLE001
        try:
            return bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception:  # noqa: BLE001
            return False


def _build_command(extra_args: list[str] | None) -> list[str]:
    args = list(extra_args or [])
    if getattr(sys, "frozen", False):
        return [sys.executable, *args]
    script = os.path.abspath(sys.argv[0]) if sys.argv and sys.argv[0] else ""
    return [sys.executable, script, *args]


def relaunch_as_admin(extra_args: list[str] | None = None) -> tuple[bool, str]:
    """以管理员身份重新启动本程序（当前实例需由调用方退出）。"""
    if is_admin():
        return True, "已经是管理员权限"
    command = _build_command(extra_args)
    try:
        params = subprocess.list2cmdline(command[1:])
        result = ctypes.windll.shell32.ShellExecuteW(None, "runas", command[0], params, None, 1)
        if result > 32:
            return True, "已请求管理员权限重启"
        return False, f"提权失败（ShellExecuteW={result}）"
    except Exception as exc:  # noqa: BLE001
        return False, f"提权异常：{exc}"
