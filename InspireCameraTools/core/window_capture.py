"""窗口截图兜底：当 Key5 与 UIA 都失败时，直接截取 EasiCamera 窗口画面并保存。

不依赖 EasiCamera 内部命令，也不依赖展台是否被识别为希沃设备；只要相机画面显示在
EasiCamera 窗口里就能留下一张照片（会包含 EasiCamera 工具栏等界面元素）。
优先 PrintWindow(..., 2)，全黑时退回屏幕 BitBlt。
"""

from __future__ import annotations

import ctypes
import logging
import os
import time
from ctypes import wintypes
from pathlib import Path

log = logging.getLogger(__name__)

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

SRCCOPY = 0x00CC0020
DIB_RGB_COLORS = 0
BI_RGB = 0
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SW_RESTORE = 9
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wintypes.DWORD * 3)]


def _process_name(pid: int) -> str:
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        size = wintypes.DWORD(len(buf))
        if not kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return ""
        return os.path.basename(buf.value or "")
    finally:
        kernel32.CloseHandle(handle)


def window_rect(hwnd: int):
    """返回窗口屏幕矩形 (left, top, right, bottom)，失败返回 None。"""
    rect = wintypes.RECT()
    if not hwnd or not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    return (int(rect.left), int(rect.top), int(rect.right), int(rect.bottom))


def find_easicamera_window() -> int:
    """返回 EasiCamera 主窗口句柄（优先可见、非零尺寸），找不到返回 0。"""
    found: list[int] = []

    def _callback(hwnd, _lparam):
        try:
            if not user32.IsWindowVisible(hwnd):
                return True
            rect = wintypes.RECT()
            if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return True
            if rect.right - rect.left < 200 or rect.bottom - rect.top < 200:
                return True
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value and _process_name(pid.value).lower() == "easicamera.exe":
                found.append(int(hwnd))
                return False
        except Exception:  # noqa: BLE001
            pass
        return True

    user32.EnumWindows(WNDENUMPROC(_callback), 0)
    return found[0] if found else 0


def _image_from_bitmap(mem_dc: int, bitmap: int, width: int, height: int):
    from PIL import Image

    info = BITMAPINFO()
    header = info.bmiHeader
    header.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    header.biWidth = width
    header.biHeight = -height  # 负数 = 从上到下
    header.biPlanes = 1
    header.biBitCount = 32
    header.biCompression = BI_RGB
    buffer = ctypes.create_string_buffer(width * height * 4)
    if not gdi32.GetDIBits(mem_dc, bitmap, 0, height, buffer, ctypes.byref(info), DIB_RGB_COLORS):
        return None
    return Image.frombuffer("RGB", (width, height), buffer, "raw", "BGRX", 0, 1)


def capture_window(save_dir: str | Path | None = None) -> str | None:
    """截取 EasiCamera 窗口并保存为 JPG，返回文件路径；失败返回 None。"""
    hwnd = find_easicamera_window()
    if not hwnd:
        log.info("窗口截图：未找到 EasiCamera 窗口")
        return None
    try:
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, SW_RESTORE)
            time.sleep(0.3)
        user32.SetForegroundWindow(hwnd)
        time.sleep(0.2)
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        width = rect.right - rect.left
        height = rect.bottom - rect.top
        if width < 100 or height < 100:
            log.info("窗口截图：窗口尺寸异常 %sx%s", width, height)
            return None

        window_dc = user32.GetWindowDC(hwnd)
        mem_dc = gdi32.CreateCompatibleDC(window_dc)
        bitmap = gdi32.CreateCompatibleBitmap(window_dc, width, height)
        gdi32.SelectObject(mem_dc, bitmap)
        try:
            user32.PrintWindow(hwnd, mem_dc, 2)
            image = _image_from_bitmap(mem_dc, bitmap, width, height)
            if image is not None:
                gray = image.convert("L")
                if gray.getextrema()[1] <= 8:
                    # 硬件加速窗口 PrintWindow 可能是全黑，退回屏幕 BitBlt
                    screen_dc = user32.GetDC(0)
                    gdi32.BitBlt(mem_dc, 0, 0, width, height, screen_dc, rect.left, rect.top, SRCCOPY)
                    user32.ReleaseDC(0, screen_dc)
                    image = _image_from_bitmap(mem_dc, bitmap, width, height)
            if image is None:
                return None

            target_dir = Path(save_dir) if save_dir else Path.home() / "Pictures" / "InspireCameraTools"
            target_dir.mkdir(parents=True, exist_ok=True)
            path = target_dir / ("ICT_%s.jpg" % time.strftime("%Y%m%d_%H%M%S"))
            image.save(str(path), "JPEG", quality=92)
            log.info("窗口截图已保存：%s（%sx%s）", path, width, height)
            return str(path)
        finally:
            gdi32.DeleteObject(bitmap)
            gdi32.DeleteDC(mem_dc)
            user32.ReleaseDC(hwnd, window_dc)
    except Exception:  # noqa: BLE001
        log.exception("窗口截图失败")
        return None
