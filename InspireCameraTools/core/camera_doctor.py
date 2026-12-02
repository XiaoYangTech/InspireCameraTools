"""一键相机链路诊断：把"按灯键→拍照"每一环的状态写成可回传的报告。

覆盖：安装目录、补丁状态与文件哈希、EasiCamera 进程/启动时间、HID 设备、
Key5 通知候选与实际返回、照片落盘目录、UIA 拍照按钮探测耗时。
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

from . import capture_trigger, dotnet_meta, hid, patch_engine, remote_key, settings, sysinfo, window_capture

def _file_info(path: str) -> dict:
    info = {"path": path, "exists": os.path.isfile(path)}
    if not info["exists"]:
        return info
    try:
        stat = os.stat(path)
        info["size"] = stat.st_size
        info["mtime"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(stat.st_mtime))
        info["sha256"] = patch_engine.sha256_bytes(open(path, "rb").read())
    except OSError as exc:
        info["error"] = str(exc)
    return info


def _easicamera_window_info() -> dict:
    info: dict = {"found": False}
    try:
        hwnd = window_capture.find_easicamera_window()
    except Exception:  # noqa: BLE001
        hwnd = 0
    if not hwnd:
        return info
    rect = window_capture.window_rect(hwnd)
    info.update({"found": True, "hwnd": int(hwnd), "rect": str(rect) if rect else ""})
    return info


def _easicamera_log_lines(limit: int = 60) -> list[str]:
    """从 EasiCamera 自己的日志里挑出相机/HID/拍照相关行（便于判断控制器是否创建）。"""
    root = Path(os.environ.get("APPDATA", "")) / "Seewo" / "EasiCamera" / "Log"
    try:
        files = sorted(root.glob("*/all_info.txt"), key=lambda item: item.stat().st_mtime, reverse=True)
    except OSError:
        return []
    if not files:
        return []
    try:
        lines = files[0].read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    keywords = ("device", "camera", "hid", "sc0", "capture", "photo", "controller", "展台", "拍照")
    picked = [line for line in lines if any(word in line.lower() for word in keywords)]
    return picked[-limit:]


def collect(probe_uia: bool = True) -> dict:
    """采集一次完整链路状态（会真的发送一次 Key5 并检查落盘）。"""
    started = time.monotonic()
    state = remote_key.detect()
    data: dict = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "app_version": settings.APP_VERSION,
        "frozen": bool(getattr(sys, "frozen", False)),
        "admin": sysinfo.is_admin(),
        "install_dir_setting": str(settings.get("install_dir") or ""),
        "patch": {
            "state": state.state,
            "ready": state.ready,
            "message": state.message,
            "version": state.version,
            "main_dir": state.main_dir,
            "comm_offset": state.offset,
            "business_offset": state.business_offset,
            "patch_ts": state.patch_ts,
            "pending_restart": state.pending_restart,
        },
        "files": [_file_info(state.file_path), _file_info(state.business_file_path)],
        "easicamera": {
            "running": state.running,
            "processes": sysinfo.find_easicamera_processes(),
            "start_times": [
                time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))
                for ts in remote_key.process_start_times()
            ],
        },
        "window": _easicamera_window_info(),
        "easicamera_log": _easicamera_log_lines(),
    }

    devices = remote_key._camera_devices()
    data["hid_devices"] = [
        {
            "vid": int(dev.vid),
            "pid": int(dev.pid),
            "vid_pid": "VID_%04X&PID_%04X" % (int(dev.vid), int(dev.pid)),
            "model": dev.model,
            "path": getattr(dev, "path", ""),
        }
        for dev in devices
    ]
    pairs = remote_key._candidate_pairs(devices, state.business_file_path)
    data["candidates"] = [{"pid": p, "vid": v, "source": src} for p, v, src in pairs]

    data["photo"] = {
        "watch_dirs": remote_key._photo_watch_dirs(),
        "existing": len(remote_key.photo_snapshot()),
    }

    # 真实发送一遍 Key5（诊断本身会尝试拍一张）
    attempts = []
    before = remote_key.photo_snapshot()
    notify_started = time.monotonic()
    if not state.running:
        data["key5"] = {"attempts": [], "accepted": 0, "note": "EasiCamera 未运行，跳过 Key5",
                        "new_photo": None,
                        "photo_count_after": len(remote_key.photo_snapshot())}
        pairs = []
    for pid, vid, source in pairs:
        t0 = time.monotonic()
        result = capture_trigger.remoting_notify(pid, vid, "Key5")
        attempts.append(
            {
                "pid": pid,
                "vid": vid,
                "source": source,
                "ok": bool(result.get("ok")),
                "error": result.get("error") or "",
                "elapsed_ms": int((time.monotonic() - t0) * 1000),
            }
        )
    data["key5"] = {
        "attempts": attempts,
        "accepted": sum(1 for item in attempts if item["ok"]),
        "notify_elapsed_ms": int((time.monotonic() - notify_started) * 1000),
    }
    if pairs:
        accepted = sum(1 for item in attempts if item["ok"])
        photo = remote_key.wait_for_new_photo(before, 1.5) if accepted else None
        data["key5"] = {
            "attempts": attempts,
            "accepted": accepted,
            "notify_elapsed_ms": int((time.monotonic() - notify_started) * 1000),
            "new_photo": photo,
            "photo_count_after": len(remote_key.photo_snapshot()),
        }

    if probe_uia:
        t0 = time.monotonic()
        try:
            probe = capture_trigger.probe_capture_button()
            data["uia"] = {
                "ok": bool(probe.get("ok")),
                "error": probe.get("error") or "",
                "element": probe.get("element") or {},
                "elapsed_ms": int((time.monotonic() - t0) * 1000),
            }
        except Exception as exc:  # noqa: BLE001
            data["uia"] = {"ok": False, "error": f"{exc.__class__.__name__}: {exc}"}
    data["elapsed_ms"] = int((time.monotonic() - started) * 1000)
    return data


def format_report(data: dict) -> str:
    """把 collect() 的结果格式化成便于阅读/回传的文本。"""
    lines: list[str] = []
    add = lines.append
    add("=== 亿方展台管家 · 一键相机链路诊断 ===")
    add(f"生成时间：{data.get('generated_at')}")
    add(f"应用版本：{data.get('app_version')}（打包={data.get('frozen')}，管理员={data.get('admin')}）")
    add(f"设置里的安装目录：{data.get('install_dir_setting') or '（空）'}")

    patch = data.get("patch") or {}
    add("")
    add("--- 补丁状态 ---")
    add(f"state={patch.get('state')} ready={patch.get('ready')} pending_restart={patch.get('pending_restart')}")
    add(f"message={patch.get('message')}")
    add(f"main_dir={patch.get('main_dir')}")
    add(f"offset: Communication={patch.get('comm_offset')} Business={patch.get('business_offset')}")
    for item in data.get("files") or []:
        add(
            f"file: {item.get('path')}\n"
            f"      exists={item.get('exists')} size={item.get('size')} mtime={item.get('mtime')}"
        )

    easi = data.get("easicamera") or {}
    add("")
    add("--- EasiCamera 进程 ---")
    add(f"running={easi.get('running')} processes={easi.get('processes')} start={easi.get('start_times')}")
    window = data.get("window") or {}
    add(f"window: found={window.get('found')} hwnd={window.get('hwnd')} rect={window.get('rect')}")

    log_lines = data.get("easicamera_log") or []
    if log_lines:
        add("")
        add("--- EasiCamera 日志（相机/HID/拍照相关）---")
        for line in log_lines[-25:]:
            add(line)

    add("")
    add("--- HID 设备 ---")
    devices = data.get("hid_devices") or []
    if not devices:
        add("（未发现希沃 HID）")
    for dev in devices:
        add(f"{dev.get('vid_pid')} {dev.get('model')} {dev.get('path')}")

    add("")
    add("--- Key5 候选与通知结果 ---")
    for item in (data.get("key5") or {}).get("attempts") or []:
        add(
            "pid=%s vid=%s source=%s ok=%s %sms %s"
            % (item.get("pid"), item.get("vid"), item.get("source"), item.get("ok"),
               item.get("elapsed_ms"), item.get("error") or "")
        )
    add(f"accepted={(data.get('key5') or {}).get('accepted')} "
        f"notify_elapsed_ms={(data.get('key5') or {}).get('notify_elapsed_ms')}")
    if (data.get("key5") or {}).get("attempts") and not (data.get("key5") or {}).get("accepted"):
        add("提示：Notify 全部返回 false，通常表示 EasiCamera 当前没有活动的相机控制器，")
        add("      或相机被当作第三方设备（HidComponent 为空）。请让相机画面显示出来后再诊断。")
    add(f"新照片：{(data.get('key5') or {}).get('new_photo') or '（无）'}")
    add(f"照片目录：{(data.get('photo') or {}).get('watch_dirs')}")

    uia = data.get("uia")
    if uia:
        add("")
        add("--- UIA 拍照按钮探测 ---")
        add(f"ok={uia.get('ok')} elapsed={uia.get('elapsed_ms')}ms error={uia.get('error')}")
        element = uia.get("element") or {}
        if element:
            add(f"element={json.dumps(element, ensure_ascii=False)}")

    add("")
    add(f"总耗时：{data.get('elapsed_ms')}ms")
    return "\n".join(lines)


def save_report(text: str) -> Path:
    path = settings.logs_dir() / ("camera-doctor-%s.txt" % time.strftime("%Y%m%d-%H%M%S"))
    path.write_text(text, encoding="utf-8")
    return path


def run(probe_uia: bool = True) -> tuple[dict, str, Path]:
    data = collect(probe_uia=probe_uia)
    text = format_report(data)
    return data, text, save_report(text)
