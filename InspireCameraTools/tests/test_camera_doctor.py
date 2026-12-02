"""拍照诊断（core/camera_doctor.py）与 PID 常量解析测试。"""

from __future__ import annotations

import os
import struct
import unittest

from core import camera_doctor, dotnet_meta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXTRACTED = os.path.join(os.path.dirname(BASE_DIR), "extracted")
BUSINESS_4419 = os.path.join(
    EXTRACTED, "v2.1.0.4419", "EasiCamera_2.1.0.4419", "Main", "EasiCamera.Business.dll"
)


class HidComponentPidTests(unittest.TestCase):
    def test_synthetic_constructor_constants(self) -> None:
        data = (
            b"\x00" * 8
            + b"\x20\xf7\x1f\x00\x00\x20"
            + struct.pack("<I", 3921)
            + b"\x73"
            + b"\x00" * 4
            + b"\x20\xf7\x1f\x00\x00\x1f"
            + b"\x16"  # ldc.i4.s 22? 这里仅验证不会误判
            + b"\x73"
        )
        pids = dotnet_meta.find_hid_component_pids(data)
        self.assertIn(3921, pids)

    def test_real_business_dll(self) -> None:
        if not os.path.isfile(BUSINESS_4419):
            self.skipTest("缺少 2.1.0.4419 解包目录")
        data = open(BUSINESS_4419, "rb").read()
        pids = dotnet_meta.find_hid_component_pids(data)
        self.assertGreaterEqual(len(pids), 10)
        for expected in (3845, 3862, 3921, 3981):
            self.assertIn(expected, pids)


class DoctorReportTests(unittest.TestCase):
    def test_format_report_contains_key_sections(self) -> None:
        data = {
            "generated_at": "2026-12-02 12:00:00",
            "app_version": "1.1.1",
            "frozen": True,
            "admin": True,
            "install_dir_setting": r"C:\Program Files (x86)\Seewo\EasiCamera\Main",
            "patch": {
                "state": "patched",
                "ready": True,
                "pending_restart": False,
                "message": "已启用",
                "main_dir": r"C:\Program Files (x86)\Seewo\EasiCamera\Main",
                "comm_offset": 10682,
                "business_offset": 8219,
            },
            "files": [],
            "easicamera": {"running": True, "processes": ["EasiCamera.exe"], "start_times": ["2026-12-02 11:00:00"]},
            "hid_devices": [{"vid_pid": "VID_1FF7&PID_0F51", "model": "SC06", "path": r"\\?\hid#..."}],
            "photo": {"watch_dirs": [r"D:\EasiCameraPhoto\2026-12-02"], "existing": 0},
            "key5": {
                "attempts": [{"pid": 3921, "vid": 8183, "source": "EasiCamera 常量", "ok": True,
                              "error": "", "elapsed_ms": 12}],
                "accepted": 1,
                "notify_elapsed_ms": 12,
                "new_photo": r"D:\EasiCameraPhoto\2026-12-02\x.jpg",
            },
            "uia": {"ok": True, "elapsed_ms": 120, "error": "", "element": {"name": "拍照"}},
            "elapsed_ms": 500,
        }
        text = camera_doctor.format_report(data)
        for keyword in ("补丁状态", "EasiCamera 进程", "HID 设备", "Key5 候选", "UIA 拍照按钮", "新照片"):
            self.assertIn(keyword, text)
        self.assertIn("3921", text)
        self.assertIn("x.jpg", text)


if __name__ == "__main__":
    unittest.main()
