# -*- coding: utf-8 -*-
"""用 NSIS 打包安装程序（参考 ListextEditor 的 per-machine NSIS 方式）。

用法：
    python build/build_installer.py                 # 自动选择 Nuitka/PyInstaller 产物
    python build/build_installer.py --source <dir>  # 指定应用目录

默认安装目录为英文：Program Files\\InspireWorks\\InspireCameraTools
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VERSION = "1.0.0"


def find_makensis() -> str | None:
    candidates = [
        os.environ.get("MAKENSIS", ""),
        r"D:\tools\nsis\makensis.exe",
        r"C:\Program Files (x86)\NSIS\makensis.exe",
        r"C:\Program Files\NSIS\makensis.exe",
    ]
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return candidate
    return shutil.which("makensis")


def default_source() -> str:
    nuitka = os.path.join(ROOT, "InspireCameraTools", "build", "nuitka_dist", "InspireCameraTools.dist")
    pyinstaller = os.path.join(ROOT, "InspireCameraTools", "dist", "InspireCameraTools")
    if os.path.isdir(nuitka):
        return nuitka
    return pyinstaller


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="", help="要安装的应用目录（含 InspireCameraTools.exe）")
    args = parser.parse_args()

    makensis = find_makensis()
    if not makensis:
        print("[installer] 未找到 makensis.exe，请安装 NSIS 或设置 MAKENSIS 环境变量")
        return 2
    source = os.path.abspath(args.source or default_source())
    exe = os.path.join(source, "InspireCameraTools.exe")
    if not os.path.isfile(exe):
        print(f"[installer] 应用目录无效（缺少 InspireCameraTools.exe）：{source}")
        return 2
    os.makedirs(os.path.join(ROOT, "release"), exist_ok=True)
    script = os.path.join(ROOT, "build", "installer.nsi")
    cmd = [makensis, f"/DAPPVERSION={VERSION}", f"/DSOURCE_DIR={source}", script]
    print("[installer] " + " ".join(cmd))
    completed = subprocess.run(cmd, cwd=ROOT)
    if completed.returncode != 0:
        print(f"[installer] makensis 失败：{completed.returncode}")
        return completed.returncode
    out = os.path.join(ROOT, "release", f"InspireCameraTools-{VERSION}-Setup.exe")
    size = os.path.getsize(out) if os.path.isfile(out) else 0
    print(f"[installer] 完成：{out}（{size/1024/1024:.1f} MB）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
