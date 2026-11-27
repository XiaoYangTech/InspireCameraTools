"""模拟机身拍照键：解除 EasiCamera.Communication.dll 的 Remoting 通知门控。

背景
----
`EasiCameraGuardian.exe` 会把机身的 HID 按键帧转发到 `EasiCamera.exe` 进程内的
``.NET Remoting`` 对象 ``e3950283-80cf-4a97-a569-e6110b6e9b82/RemotingNotifyCamera``，
由它调用 ``CommonHidComponent.HandleCameraHidMessage(pid, vid, "Key5")`` 执行拍照。
但 ``RemotingNotifyCamera`` 构造函数启动一个 25 秒定时器，到点把 ``_needNotify``
设为 ``false``，之后 ``Notify`` 变成静默空操作 —— 这就是「运行期无法模拟机身按键」的根因。

补丁
----
``RemotingNotifyCamera.TimerOnTick`` 的 IL 是::

    ldarg.0; ldc.i4.0; stfld _needNotify; ldarg.0; ldfld _timer; callvirt Timer.Stop()

把 ``ldc.i4.0`` (0x16) 改为 ``ldc.i4.1`` (0x17)，定时器到点后 ``_needNotify`` 反而变为
``true`` 并停止定时器，通知门控**永久放行**。等长 1 字节替换，四个版本偏移不同（见 ``PATCHES``）。

安全性（静态分析结论）
----------------------
- 物理按键走同一条 ``HandleCameraHidMessage`` 动作链，每个动作内部还有 ``LastKeyPressed/CanExecute``
  冷却（如拍照：``\\u0001(1)``），因此 Guardian 转发与主程序直读同一次按键时第二次会被冷却丢弃，
  不会双拍；
- 补丁只影响 Remoting 通知门控，不改变 HID 协议、不写设备、不改变其它业务逻辑。

注意
----
补丁修改的是磁盘上的 DLL，EasiCamera 正在运行时 DLL 已加载，必须**重启 EasiCamera** 才生效；
本模块用 ``remote_key_patch_ts`` 记录打补丁时间，并检查 EasiCamera 进程启动时间来判断是否已生效。
"""

from __future__ import annotations

import ctypes
import logging
import os
import time
from ctypes import wintypes
from dataclasses import dataclass, field

from . import capture_trigger, hid, patch_engine, settings, sysinfo

log = logging.getLogger(__name__)

#: 目标文件（Main 目录下）
FILE_NAME = "EasiCamera.Communication.dll"
#: 原版/补丁后 ``ldc.i4.0`` -> ``ldc.i4.1`` 的字节值
EXPECTED_BYTE = 0x16
PATCHED_BYTE = 0x17

#: 各版本补丁点（文件偏移 = TimerOnTick 内 ``ldc.i4.0`` 操作数在文件中的偏移）
PATCHES: dict[str, dict] = {
    "2.0.10.3816": {
        "offset": 0x28DE,
        "original_sha256": "a6ae0ee03ba60eb2eba1c4a9e5358266c1039f29a06cf5ba2045312eb2520a63",
        "patched_sha256": "d049b2f62b404e1bdb70903b7c1b97f394d5cdd7202d2848cf850f1cee7a08b4",
    },
    "2.0.10.4087": {
        "offset": 0x2946,
        "original_sha256": "53fc95db0c2d6048b0d21aaad9719f50bc5123869389311f61e22af6c6a8d350",
        "patched_sha256": "6be0c576d6a8654c88b92650f4ce423bf0e98f0f273dc1d4b00f93fd05cd5a0a",
    },
    "2.0.10.4229": {
        "offset": 0x29BA,
        "original_sha256": "c353386d6cfa8166644a85f20757277f8959a94e72ce843e6437a59d6642f4d7",
        "patched_sha256": "ff68529231e5eed28f4342df8364fc7e684a1229e2073bea3984c5b229bb2514",
    },
    "2.1.0.4419": {
        "offset": 0x29BA,
        "original_sha256": "8f8adc68eb0a26df895696c348670d54a85704a27586227785876a2242105aa9",
        "patched_sha256": "bc1a1a98fff0f14baeed3b9f54f73b25cf65e5ad34028869191519c44841ffe5",
    },
}

#: 供 UI 展示的补丁说明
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


def supported_versions() -> tuple[str, ...]:
    return tuple(PATCHES.keys())


def rule_for_version(version: str | None) -> dict | None:
    return PATCHES.get(str(version or "")) if version else None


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
    """解析 EasiCamera Main 目录（优先设置里的 install_dir）。

    如果显式传入的目录里已经有 ``EasiCamera.Communication.dll``，直接采用（便于测试/便携版）。
    """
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
    """检测目标版本与补丁状态（只读，不做任何写操作）。"""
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
    sha = patch_engine.sha256_bytes(data)
    version = None
    changed = False
    for ver, rule in PATCHES.items():
        if sha == rule["patched_sha256"]:
            version, changed = ver, True
            break
        if sha == rule["original_sha256"]:
            version = ver
            break
    running_names = sysinfo.find_easicamera_processes()
    running = "EasiCamera.exe" in running_names
    starts = process_start_times("EasiCamera.exe") if running else []
    process_start = max(starts) if starts else None
    patch_ts = float(settings.get("remote_key_patch_ts") or 0.0)
    pending = bool(changed and running and process_start and patch_ts and process_start < patch_ts - 2)
    state = RemoteKeyState(
        main_dir=directory,
        file_path=path,
        version=version,
        state="patched" if changed else ("original" if version else "unknown"),
        message="",
        running=running,
        process_start=process_start,
        patch_ts=patch_ts,
        pending_restart=pending,
        ready=bool(changed and version and not pending),
    )
    if not version:
        state.message = "当前 Communication.dll 版本不在支持列表中"
    elif changed:
        state.message = "机身拍照键补丁已启用" + ("（需重启 EasiCamera 生效）" if pending else "")
    else:
        state.message = "未启用（一键相机将回退 UI 自动化）"
    return state


# ---------------------------------------------------------------------------
# 应用 / 恢复补丁
# ---------------------------------------------------------------------------
def apply_patch(main_dir: str | None = None) -> dict:
    """给 Communication.dll 打「解除 Remoting 门控」补丁（自动备份 + 校验）。"""
    state = detect(main_dir)
    if state.state == "missing":
        return {"ok": False, "message": state.message or "未找到 EasiCamera 安装目录"}
    if state.state == "unsupported":
        return {"ok": False, "message": state.message}
    if state.state == "patched":
        return {"ok": True, "already": True, "message": "补丁已经启用", "state": state}
    if state.state != "original" or not state.version:
        return {"ok": False, "message": state.message or "无法识别 Communication.dll 版本"}
    rule = PATCHES[state.version]
    running_names = sysinfo.find_easicamera_processes()
    if running_names:
        return {
            "ok": False,
            "message": "EasiCamera 正在运行（" + "、".join(running_names) + "），请先完全退出后再应用补丁",
            "state": state,
        }
    try:
        data = bytearray(_read_bytes(state.file_path))
    except OSError as exc:
        return {"ok": False, "message": f"读取失败：{exc}"}
    if patch_engine.sha256_bytes(data) != rule["original_sha256"]:
        return {"ok": False, "message": "文件已变化，请刷新后重试"}
    offset = int(rule["offset"])
    if offset >= len(data) or data[offset] != EXPECTED_BYTE:
        return {"ok": False, "message": f"偏移 0x{offset:X} 校验失败（期望 {EXPECTED_BYTE:02X}）"}
    data[offset] = PATCHED_BYTE
    if patch_engine.sha256_bytes(data) != rule["patched_sha256"]:
        return {"ok": False, "message": "补丁后校验失败（哈希不匹配）"}
    try:
        backup_dir = patch_engine._make_backup_dir(state.main_dir, str(settings.get("patch_backup_root") or "") or None)
        patch_engine._backup_files(state.main_dir, backup_dir, {FILE_NAME: bytes(_read_bytes(state.file_path))})
        patch_engine._write_atomic(state.file_path, bytes(data))
        if patch_engine.sha256_bytes(_read_bytes(state.file_path)) != rule["patched_sha256"]:
            return {"ok": False, "message": "写入后校验失败"}
        settings.set("remote_key_patch_ts", time.time())
        settings.set("remote_key_patch_version", state.version)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"写入失败：{exc}"}
    return {
        "ok": True,
        "version": state.version,
        "backup_dir": backup_dir,
        "message": "机身拍照键补丁已启用，请重启 EasiCamera 使其生效",
    }


def restore_patch(main_dir: str | None = None) -> dict:
    """恢复 Communication.dll 为原版（用于出问题/卸载时回滚）。"""
    state = detect(main_dir)
    if state.state != "patched" or not state.version:
        return {"ok": True, "nothing": True, "message": "当前不是补丁状态，无需恢复", "state": state}
    running_names = sysinfo.find_easicamera_processes()
    if running_names:
        return {"ok": False, "message": "EasiCamera 正在运行（" + "、".join(running_names) + "），请先完全退出后再恢复"}
    rule = PATCHES[state.version]
    try:
        data = bytearray(_read_bytes(state.file_path))
    except OSError as exc:
        return {"ok": False, "message": f"读取失败：{exc}"}
    if patch_engine.sha256_bytes(data) != rule["patched_sha256"]:
        return {"ok": False, "message": "文件已变化，请刷新后重试"}
    offset = int(rule["offset"])
    if offset >= len(data) or data[offset] != PATCHED_BYTE:
        return {"ok": False, "message": f"偏移 0x{offset:X} 校验失败（期望 {PATCHED_BYTE:02X}）"}
    data[offset] = EXPECTED_BYTE
    if patch_engine.sha256_bytes(data) != rule["original_sha256"]:
        return {"ok": False, "message": "恢复后校验失败（哈希不匹配）"}
    try:
        backup_dir = patch_engine._make_backup_dir(state.main_dir, str(settings.get("patch_backup_root") or "") or None)
        patch_engine._backup_files(state.main_dir, backup_dir, {FILE_NAME: bytes(_read_bytes(state.file_path))})
        patch_engine._write_atomic(state.file_path, bytes(data))
        settings.set("remote_key_patch_ts", 0.0)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"写入失败：{exc}"}
    return {"ok": True, "backup_dir": backup_dir, "message": "已恢复原版 Communication.dll，请重启 EasiCamera"}


# ---------------------------------------------------------------------------
# 触发拍照（模拟机身 Key5）
# ---------------------------------------------------------------------------
def _camera_devices() -> list[hid.HidDeviceInfo]:
    try:
        devices = hid.find_seewo_devices()
    except Exception:  # noqa: BLE001
        return []
    # 去重（同一展台可能有多个 HID 接口）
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
        return capture_trigger.TriggerResult(ok=False, method="remote-key", message="EasiCamera 未运行，请先打开希沃视频展台")
    devices = _camera_devices()
    if not devices:
        return capture_trigger.TriggerResult(
            ok=False, method="remote-key", message="未检测到展台 HID 设备（请确认展台已连接、EasiCamera 已识别到设备）"
        )
    last_error = ""
    for dev in devices:
        data = capture_trigger.remoting_notify(dev.pid, dev.vid, "Key5", timeout=timeout or capture_trigger.DEFAULT_TIMEOUT)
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
    """离线校验补丁元数据（自检/测试用，不触碰真实文件）。"""
    errors: list[str] = []
    for version, rule in PATCHES.items():
        offset = int(rule.get("offset", -1))
        orig = str(rule.get("original_sha256") or "")
        patched = str(rule.get("patched_sha256") or "")
        if offset <= 0:
            errors.append(f"{version}: 偏移非法")
        if len(orig) != 64 or len(patched) != 64:
            errors.append(f"{version}: 哈希长度非法")
        if orig == patched:
            errors.append(f"{version}: 原版/补丁哈希相同")
    return {"ok": not errors, "errors": errors, "versions": list(PATCHES)}


def helper_info() -> dict:
    return {
        "file": FILE_NAME,
        "offset_bytes": {"expected": EXPECTED_BYTE, "patched": PATCHED_BYTE},
        "supported_versions": list(PATCHES),
        "remoting_object": capture_trigger.REMOTING_OBJECT,
        "remoting_port": capture_trigger.REMOTING_PORT,
    }
