"""机身拍照键模拟（core/remote_key.py）测试。

覆盖：补丁元数据自检、四个版本的原版/补丁状态识别、apply/restore 字节与哈希校验、
未启用时触发返回友好失败。测试使用 ``extracted/`` 下的官方 DLL 副本，不触碰真实安装目录。
"""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest

from core import dotnet_meta, remote_key

#: 四个代表性版本仅作回归样本（测试用），生产代码不维护版本白名单/黑名单。
REGRESSION_SAMPLES = {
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


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXTRACTED = os.path.join(os.path.dirname(BASE_DIR), "extracted")

VERSION_DIRS = {
    "2.0.10.3816": os.path.join(EXTRACTED, "v2.0.10.3816", "EasiCamera_2.0.10.3816", "Main"),
    "2.0.10.4087": os.path.join(EXTRACTED, "v20240912161108", "EasiCamera_2.0.10.4087", "Main"),
    "2.0.10.4229": os.path.join(EXTRACTED, "v2.0.10.4229", "EasiCamera_2.0.10.4229", "Main"),
    "2.1.0.4419": os.path.join(EXTRACTED, "v2.1.0.4419", "EasiCamera_2.1.0.4419", "Main"),
}


class PatchMetaTests(unittest.TestCase):
    def test_validate_metadata(self) -> None:
        result = remote_key.validate()
        self.assertTrue(result["ok"], result["errors"])
        self.assertEqual(result["mode"], "heuristic")

    def test_rules_are_single_byte_patches(self) -> None:
        for version, rule in REGRESSION_SAMPLES.items():
            self.assertGreater(rule["offset"], 0, version)
            self.assertNotEqual(rule["original_sha256"], rule["patched_sha256"], version)

    def test_heuristic_locates_known_offsets(self) -> None:
        for version, rule in REGRESSION_SAMPLES.items():
            with self.subTest(version=version):
                source = os.path.join(VERSION_DIRS[version], remote_key.FILE_NAME)
                if not os.path.isfile(source):
                    self.skipTest(f"缺少 {version} 解包目录")
                data = open(source, "rb").read()
                target = dotnet_meta.locate_target(data)
                self.assertIsNotNone(target)
                self.assertEqual(target.offset, rule["offset"])
                self.assertFalse(target.patched)
                self.assertEqual(target.mode, "metadata")

    def test_unsupported_file_is_unsupported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            main = os.path.join(tmp, "Main")
            os.makedirs(main)
            with open(os.path.join(main, remote_key.FILE_NAME), "wb") as fh:
                fh.write(b"not a real dll")
            state = remote_key.detect(main)
        self.assertEqual(state.state, "unsupported")
        self.assertFalse(state.ready)


class ApplyRestoreTests(unittest.TestCase):
    def _copy_version(self, version: str) -> str:
        source = os.path.join(VERSION_DIRS[version], remote_key.FILE_NAME)
        if not os.path.isfile(source):
            self.skipTest(f"缺少 {version} 解包目录")
        tmp = tempfile.mkdtemp(prefix="remote-key-")
        self.addCleanup(shutil.rmtree, tmp, True)
        main = os.path.join(tmp, f"EasiCamera_{version}", "Main")
        os.makedirs(main)
        shutil.copy2(source, os.path.join(main, remote_key.FILE_NAME))
        return main

    def test_apply_restore_all_versions(self) -> None:
        for version, rule in REGRESSION_SAMPLES.items():
            with self.subTest(version=version):
                main = self._copy_version(version)
                state = remote_key.detect(main)
                self.assertEqual(state.version, version)
                self.assertEqual(state.state, "original")
                self.assertFalse(state.ready)

                applied = remote_key.apply_patch(main)
                self.assertTrue(applied["ok"], applied.get("message"))
                self.assertIn("backup_dir", applied)
                patched = remote_key.detect(main)
                self.assertEqual(patched.state, "patched")
                self.assertTrue(patched.installed)

                with open(os.path.join(main, remote_key.FILE_NAME), "rb") as fh:
                    data = fh.read()
                self.assertEqual(remote_key.patch_engine.sha256_bytes(data), rule["patched_sha256"])
                self.assertEqual(data[rule["offset"]], remote_key.PATCHED_BYTE)

                restored = remote_key.restore_patch(main)
                self.assertTrue(restored["ok"], restored.get("message"))
                with open(os.path.join(main, remote_key.FILE_NAME), "rb") as fh:
                    data = fh.read()
                self.assertEqual(remote_key.patch_engine.sha256_bytes(data), rule["original_sha256"])
                self.assertEqual(remote_key.detect(main).state, "original")

    def test_apply_is_idempotent(self) -> None:
        for version in REGRESSION_SAMPLES:
            with self.subTest(version=version):
                main = self._copy_version(version)
                self.assertTrue(remote_key.apply_patch(main)["ok"])
                second = remote_key.apply_patch(main)
                self.assertTrue(second["ok"])
                self.assertTrue(second.get("already"))

    def test_unknown_version_still_patchable(self) -> None:
        """任意目录/任意版本：不靠版本号或哈希白名单，仅靠 .NET 元数据 + IL 结构启发式修补。"""
        version = "2.1.0.4419"
        source = os.path.join(VERSION_DIRS[version], remote_key.FILE_NAME)
        if not os.path.isfile(source):
            self.skipTest(f"缺少 {version} 解包目录")
        tmp = tempfile.mkdtemp(prefix="unknown-version-")
        self.addCleanup(shutil.rmtree, tmp, True)
        main = os.path.join(tmp, "Main")
        os.makedirs(main)
        shutil.copy2(source, os.path.join(main, remote_key.FILE_NAME))
        path = os.path.join(main, remote_key.FILE_NAME)
        with open(path, "ab") as fh:
            fh.write(b"\x00" * 16)  # 改变哈希/版本未知，不影响 PE 结构
        state = remote_key.detect(main)
        self.assertIsNone(state.version)  # 路径里没有版本号
        self.assertEqual(state.state, "original")
        self.assertEqual(state.offset, REGRESSION_SAMPLES[version]["offset"])
        applied = remote_key.apply_patch(main)
        self.assertTrue(applied["ok"], applied.get("message"))
        patched = remote_key.detect(main)
        self.assertEqual(patched.state, "patched")
        self.assertTrue(patched.ready)
        restored = remote_key.restore_patch(main)
        self.assertTrue(restored["ok"], restored.get("message"))
        self.assertEqual(remote_key.detect(main).state, "original")

    def test_trigger_without_patch_returns_friendly_error(self) -> None:
        from unittest import mock

        fake = remote_key.RemoteKeyState(state="original", message="未启用")
        with mock.patch.object(remote_key, "detect", return_value=fake):
            result = remote_key.trigger_capture()
        self.assertFalse(result.ok)
        self.assertEqual(result.method, "remote-key")
        self.assertIn("未启用", result.message)


if __name__ == "__main__":
    unittest.main()
