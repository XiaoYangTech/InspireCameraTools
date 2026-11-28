"""模拟机身拍照键：启发式定位并解除 EasiCamera 的 Remoting 通知门控。

背景
----
``EasiCameraGuardian.exe`` 会把机身的 HID 按键帧转发到 ``EasiCamera.exe`` 进程内的
``.NET Remoting`` 对象 ``e3950283-80cf-4a97-a569-e6110b6e9b82/RemotingNotifyCamera``，
由它调用 ``CommonHidComponent.HandleCameraHidMessage(pid, vid, "Key5")`` 执行拍照。
但 ``RemotingNotifyCamera`` 启动 25 秒后会把 ``_needNotify`` 置为 ``false``，之后通知被静默丢弃。

补丁
----
``RemotingNotifyCamera.TimerOnTick`` 的 IL：``ldarg.0; ldc.i4.0; stfld _needNotify; ...``
把 ``ldc.i4.0`` (0x16) 改为 ``ldc.i4.1`` (0x17)，定时器到点后 ``_needNotify`` 反而保持
``true``，通知门控永久放行。等长 1 字节替换。

启发式定位（不依赖版本号）
--------------------------
1. 解析 PE/.NET 元数据，找到字段 ``_needNotify``（找不到时用包含 ``neednotify`` 的名字）；
2. 在 IL 字节中搜索 ``02 16 7D <field_token> 02 7B ...``（或已补丁的 ``02 17``）；
3. 元数据解析失败时，回退到按 IL 结构（ldarg.0/ldc.i4/ldfld/callvirt/ret 窗口）找唯一候选。

四个已知版本只作为回归样例，不再作为允许列表；任意版本只要结构匹配即可识别。
安全性：物理按键与注入走同一条动作链，动作内部有 ``LastKeyPressed/CanExecute`` 冷去重，不会双拍；
补丁只改一个字节，自动备份、可一键恢复。
"""

from __future__ import annotations

import ctypes
import logging
import os
import re
import time
from ctypes import wintypes
from dataclasses import dataclass

from . import capture_trigger, dotnet_meta, hid, patch_engine, settings, sysinfo

log = logging.getLogger(__name__)

#: 目标文件（Main 目录下）
FILE_NAME = "EasiCamera.Communication.dll"
#: 原版/补丁后 ``ldc.i4.0`` -> ``ldc.i4.1`` 的字节值
EXPECTED_BYTE = 0x16
PATCHED_BYTE = 0x17

#: 生产代码不维护版本白名单/黑名单；版本号仅从目录名启发式读取用于展示，
#: 定位与打补丁完全依赖 dotnet_meta 的 .NET 元数据 + IL 结构匹配。
_VERSION_RE = re.compile(r"EasiCamera[_\- ]?(\d+(?:\.\d+){2,3})", re.IGNORECASE)

DESCRIPTION = "解除 EasiCamera 内部通知门控，让一键相机可以模拟机身拍照键（Key5）"


@dataclass
class RemoteKeyState:
    """机身拍照键补丁状态。"""

    main_dir: str = ""
    file_path: str = ""
    version: str | None = None
    state: str = "missing"  # missing | unsupported | original | patched | unknown
    message: str = ""
    running: bool = False
    process_start: float | None = None
    patch_ts: float = 0.0
    pending_restart: bool = False
    ready: bool = False
    # 启发式定位结果
    offset: int | None = None
    field_token: int | None = None
    mode: str = ""

    @property
    def installed(self) -> bool:
        return self.state == "patched"

    @property
    def trigger_mode_text(self) -> str:
        if self.ready:
            return "模拟机身拍照键（IPC Key5）"
        if self.installed:
            return "已启用（等待重启 EasiCamera）"
        return "UI 自动化（备用）"

    @property
    def offset_text(self) -> str:
        return f"0x{self.offset:X}" if self.offset else "auto"


def _version_from_path(directory: str) -> str | None:
    """从安装路径（如 ..\\EasiCamera_2.0.10.4229\\Main）读取版本号，仅用于界面展示。"""
    match = _VERSION_RE.search(directory or "")
    return match.group(1) if match else None


# ---------------------------------------------------------------------------
# 进程信息（EasiCamera 启动时间：判断补丁是否已随重启生效）
# ---------------------------------------------------------------------------
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_FILETIME_EPOCH_OFFSET = 116444736000000000  # 1601-01-01 -> 1970-01-01（100ns）


def _list_pids(name: str = "EasiCamera.exe") -> list[int]:
    """通过 tasklist 取进程 PID 列表（失败返回空）。"""
    import subprocess

    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        completed = subprocess.run(
            ["tasklist", "/FI", f"IMAGENAME eq {name}", "/FO", "CSV", "/NH"],
            capture_output=True,
            text=True,
            encoding="gbk",
            errors="ignore",
            timeout=8,
            creationflags=flags,
        )
        pids: list[int] = []
        for line in (completed.stdout or "").splitlines():
            parts = [p.strip().strip('"') for p in line.split('","')]
            if len(parts) >= 2 and parts[0].lower() == name.lower():
                try:
                    pids.append(int(parts[1]))
                except ValueError:
                    continue
        return pids
    except Exception:  # noqa: BLE001
        return []


def process_start_times(name: str = "EasiCamera.exe") -> list[float]:
    """返回 EasiCamera 进程启动时间（Unix 秒），用于判断补丁是否已生效。"""
    if os.name != "nt":
        return []
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel32.GetProcessTimes.argtypes = (
        wintypes.HANDLE,
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
        ctypes.POINTER(wintypes.FILETIME),
    )
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    results: list[float] = []
    for pid in _list_pids(name):
        handle = kernel32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            continue
        try:
            creation = wintypes.FILETIME()
            exit_t = wintypes.FILETIME()
            kernel = wintypes.FILETIME()
            user = wintypes.FILETIME()
            if not kernel32.GetProcessTimes(
                handle,
                ctypes.byref(creation),
                ctypes.byref(exit_t),
                ctypes.byref(kernel),
                ctypes.byref(user),
            ):
                continue
            value = (creation.dwHighDateTime << 32) | creation.dwLowDateTime
            results.append((value - _FILETIME_EPOCH_OFFSET) / 1e7)
        finally:
            kernel32.CloseHandle(handle)
    return sorted(results)


# ---------------------------------------------------------------------------
# 状态检测
# ---------------------------------------------------------------------------
def resolve_main_dir(explicit: str | None = None) -> str | None:
    """解析 EasiCamera Main 目录（优先设置里的 install_dir）。"""
    try:
        candidate = str(explicit or settings.get("install_dir") or "").strip() or None
        if candidate:
            absolute = os.path.abspath(os.path.expandvars(candidate))
            if os.path.isfile(os.path.join(absolute, FILE_NAME)):
                return absolute
        return patch_engine.find_main_dir(candidate)
    except Exception:  # noqa: BLE001
        log.debug("解析 EasiCamera 目录失败", exc_info=True)
        return None


def _read_bytes(path: str) -> bytes:
    with open(path, "rb") as fh:
        return fh.read()




def detect(main_dir: str | None = None) -> RemoteKeyState:
    """启发式检测 Communication.dll 是否可修补 / 已修补（只读）。"""
    directory = resolve_main_dir(main_dir)
    if not directory:
        return RemoteKeyState(state="missing", message="未找到 EasiCamera 安装目录")
    path = os.path.join(directory, FILE_NAME)
    if not os.path.isfile(path):
        return RemoteKeyState(main_dir=directory, state="missing", message=f"缺少 {FILE_NAME}")
    try:
        data = _read_bytes(path)
    except OSError as exc:
        return RemoteKeyState(main_dir=directory, file_path=path, state="unknown", message=f"读取失败：{exc}")

    target = dotnet_meta.locate_target(data)
    if target is None:
        return RemoteKeyState(
            main_dir=directory,
            file_path=path,
            state="unsupported",
            message="未在 Communication.dll 中找到可修补的 TimerOnTick 门控（版本差异过大）",
        )

    version = _version_from_path(directory)
    running_names = sysinfo.find_easicamera_processes()
    running = "EasiCamera.exe" in running_names
    starts = process_start_times("EasiCamera.exe") if running else []
    process_start = max(starts) if starts else None
    patch_ts = float(settings.get("remote_key_patch_ts") or 0.0)
    pending = bool(target.patched and running and process_start and patch_ts and process_start < patch_ts - 2)
    if target.patched:
        message = "机身拍照键补丁已启用（自动识别）" + ("（需重启 EasiCamera 生效）" if pending else "")
    else:
        message = f"可自动识别补丁点（偏移 {hex(target.offset)}），未启用；一键相机当前回退 UI 自动化"
    state = RemoteKeyState(
        main_dir=directory,
        file_path=path,
        version=version,
        state="patched" if target.patched else "original",
        message=message,
        running=running,
        process_start=process_start,
        patch_ts=patch_ts,
        pending_restart=pending,
        ready=bool(target.patched and not pending),
        offset=target.offset,
        field_token=target.field_token,
        mode=target.mode,
    )
    return state


# ---------------------------------------------------------------------------
# 应用 / 恢复补丁
# ---------------------------------------------------------------------------
def _running_guard() -> str | None:
    names = sysinfo.find_easicamera_processes()
    if names:
        return "EasiCamera 正在运行（" + "、".join(names) + "），请先完全退出后再操作"
    return None


def apply_patch(main_dir: str | None = None) -> dict:
    """给 Communication.dll 打「解除 Remoting 门控」补丁（自动备份 + 校验）。"""
    state = detect(main_dir)
    if state.state == "missing":
        return {"ok": False, "message": state.message or "未找到 EasiCamera 安装目录"}
    if state.state == "unsupported":
        return {"ok": False, "message": state.message}
    if state.state == "patched":
        return {"ok": True, "already": True, "message": "补丁已经启用", "state": state}
    if state.state != "original" or state.offset is None:
        return {"ok": False, "message": state.message or "无法识别补丁点"}
    guard = _running_guard()
    if guard:
        return {"ok": False, "message": guard, "state": state}
    try:
        original = _read_bytes(state.file_path)
    except OSError as exc:
        return {"ok": False, "message": f"读取失败：{exc}"}
    data = bytearray(original)
    offset = state.offset
    if offset >= len(data) or data[offset] != EXPECTED_BYTE:
        return {"ok": False, "message": f"偏移 0x{offset:X} 校验失败（期望 {EXPECTED_BYTE:02X}）"}
    data[offset] = PATCHED_BYTE
    # 补丁后重新做启发式定位，确认仍是同一个门控点且变为已补丁状态
    check = dotnet_meta.locate_target(bytes(data))
    if check is None or not check.patched or check.offset != offset:
        return {"ok": False, "message": "补丁后校验失败（启发式重新定位不一致）"}
    try:
        backup_dir = patch_engine._make_backup_dir(
            state.main_dir, str(settings.get("patch_backup_root") or "") or None
        )
        patch_engine._backup_files(state.main_dir, backup_dir, {FILE_NAME: original})
        patch_engine._write_atomic(state.file_path, bytes(data))
        if dotnet_meta.locate_target(_read_bytes(state.file_path)) is None:
            return {"ok": False, "message": "写入后校验失败"}
        settings.set("remote_key_patch_ts", time.time())
        settings.set("remote_key_patch_version", state.version or "auto")
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"写入失败：{exc}"}
    return {
        "ok": True,
        "version": state.version,
        "offset": offset,
        "mode": state.mode,
        "backup_dir": backup_dir,
        "message": f"机身拍照键补丁已启用（自动识别偏移 0x{offset:X}），请重启 EasiCamera 使其生效",
    }


def restore_patch(main_dir: str | None = None) -> dict:
    """恢复 Communication.dll 为原版（用于出问题/卸载时回滚）。"""
    state = detect(main_dir)
    if state.state != "patched" or state.offset is None:
        return {"ok": True, "nothing": True, "message": "当前不是补丁状态，无需恢复", "state": state}
    guard = _running_guard()
    if guard:
        return {"ok": False, "message": guard}
    try:
        original = _read_bytes(state.file_path)
    except OSError as exc:
        return {"ok": False, "message": f"读取失败：{exc}"}
    data = bytearray(original)
    offset = state.offset
    if offset >= len(data) or data[offset] != PATCHED_BYTE:
        return {"ok": False, "message": f"偏移 0x{offset:X} 校验失败（期望 {PATCHED_BYTE:02X}）"}
    data[offset] = EXPECTED_BYTE
    check = dotnet_meta.locate_target(bytes(data))
    if check is None or check.patched or check.offset != offset:
        return {"ok": False, "message": "恢复后校验失败（启发式重新定位不一致）"}
    try:
        backup_dir = patch_engine._make_backup_dir(
            state.main_dir, str(settings.get("patch_backup_root") or "") or None
        )
        patch_engine._backup_files(state.main_dir, backup_dir, {FILE_NAME: original})
        patch_engine._write_atomic(state.file_path, bytes(data))
        settings.set("remote_key_patch_ts", 0.0)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"写入失败：{exc}"}
    return {
        "ok": True,
        "backup_dir": backup_dir,
        "message": "已恢复原版 Communication.dll，请重启 EasiCamera",
    }


# ---------------------------------------------------------------------------
# 触发拍照（模拟机身 Key5）
# ---------------------------------------------------------------------------
def _camera_devices() -> list[hid.HidDeviceInfo]:
    try:
        devices = hid.find_seewo_devices()
    except Exception:  # noqa: BLE001
        return []
    seen: set[tuple[int, int]] = set()
    unique: list[hid.HidDeviceInfo] = []
    for dev in devices:
        key = (int(dev.vid), int(dev.pid))
        if key in seen:
            continue
        seen.add(key)
        unique.append(dev)
    return unique


def trigger_capture(timeout: float | None = None) -> capture_trigger.TriggerResult:
    """通过 EasiCamera 内部通道模拟机身拍照键（Key5）。"""
    state = detect()
    if state.state == "missing":
        return capture_trigger.TriggerResult(ok=False, method="remote-key", message=state.message)
    if state.state != "patched":
        return capture_trigger.TriggerResult(
            ok=False,
            method="remote-key",
            message="机身拍照键补丁未启用（可在本页启用，或继续用 UI 自动化）",
        )
    if state.pending_restart:
        return capture_trigger.TriggerResult(
            ok=False,
            method="remote-key",
            message="补丁已写入，但 EasiCamera 还没重启，请重启 EasiCamera 后再试",
        )
    if not state.running:
        return capture_trigger.TriggerResult(
            ok=False, method="remote-key", message="EasiCamera 未运行，请先打开希沃视频展台"
        )
    devices = _camera_devices()
    if not devices:
        return capture_trigger.TriggerResult(
            ok=False,
            method="remote-key",
            message="未检测到展台 HID 设备（请确认展台已连接、EasiCamera 已识别到设备）",
        )
    last_error = ""
    for dev in devices:
        data = capture_trigger.remoting_notify(
            dev.pid, dev.vid, "Key5", timeout=timeout or capture_trigger.DEFAULT_TIMEOUT
        )
        if data.get("ok"):
            return capture_trigger.TriggerResult(
                ok=True,
                method="remote-key",
                message=f"已通过 EasiCamera 内部通道模拟机身拍照键（Key5，{dev.model}）",
                element={"pid": int(dev.pid), "vid": int(dev.vid), "model": dev.model},
                raw=data,
            )
        last_error = str(data.get("error") or data.get("message") or "")
    return capture_trigger.TriggerResult(
        ok=False, method="remote-key", message=f"模拟机身拍照键失败：{last_error or 'Remoting 通道不可用'}"
    )


# ---------------------------------------------------------------------------
# 诊断 / 自检
# ---------------------------------------------------------------------------
def validate() -> dict:
    """离线校验启发式定位/补丁字节约定（不触碰真实安装目录，不维护版本白名单）。"""
    errors: list[str] = []
    if EXPECTED_BYTE != 0x16 or PATCHED_BYTE != 0x17:
        errors.append("ldc.i4.0/1 字节约定异常")
    if not callable(getattr(dotnet_meta, "locate_target", None)):
        errors.append("启发式定位器缺失")
    return {"ok": not errors, "errors": errors, "mode": "heuristic"}


def helper_info() -> dict:
    return {
        "file": FILE_NAME,
        "offset_bytes": {"expected": EXPECTED_BYTE, "patched": PATCHED_BYTE},
        "detection": "启发式：.NET 元数据字段 + IL 字节结构（不依赖版本号/哈希白名单）",
        "remoting_object": capture_trigger.REMOTING_OBJECT,
        "remoting_port": capture_trigger.REMOTING_PORT,
    }
