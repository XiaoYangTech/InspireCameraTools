"""机器码 / 磁盘锚点（core/hwid.py）测试（全部离线，mock PowerShell）。"""

from __future__ import annotations

import hashlib
import unittest
from unittest import mock

from core import hwid


class CleanTests(unittest.TestCase):
    def test_clean_normalizes_and_filters_garbage(self) -> None:
        self.assertEqual(hwid._clean("4c4c4544-004d-3510-8051-b5c04f4e4e31"),
                         "4C4C4544004D35108051B5C04F4E4E31")
        self.assertEqual(hwid._clean("  To be filled by O.E.M. "), "")
        self.assertEqual(hwid._clean("System Serial Number"), "")
        self.assertEqual(hwid._clean("0000000000000000"), "")
        self.assertEqual(hwid._clean("FFFFFFFFFFFF"), "")
        self.assertEqual(hwid._clean(""), "")


class MachineCodeTests(unittest.TestCase):
    def setUp(self) -> None:
        hwid.clear_cache()

    def tearDown(self) -> None:
        hwid.clear_cache()

    def test_known_smbios_fields(self) -> None:
        fields = [
            "4C4C4544-004D-3510-8051-B5C04F4E4E31",
            "BOARD-1234",
            "BIOS-5678",
        ]
        with mock.patch.object(hwid, "_run_powershell", return_value=fields):
            code = hwid.machine_code()
        expected = hashlib.sha256(
            b"yfyw-hwid-v2:4C4C4544004D35108051B5C04F4E4E31|BOARD1234|BIOS5678"
        ).hexdigest()
        self.assertEqual(code, expected)
        self.assertEqual(len(code), 64)

    def test_all_garbage_returns_empty(self) -> None:
        with mock.patch.object(hwid, "_run_powershell", return_value=["", "NONE", "To be filled by O.E.M."]):
            self.assertEqual(hwid.machine_code(), "")

    def test_disk_code(self) -> None:
        with mock.patch.object(hwid, "_run_powershell", return_value=["WD-WX42A1234567"]):
            code = hwid.disk_code()
        expected = hashlib.sha256(b"yfyw-disk-v1:WDWX42A1234567").hexdigest()
        self.assertEqual(code, expected)

    def test_report_fields_omits_empty_anchors(self) -> None:
        with mock.patch.object(hwid, "machine_code", return_value=""), mock.patch.object(
            hwid, "disk_code", return_value="b" * 64
        ):
            self.assertEqual(hwid.report_fields(), {"disk_code": "b" * 64})


if __name__ == "__main__":
    unittest.main()
