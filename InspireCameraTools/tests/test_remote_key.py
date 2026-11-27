"""机身拍照键模拟（core/remote_key.py）测试。

覆盖：补丁元数据自检、四个版本的原版/补丁状态识别、apply/restore 字节与哈希校验、
未启用时触发返回友好失败。测试使用 ``extracted/`` 下的官方 DLL 副本，不触碰真实安装目录。
"""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest

from core import remote_key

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
        self.assertEqual(sorted(result["versions"]), sorted(remote_key.PATCHES))

    def test_rules_are_single_byte_patches(self) -> None:
        for version, rule in remote_key.PATCHES.items():
            self.assertGreater(rule["offset"], 0, version)
            self.assertNotEqual(rule["original_sha256"], rule["patched_sha256"], version)

    def test_unsupported_file_is_unknown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            main = os.path.join(tmp, "Main")
            os.makedirs(main)
            with open(os.path.join(main, remote_key.FILE_NAME), "wb") as fh:
                fh.write(b"not a real dll")
            state = remote_key.detect(main)
        self.assertEqual(state.state, "unknown")
        self.assertFalse(state.ready)


class ApplyRestoreTests(unittest.TestCase):
    def _copy_version(self, version: str) -> str:
        source = os.path.join(VERSION_DIRS[version], remote_key.FILE_NAME)
        if not os.path.isfile(source):
            self.skipTest(f"缺少 {version} 解包目录")
        tmp = tempfile.mkdtemp(prefix="remote-key-")
        self.addCleanup(shutil.rmtree, tmp, True)
        main = os.path.join(tmp, "Main")
        os.makedirs(main)
        shutil.copy2(source, os.path.join(main, remote_key.FILE_NAME))
        return main

    def test_apply_restore_all_versions(self) -> None:
        for version, rule in remote_key.PATCHES.items():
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
        for version in remote_key.PATCHES:
            with self.subTest(version=version):
                main = self._copy_version(version)
                self.assertTrue(remote_key.apply_patch(main)["ok"])
                second = remote_key.apply_patch(main)
                self.assertTrue(second["ok"])
                self.assertTrue(second.get("already"))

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
