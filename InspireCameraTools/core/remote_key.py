"""模拟机身拍照键：两处等长 IL 补丁 + 真实拍照确认。

背景
----
``EasiCameraGuardian.exe`` 会把机身的 HID 按键帧转发到 ``EasiCamera.exe`` 进程内的
``.NET Remoting`` 对象 ``e3950283-80cf-4a97-a569-e6110b6e9b82/RemotingNotifyCamera``，
由它调用 ``CommonHidComponent.HandleCameraHidMessage(pid, vid, "Key5")`` 执行拍照。

这条通道有两道门，必须都解除才可用（两处都是等长 1 字节 IL 替换）：

1. **25 秒通知门控**（``EasiCamera.Communication.dll``）
   ``RemotingNotifyCamera.TimerOnTick`` 的 IL：``ldarg.0; ldc.i4.0; stfld _needNotify; ...``
   把 ``ldc.i4.0`` (0x16) 改为 ``ldc.i4.1`` (0x17)，定时器到点后 ``_needNotify`` 反而保持
   ``true``，通知门控永久放行。

2. **HID 已注册门控**（``EasiCamera.Business.dll``）
   ``CommonHidComponent.HandleCameraHidMessage`` 开头：

   ```
   02 7B <bool 字段> 2C 01 2A 03 02 7B <pid 字段> 33
   ldarg.0; ldfld <已注册>; brfalse.s +1; ret; ldarg.1; ldarg.0; ldfld <pid>; bne.un.s
   ```

   ``\u0010`` 记录 ``HidDeviceCommunication.RegisterHidDevice`` 是否成功。Windows 允许多进程
   同时读 HID，EasiCamera 自己通常能注册成功（``\u0010 = true``），此时方法**直接 return**，
   Remoting 通知被静默丢弃——这正是"能识别灯键、但打了 25 秒补丁仍不拍照"的根因。
   把 ``brfalse.s`` (0x2C，条件成立才跳过 ret) 改为 ``br.s`` (0x2B，无条件跳过 ret)，
   让通知在 HID 已注册的正常场景下也能进入拍照分发；重复通知由方法内部的
   ``LastKeyPressed/CanExecute`` 800ms 冷却去重，不会双拍。

启发式定位（不依赖版本号/哈希）
------------------------------
- 补丁 1：解析 .NET 元数据找 ``_needNotify`` 字段 token，再匹配
  ``02 16 7D <token> 02 7B`` 的 ``TimerOnTick`` 结构；
- 补丁 2：匹配 ``02 7B <bool> 2C|2B 01 2A 03 02 7B <pid> 33`` 的 ``HandleCameraHidMessage``
  开头结构（4229/4419 IL 完全一致，见 ``analysis/capture-trigger/README.md``）。

结果可信
--------
``RemotingNotifyCamera.Notify`` 无论消息是否被处理都返回 ``true``（门关闭、pid/vid 不匹配、
当前不在相机画面时都会静默丢弃），因此**不能**把 ``true`` 当成拍照成功。本模块在发送
Key5 后扫描 ``<盘符>:\\EasiCameraPhoto\\<日期>\\`` 是否出现新的 jpg/png，只有真的拍到照片
才算成功；否则返回失败原因，交给 UI 自动化兜底。
"""

from __future__ import annotations

import ctypes
import logging
import os
import re
import time
from ctypes import wintypes
from dataclasses import dataclass

from . import bridge_patch, capture_trigger, dotnet_meta, hid, patch_engine, settings, sysinfo

log = logging.getLogger(__name__)

#: 目标文件（Main 目录下）
FILE_NAME = "EasiCamera.Communication.dll"
BUSINESS_FILE_NAME = "EasiCamera.Business.dll"
#: 补丁 1：``ldc.i4.0`` -> ``ldc.i4.1``
EXPECTED_BYTE = 0x16
PATCHED_BYTE = 0x17
#: 补丁 2：``brfalse.s`` -> ``br.s``
HID_GATE_EXPECTED = dotnet_meta.HID_GATE_ORIGINAL
HID_GATE_PATCHED = dotnet_meta.HID_GATE_PATCHED

#: 拍照保存目录（EasiCamera 写盘位置：``<盘符>:\\EasiCameraPhoto\\<日期>\\``）
PHOTO_ROOT_NAME = "EasiCameraPhoto"
PHOTO_SUFFIXES = (".jpg", ".jpeg", ".png")

#: 生产代码不维护版本白名单/黑名单；版本号仅从目录名启发式读取用于展示，
#: 定位与打补丁完全依赖 dotnet_meta 的 .NET 元数据 + IL 结构匹配。
_VERSION_RE = re.compile(r"EasiCamera[_\- ]?(\d+(?:\.\d+){2,3})", re.IGNORECASE)

DESCRIPTION = "解除 EasiCamera 内部两道通知门控，让一键相机可以模拟机身拍照键（Key5）"


@dataclass
class RemoteKeyState:
    """机身拍照键补丁状态（Communication + Business 两个文件）。"""

    main_dir: str = ""
    file_path: str = ""
    version: str | None = None
    state: str = "missing"  # missing | unsupported | original | partial | patched | unknown
    message: str = ""
    running: bool = False
    process_start: float | None = None
    patch_ts: float = 0.0
    pending_restart: bool = False
    ready: bool = False
    # 补丁 1（Communication.dll）定位结果
    offset: int | None = None
    field_token: int | None = None
    mode: str = ""
    # 补丁 2（Business.dll）定位结果
    business_file_path: str = ""
    business_offset: int | None = None
    business_field_token: int | None = None
    business_mode: str = ""
    # 通用拍照桥（CaptureBridge 已注入 Communication.dll）
    bridge: bool = False

    @property
    def installed(self) -> bool:
        return self.state == "patched"

    @property
    def trigger_mode_text(self) -> str:
        if self.ready:
            return "通用拍照桥（IPC Key5）"
        if self.state == "patched":
            return "已启用（等待重启 EasiCamera）"
        if self.state == "partial":
            return "补丁不完整（重新启用后可用）"
        return "未启用（点击上方启用）"

    @property
    def offset_text(self) -> str:
        return f"0x{self.offset:X}" if self.offset else "auto"

    @property
    def business_offset_text(self) -> str:
        return f"0x{self.business_offset:X}" if self.business_offset else "auto"

    @property
    def patch_points_text(self) -> str:
        return f"Communication {self.offset_text} / Business {self.business_offset_text}"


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
    """取进程 PID 列表（Toolhelp32 快照，失败回退 tasklist）。"""
    try:
        return sysinfo.find_process_pids(name)
    except Exception:  # noqa: BLE001
        pass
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
    """启发式检测两处补丁点是否可修补 / 已修补（只读）。"""
    directory = resolve_main_dir(main_dir)
    if not directory:
        return RemoteKeyState(state="missing", message="未找到 EasiCamera 安装目录")
    file_path = os.path.join(directory, FILE_NAME)
    business_path = os.path.join(directory, BUSINESS_FILE_NAME)
    if not os.path.isfile(file_path):
        return RemoteKeyState(main_dir=directory, state="missing", message=f"缺少 {FILE_NAME}")
    if not os.path.isfile(business_path):
        return RemoteKeyState(
            main_dir=directory,
            file_path=file_path,
            state="missing",
            message=f"缺少 {BUSINESS_FILE_NAME}（EasiCamera 安装目录不完整）",
        )
    try:
        comm_data = _read_bytes(file_path)
        business_data = _read_bytes(business_path)
    except OSError as exc:
        return RemoteKeyState(
            main_dir=directory, file_path=file_path, state="unknown", message=f"读取失败：{exc}"
        )

    comm_target = dotnet_meta.locate_target(comm_data)
    if comm_target is None:
        return RemoteKeyState(
            main_dir=directory,
            file_path=file_path,
            state="unsupported",
            message="未在 Communication.dll 中找到可修补的 TimerOnTick 门控（版本差异过大）",
        )
    business_target = dotnet_meta.locate_hid_gate(business_data)
    if business_target is None:
        return RemoteKeyState(
            main_dir=directory,
            file_path=file_path,
            state="unsupported",
            message="未在 Business.dll 中找到可修补的 HandleCameraHidMessage 门控（版本差异过大）",
        )

    version = _version_from_path(directory)
    running_names = sysinfo.find_easicamera_processes()
    running = "EasiCamera.exe" in running_names
    starts = process_start_times("EasiCamera.exe") if running else []
    process_start = max(starts) if starts else None
    patch_ts = float(settings.get("remote_key_patch_ts") or 0.0)
    bridge = bridge_patch.is_patched(file_path)
    patched_any = comm_target.patched or business_target.patched or bridge
    pending = bool(patched_any and running and process_start and patch_ts and process_start < patch_ts - 2)

    if comm_target.patched and business_target.patched and bridge:
        state = "patched"
        message = "机身拍照键补丁已启用（Communication + Business + 通用拍照桥，自动识别）"
    elif patched_any:
        state = "partial"
        message = (
            "机身拍照键补丁不完整（"
            f"Communication {'已补' if comm_target.patched else '未补'} / "
            f"Business {'已补' if business_target.patched else '未补'} / "
            f"通用拍照桥 {'已注入' if bridge else '未注入'}），请重新启用"
        )
    else:
        state = "original"
        message = (
            f"可自动识别补丁点（Communication 0x{comm_target.offset:X} / "
            f"Business 0x{business_target.offset:X}），未启用"
        )
    if pending:
        message += "（需重启 EasiCamera 生效）"

    return RemoteKeyState(
        main_dir=directory,
        file_path=file_path,
        version=version,
        state=state,
        message=message,
        running=running,
        process_start=process_start,
        patch_ts=patch_ts,
        pending_restart=pending,
        ready=bool(state == "patched" and not pending),
        bridge=bridge,
        offset=comm_target.offset,
        field_token=comm_target.field_token,
        mode=comm_target.mode,
        business_file_path=business_path,
        business_offset=business_target.offset,
        business_field_token=business_target.field_token,
        business_mode="metadata-structure",
    )


# ---------------------------------------------------------------------------
# 应用 / 恢复补丁
# ---------------------------------------------------------------------------
def _running_guard() -> str | None:
    names = sysinfo.find_easicamera_processes()
    if names:
        return "EasiCamera 正在运行（" + "、".join(names) + "），请先完全退出后再操作"
    return None


def _backup_root() -> str | None:
    return str(settings.get("patch_backup_root") or "") or None


def _patch_one(path: str, data: bytes, offset: int, original_byte: int, patched_byte: int, label: str) -> bytes:
    """校验并替换单个字节，返回新数据（不落盘）。"""
    if offset >= len(data):
        raise ValueError(f"{label} 偏移 0x{offset:X} 超出文件大小")
    if data[offset] != original_byte:
        raise ValueError(
            f"{label} 偏移 0x{offset:X} 校验失败（期望 {original_byte:02X}，实际 {data[offset]:02X}）"
        )
    updated = bytearray(data)
    updated[offset] = patched_byte
    return bytes(updated)


def apply_patch(main_dir: str | None = None) -> dict:
    """给 Communication.dll 与 Business.dll 打「解除两道通知门控」补丁（自动备份 + 校验）。"""
    state = detect(main_dir)
    if state.state == "missing":
        return {"ok": False, "message": state.message or "未找到 EasiCamera 安装目录"}
    if state.state == "unsupported":
        return {"ok": False, "message": state.message}
    if state.state == "patched":
        return {"ok": True, "already": True, "message": "补丁已经启用", "state": state}
    if state.offset is None or state.business_offset is None:
        return {"ok": False, "message": state.message or "无法识别补丁点"}
    guard = _running_guard()
    if guard:
        return {"ok": False, "message": guard, "state": state}
    try:
        comm_original = _read_bytes(state.file_path)
        business_original = _read_bytes(state.business_file_path)
    except OSError as exc:
        return {"ok": False, "message": f"读取失败：{exc}"}

    comm_check = dotnet_meta.locate_target(comm_original)
    business_check = dotnet_meta.locate_hid_gate(business_original)
    if comm_check is None or business_check is None:
        return {"ok": False, "message": "补丁点重新定位失败，请刷新状态后重试"}

    try:
        comm_data = comm_original
        if not comm_check.patched:
            comm_data = _patch_one(
                state.file_path,
                comm_original,
                comm_check.offset,
                EXPECTED_BYTE,
                PATCHED_BYTE,
                "Communication.dll",
            )
        business_data = business_original
        if not business_check.patched:
            business_data = _patch_one(
                state.business_file_path,
                business_original,
                business_check.offset,
                HID_GATE_EXPECTED,
                HID_GATE_PATCHED,
                "Business.dll",
            )
    except ValueError as exc:
        return {"ok": False, "message": str(exc)}

    # 补丁后重新定位，确认仍是同一门控点且变为已补丁状态
    check_comm = dotnet_meta.locate_target(comm_data)
    if check_comm is None or not check_comm.patched or check_comm.offset != comm_check.offset:
        return {"ok": False, "message": "Communication.dll 补丁后校验失败（启发式重新定位不一致）"}
    check_business = dotnet_meta.locate_hid_gate(business_data)
    if check_business is None or not check_business.patched or check_business.offset != business_check.offset:
        return {"ok": False, "message": "Business.dll 补丁后校验失败（启发式重新定位不一致）"}

    changed = {
        FILE_NAME: (comm_original, comm_data, comm_check.patched),
        BUSINESS_FILE_NAME: (business_original, business_data, business_check.patched),
    }
    written: dict[str, bytes] = {}
    backup_dir = ""
    try:
        backup_dir = patch_engine._make_backup_dir(state.main_dir, _backup_root())
        patch_engine._backup_files(
            state.main_dir,
            backup_dir,
            {FILE_NAME: comm_original, BUSINESS_FILE_NAME: business_original},
        )
        for name, (original, patched, already) in changed.items():
            if already or original == patched:
                continue
            target = state.file_path if name == FILE_NAME else state.business_file_path
            patch_engine._write_atomic(target, patched)
            written[name] = original
        # 写入后校验
        if dotnet_meta.locate_target(_read_bytes(state.file_path)) is None:
            raise RuntimeError("Communication.dll 写入后校验失败")
        if dotnet_meta.locate_hid_gate(_read_bytes(state.business_file_path)) is None:
            raise RuntimeError("Business.dll 写入后校验失败")
        # 注入通用拍照桥：不再依赖 CurrentCameraController/HidComponent
        bridge_result = bridge_patch.apply(state.main_dir, state.file_path, backup_dir)
        if not bridge_result.get("ok"):
            raise RuntimeError(str(bridge_result.get("message") or "通用拍照桥注入失败"))
        if not bridge_patch.is_patched(state.file_path):
            raise RuntimeError("通用拍照桥注入后校验失败")
        settings.set("remote_key_patch_ts", time.time())
        settings.set("remote_key_patch_version", state.version or "auto")
    except Exception as exc:  # noqa: BLE001
        # 回滚已写入的文件，避免只打了一半
        for name, original in written.items():
            target = state.file_path if name == FILE_NAME else state.business_file_path
            try:
                patch_engine._write_atomic(target, original)
            except Exception:  # noqa: BLE001
                log.exception("回滚 %s 失败", name)
        return {"ok": False, "message": f"写入失败：{exc}"}

    return {
        "ok": True,
        "version": state.version,
        "offset": comm_check.offset,
        "business_offset": business_check.offset,
        "mode": state.mode,
        "backup_dir": backup_dir,
        "message": (
            "机身拍照键补丁已启用（Communication 0x%X + Business 0x%X + 通用拍照桥），"
            "请重启 EasiCamera 使其生效"
            % (comm_check.offset, business_check.offset)
        ),
    }


def restore_patch(main_dir: str | None = None) -> dict:
    """恢复 Communication.dll / Business.dll 为原版（用于出问题/卸载时回滚）。"""
    state = detect(main_dir)
    if bridge_patch.is_patched(state.file_path):
        # 桥补丁不是等长字节修改，必须先用注入前的字节补丁版本覆盖，再走字节回滚
        if not bridge_patch.restore_pre_bridge(state.file_path):
            return {
                "ok": False,
                "message": "缺少通用拍照桥的注入前备份，无法自动恢复；请重新安装 EasiCamera 或使用官方安装包修复",
            }
        state = detect(main_dir)
    if state.state not in ("patched", "partial") or state.offset is None or state.business_offset is None:
        return {"ok": True, "nothing": True, "message": "当前不是补丁状态，无需恢复", "state": state}
    guard = _running_guard()
    if guard:
        return {"ok": False, "message": guard}
    try:
        comm_original = _read_bytes(state.file_path)
        business_original = _read_bytes(state.business_file_path)
    except OSError as exc:
        return {"ok": False, "message": f"读取失败：{exc}"}

    comm_check = dotnet_meta.locate_target(comm_original)
    business_check = dotnet_meta.locate_hid_gate(business_original)
    if comm_check is None or business_check is None:
        return {"ok": False, "message": "补丁点重新定位失败，请刷新状态后重试"}

    try:
        comm_data = comm_original
        if comm_check.patched:
            comm_data = _patch_one(
                state.file_path,
                comm_original,
                comm_check.offset,
                PATCHED_BYTE,
                EXPECTED_BYTE,
                "Communication.dll",
            )
        business_data = business_original
        if business_check.patched:
            business_data = _patch_one(
                state.business_file_path,
                business_original,
                business_check.offset,
                HID_GATE_PATCHED,
                HID_GATE_EXPECTED,
                "Business.dll",
            )
    except ValueError as exc:
        return {"ok": False, "message": str(exc)}

    check_comm = dotnet_meta.locate_target(comm_data)
    if check_comm is None or check_comm.patched:
        return {"ok": False, "message": "Communication.dll 恢复后校验失败（启发式重新定位不一致）"}
    check_business = dotnet_meta.locate_hid_gate(business_data)
    if check_business is None or check_business.patched:
        return {"ok": False, "message": "Business.dll 恢复后校验失败（启发式重新定位不一致）"}

    written: dict[str, bytes] = {}
    backup_dir = ""
    try:
        backup_dir = patch_engine._make_backup_dir(state.main_dir, _backup_root())
        patch_engine._backup_files(
            state.main_dir,
            backup_dir,
            {FILE_NAME: comm_original, BUSINESS_FILE_NAME: business_original},
        )
        for name, current, restored in (
            (FILE_NAME, comm_original, comm_data),
            (BUSINESS_FILE_NAME, business_original, business_data),
        ):
            if current == restored:
                continue
            target = state.file_path if name == FILE_NAME else state.business_file_path
            patch_engine._write_atomic(target, restored)
            written[name] = current
        settings.set("remote_key_patch_ts", 0.0)
        bridge_patch.clear_backup_setting()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "message": f"写入失败：{exc}"}
    return {
        "ok": True,
        "backup_dir": backup_dir,
        "message": "已恢复原版 Communication.dll 与 Business.dll，请重启 EasiCamera",
    }


# ---------------------------------------------------------------------------
# 拍照落盘确认（EasiCamera 写入 <盘符>:\EasiCameraPhoto\<日期>\）
# ---------------------------------------------------------------------------
def _photo_watch_dirs(fast: bool = False) -> list[str]:
    """返回拍照目录；fast=True 只看根目录和今天，避免扫描历史日期目录。"""
    dirs: list[str] = []
    today = time.strftime("%Y-%m-%d")
    for letter in "CDEFGHIJKLMNOPQRSTUVWXYZ":
        root = "%s:\\%s" % (letter, PHOTO_ROOT_NAME)
        try:
            if not os.path.isdir(root):
                continue
            dirs.append(root)
            if fast:
                today_dir = os.path.join(root, today)
                if os.path.isdir(today_dir):
                    dirs.append(today_dir)
                continue
            with os.scandir(root) as entries:
                for entry in entries:
                    try:
                        if entry.is_dir():
                            dirs.append(entry.path)
                    except OSError:
                        continue
        except OSError:
            continue
    return dirs


def photo_snapshot(dirs: list | None = None, fast: bool = False) -> set:
    """拍照目录里现有图片的快照（路径 + 大小 + mtime），用于判断是否出现新照片。"""
    snapshot = set()
    for directory in (dirs if dirs is not None else _photo_watch_dirs(fast=fast)):
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    try:
                        if not entry.is_file():
                            continue
                        if not entry.name.lower().endswith(PHOTO_SUFFIXES):
                            continue
                        stat = entry.stat()
                        snapshot.add((entry.path, stat.st_size, int(stat.st_mtime)))
                    except OSError:
                        continue
        except OSError:
            continue
    return snapshot


def wait_for_new_photo(before: set, timeout: float = 1.2, dirs: list | None = None, fast: bool = True) -> str | None:
    """等待拍照目录出现新图片，返回新文件路径；超时返回 None。"""
    deadline = time.monotonic() + max(0.0, timeout)
    while True:
        for path, size, _mtime in photo_snapshot(dirs, fast=fast) - set(before or ()):
            if size > 0:
                return str(path)
        if time.monotonic() >= deadline:
            return None
        time.sleep(0.05)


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


def _candidate_pairs(devices: list[hid.HidDeviceInfo], business_path: str = "") -> list[tuple[int, int, str]]:
    """返回待尝试的 (pid, vid, 机型/来源) 列表。

    EasiCamera 的 ``CommonHidComponent`` 按 USB VID/PID 构造（8183 + 各机型 PID）。
    来源按可信度合并：HID 枚举 → 已安装 Business.dll 里的构造函数常量（覆盖 EasiCamera
    真正支持的机型 PID）→ 内置机型表。发错 PID 的通知会被 EasiCamera 忽略，无副作用。
    """
    pairs: list[tuple[int, int, str]] = []
    seen: set[tuple[int, int]] = set()
    vids: set[int] = set()
    for dev in devices:
        key = (int(dev.pid), int(dev.vid))
        if key in seen:
            continue
        seen.add(key)
        pairs.append((int(dev.pid), int(dev.vid), dev.model))
        vids.add(int(dev.vid))
    if business_path:
        try:
            pids = dotnet_meta.find_hid_component_pids(_read_bytes(business_path))
        except OSError:
            pids = []
        for pid in pids:
            key = (int(pid), 0x1FF7)
            if key in seen:
                continue
            seen.add(key)
            pairs.append((int(pid), 0x1FF7, "EasiCamera 常量"))
            vids.add(0x1FF7)
    for info in hid.MODELS:
        if info.vid not in vids:
            continue
        key = (int(info.pid), int(info.vid))
        if key in seen:
            continue
        seen.add(key)
        pairs.append((int(info.pid), int(info.vid), info.name + "（机型表）"))
    return pairs


def refresh_runtime_state(state: RemoteKeyState) -> RemoteKeyState:
    """刷新运行状态（页面缓存可能早于 EasiCamera 启动，必须每次触发前重查进程）。"""
    names = sysinfo.find_easicamera_processes()
    running = "EasiCamera.exe" in names
    state.running = running
    starts = process_start_times("EasiCamera.exe") if running else []
    state.process_start = max(starts) if starts else None
    if not running:
        state.pending_restart = False
        state.ready = False
        return state
    if state.patch_ts and state.process_start and state.process_start < state.patch_ts - 2:
        state.pending_restart = True
        state.ready = False
    else:
        state.pending_restart = False
        state.ready = bool(state.state == "patched")
    return state


def _is_transient_remoting_error(message: str) -> bool:
    """EasiCamera 切到照片/返回实时画面时 Remoting 对象会短暂重建，值得重试。"""
    text = (message or "").lower()
    hints = (
        "无法加载类型", "目标类型", "remoting", "ipc", "连接", "通道",
        "激活", "对象", "找不到指定的文件", "服务器", "server",
    )
    return any(hint in text for hint in hints)


def trigger_capture(timeout: float | None = None, confirm_timeout: float = 0.5, confirm: bool = True,
                    state: RemoteKeyState | None = None) -> capture_trigger.TriggerResult:
    """通过 EasiCamera 内部通道模拟机身拍照键（Key5），并确认照片真的落盘。"""
    if state is None:
        state = detect()
    else:
        state = refresh_runtime_state(state)
    log.info(
        "Key5 触发：state=%s ready=%s running=%s pending=%s 补丁点=%s",
        state.state, state.ready, state.running, state.pending_restart, state.patch_points_text,
    )
    if state.state == "missing":
        return capture_trigger.TriggerResult(ok=False, method="remote-key", message=state.message)
    if state.state == "patched" and not state.ready:
        return capture_trigger.TriggerResult(
            ok=False, method="remote-key", message=state.message or "补丁已写入，请重启 EasiCamera"
        )
    if state.state != "patched":
        return capture_trigger.TriggerResult(
            ok=False,
            method="remote-key",
            message="机身拍照键补丁未启用（可在本页启用，或继续用 UI 自动化）",
        )
    if not state.running:
        return capture_trigger.TriggerResult(
            ok=False, method="remote-key", message="EasiCamera 未运行，请先打开希沃视频展台"
        )
    if state.bridge:
        # 通用拍照桥与 pid/vid 无关，发一次即可（Notify 里已被改成直接执行拍照命令）
        pairs = [(3921, 8183, "通用拍照桥")]
    else:
        devices = _camera_devices()
        if not devices:
            return capture_trigger.TriggerResult(
                ok=False,
                method="remote-key",
                message="未检测到展台 HID 设备（请确认展台已连接、EasiCamera 已识别到设备）",
            )
        pairs = _candidate_pairs(devices, state.business_file_path)

    before = photo_snapshot(fast=True) if confirm else set()
    last_error = ""
    accepted = 0
    attempts: list[dict] = []
    log.info("Key5 候选 %d 个：%s（bridge=%s）", len(pairs), [(p, v) for p, v, _ in pairs], state.bridge)
    started = time.monotonic()
    for pid, vid, model in pairs:
        data = capture_trigger.remoting_notify(
            pid, vid, "Key5", timeout=timeout or capture_trigger.DEFAULT_TIMEOUT
        )
        attempts.append({"pid": pid, "vid": vid, "model": model, "ok": bool(data.get("ok"))})
        if data.get("ok"):
            accepted += 1
        else:
            last_error = str(data.get("error") or data.get("message") or last_error)
    if not accepted and state.bridge:
        # 点开照片/返回实时画面时 EasiCamera 的 Remoting 对象可能短暂重建；
        # 每次重试都会启动一个新的助手进程，等对象恢复后即可成功。
        for retry in range(1, 4):
            if not _is_transient_remoting_error(last_error):
                break
            delay = (0.35, 0.7, 1.0)[retry - 1]
            log.info("Key5 失败重试 %d/3（%.2fs 后）：%s", retry, delay, last_error)
            time.sleep(delay)
            data = capture_trigger.remoting_notify(
                3921, 8183, "Key5", timeout=timeout or capture_trigger.DEFAULT_TIMEOUT
            )
            attempts.append({"pid": 3921, "vid": 8183, "model": "通用拍照桥", "retry": retry,
                             "ok": bool(data.get("ok"))})
            if data.get("ok"):
                accepted = 1
                last_error = ""
                break
            last_error = str(data.get("error") or data.get("message") or last_error)
    log.info("Key5 通知完成：accepted=%d 用时 %.2fs", accepted, time.monotonic() - started)
    if not accepted:
        return capture_trigger.TriggerResult(
            ok=False,
            method="remote-key",
            message="模拟机身拍照键失败：%s" % (last_error or "Remoting 通道不可用"),
            raw={"attempts": attempts},
        )

    photo = wait_for_new_photo(before, confirm_timeout, fast=True) if confirm else None
    if confirm and not photo and state.bridge:
        # 首次按灯键时 EasiCamera 可能还在初始化，再补发一次（仍只拍一张）
        log.info("首次未确认到照片，补发一次通用拍照桥 Key5")
        capture_trigger.remoting_notify(3921, 8183, "Key5", timeout=timeout or capture_trigger.DEFAULT_TIMEOUT)
        photo = wait_for_new_photo(before, 0.4, fast=True)
    log.info("Key5 落盘确认：%s（等待 %.1fs）", photo or "未发现新照片", confirm_timeout)
    if confirm and not photo:
        return capture_trigger.TriggerResult(
            ok=False,
            method="remote-key",
            message=(
                "已向 EasiCamera 发送 Key5，但 %.1f 秒内没有出现新照片："
                "请确认展台画面处于相机视图（批注/白板/画面增强时 EasiCamera 会拒绝拍照），"
                "且窗口未被最小化" % confirm_timeout
            ),
            raw={"attempts": attempts},
        )
    element = {
        "pid": attempts[0]["pid"],
        "vid": attempts[0]["vid"],
        "model": attempts[0]["model"],
        "attempts": attempts,
    }
    if photo:
        element["photo"] = photo
    message = "已通过通用拍照桥执行 EasiCamera 拍照命令" if state.bridge else "已通过 EasiCamera 内部通道模拟机身拍照键（Key5）"
    if photo:
        message += "，照片已保存：%s" % photo
    return capture_trigger.TriggerResult(
        ok=True,
        method="remote-key",
        message=message,
        element=element,
        raw={"attempts": attempts, "photo": photo},
    )


# ---------------------------------------------------------------------------
# 诊断 / 自检
# ---------------------------------------------------------------------------
def validate() -> dict:
    """离线校验启发式定位/补丁字节约定（不触碰真实安装目录，不维护版本白名单）。"""
    errors: list[str] = []
    if EXPECTED_BYTE != 0x16 or PATCHED_BYTE != 0x17:
        errors.append("ldc.i4.0/1 字节约定异常")
    if HID_GATE_EXPECTED != 0x2C or HID_GATE_PATCHED != 0x2B:
        errors.append("brfalse.s/br.s 字节约定异常")
    if not callable(getattr(dotnet_meta, "locate_target", None)):
        errors.append("启发式定位器缺失（TimerOnTick）")
    if not callable(getattr(dotnet_meta, "locate_hid_gate", None)):
        errors.append("启发式定位器缺失（HandleCameraHidMessage）")
    return {"ok": not errors, "errors": errors, "mode": "heuristic"}


def helper_info() -> dict:
    return {
        "file": FILE_NAME,
        "business_file": BUSINESS_FILE_NAME,
        "offset_bytes": {"expected": EXPECTED_BYTE, "patched": PATCHED_BYTE},
        "hid_gate_bytes": {"expected": HID_GATE_EXPECTED, "patched": HID_GATE_PATCHED},
        "detection": "启发式：.NET 元数据字段 + IL 字节结构（不依赖版本号/哈希白名单）",
        "remoting_object": capture_trigger.REMOTING_OBJECT,
        "remoting_port": capture_trigger.REMOTING_PORT,
        "photo_root": PHOTO_ROOT_NAME,
    }
