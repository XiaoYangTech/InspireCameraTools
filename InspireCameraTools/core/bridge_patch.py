"""通用拍照桥：把 CaptureBridge 注入 EasiCamera 的 RemotingNotifyCamera。

补丁内容（IL，非等长）：
    RemotingNotifyCamera.Notify 里原本是
        EC.CameraApi.CurrentCameraController.HidComponent.HandleCameraHidMessage(pid, vid, msg)
    改成
        ldnull; CaptureBridge.Capture(null, pid, vid, msg)

这样 Notify 不再依赖 CurrentCameraController / HidComponent（第三方展台、未识别机型时
二者为 null，原实现会抛异常并返回 false），而是直接调用 CaptureBridge，在 UI 线程执行
ECCommands.CaptureImage，做到“只要能出画面就能拍”。

补丁由随包的 BridgePatcher.exe（.NET Framework 4.x + Mono.Cecil）完成；CaptureBridge.dll
放在 EasiCamera 的 Main 目录，供被修改的 Communication.dll 按程序集名加载。
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

from . import settings

log = logging.getLogger(__name__)

BRIDGE_DLL = "CaptureBridge.dll"
PATCHER_EXE = "BridgePatcher.exe"
CECIL_DLL = "Mono.Cecil.dll"
MARKER = b"CaptureBridge"
BACKUP_NAME = "bridge_pre_EasiCamera.Communication.dll"
SETTING_BACKUP = "remote_key_bridge_backup"

_CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def assets_bin() -> Path:
    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    else:
        base = Path(__file__).resolve().parent.parent
    return base / "assets" / "bin"


def is_patched(comm_path: str) -> bool:
    try:
        with open(comm_path, "rb") as fh:
            return MARKER in fh.read()
    except OSError:
        return False


def _run_patcher(args: list[str], timeout: float = 90.0) -> dict:
    patcher = assets_bin() / PATCHER_EXE
    if not patcher.is_file():
        return {"ok": False, "error": f"缺少 {PATCHER_EXE}"}
    try:
        completed = subprocess.run(
            [str(patcher), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=_CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return {"ok": False, "error": f"补丁器启动失败：{exc}"}
    line = (completed.stdout or "").strip().splitlines()
    if not line:
        err = (completed.stderr or "").strip()
        return {"ok": False, "error": err or f"补丁器无输出（退出码 {completed.returncode}）"}
    try:
        return json.loads(line[-1])
    except json.JSONDecodeError:
        return {"ok": False, "error": f"补丁器输出无法解析：{line[-1][:300]}"}


def apply(main_dir: str, comm_path: str, backup_dir: str) -> dict:
    """给已做字节补丁的 Communication.dll 注入 CaptureBridge。"""
    assets = assets_bin()
    for name in (BRIDGE_DLL, PATCHER_EXE, CECIL_DLL):
        if not (assets / name).is_file():
            return {"ok": False, "message": f"缺少注入资源 {name}"}
    if not os.path.isdir(main_dir):
        return {"ok": False, "message": "EasiCamera 安装目录不存在"}

    try:
        with open(comm_path, "rb") as fh:
            before = fh.read()
        os.makedirs(backup_dir, exist_ok=True)
        pre_path = os.path.join(backup_dir, BACKUP_NAME)
        with open(pre_path, "wb") as fh:
            fh.write(before)
        # 桥 DLL 必须和 EasiCamera.exe 同目录，CLR 才能按程序集名加载
        shutil.copy2(str(assets / BRIDGE_DLL), os.path.join(main_dir, BRIDGE_DLL))

        temp_path = comm_path + ".bridge.tmp"
        result = _run_patcher([comm_path, temp_path])
        if not result.get("ok"):
            _safe_remove(temp_path)
            return {"ok": False, "message": "注入补丁失败：" + str(result.get("error") or result)}
        check = _run_patcher(["--check", temp_path])
        if not check.get("patched"):
            _safe_remove(temp_path)
            return {"ok": False, "message": "注入后校验失败（未找到 CaptureBridge 调用）"}
        os.replace(temp_path, comm_path)
        settings.set(SETTING_BACKUP, backup_dir)
        return {"ok": True, "backup": pre_path}
    except OSError as exc:
        return {"ok": False, "message": f"写入失败：{exc}"}


def restore_pre_bridge(comm_path: str, backup_dir: str | None = None) -> bool:
    """把 Communication.dll 恢复到“只打字节补丁、未注入桥”的版本。"""
    directory = backup_dir or str(settings.get(SETTING_BACKUP) or "")
    if not directory:
        return False
    pre_path = os.path.join(directory, BACKUP_NAME)
    if not os.path.isfile(pre_path):
        return False
    try:
        shutil.copy2(pre_path, comm_path)
        return True
    except OSError:
        log.exception("恢复 bridge 备份失败")
        return False


def clear_backup_setting() -> None:
    settings.set(SETTING_BACKUP, "")


def _safe_remove(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass
