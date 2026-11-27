# -*- coding: utf-8 -*-
"""Nuitka standalone 构建脚本（Windows）。

用法： python build/build_nuitka.py
输出： build/nuitka_dist/InspireCameraTools.dist/InspireCameraTools.exe
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "build", "nuitka_dist")
APP_NAME = "InspireCameraTools"
VERSION = "1.0.0"


def _ensure_assets() -> None:
    """复用 PyInstaller 构建脚本里的资源/助手编译逻辑（缺失时用系统 csc 编译）。"""
    script = os.path.join(ROOT, "build", "build.py")
    spec = importlib.util.spec_from_file_location("build_common", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.ensure_assets()
    module.ensure_trigger_helper()


def main() -> int:
    os.chdir(ROOT)
    os.makedirs(OUT, exist_ok=True)
    _ensure_assets()
    cmd = [
        sys.executable, "-m", "nuitka",
        "--standalone",
        "--assume-yes-for-downloads",
        "--enable-plugin=tk-inter",
        "--windows-console-mode=disable",
        "--windows-icon-from-ico=assets/app.ico",
        f"--include-data-dir=assets=assets",
        "--include-package=core",
        "--include-package=app",
        "--include-package=core.rules",
        "--include-package-data=ttkbootstrap",
        "--company-name=InspireWorks",
        "--product-name=亿方展台管家",
        f"--file-version={VERSION}.0",
        f"--product-version={VERSION}.0",
        f"--output-dir={OUT}",
        f"--output-filename={APP_NAME}.exe",
        "main.py",
    ]
    print("[nuitka] " + " ".join(cmd))
    completed = subprocess.run(cmd, cwd=ROOT)
    if completed.returncode != 0:
        print(f"[nuitka] 构建失败：退出码 {completed.returncode}")
        return completed.returncode
    # Nuitka 以脚本名生成 main.dist，这里统一改名为 InspireCameraTools.dist
    generated = os.path.join(OUT, "main.dist")
    target = os.path.join(OUT, f"{APP_NAME}.dist")
    if os.path.isdir(generated):
        if os.path.isdir(target):
            shutil.rmtree(target, ignore_errors=True)
        os.replace(generated, target)
    print("[nuitka] 完成：" + os.path.join(target, f"{APP_NAME}.exe"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
