# -*- coding: utf-8 -*-
"""用 NSIS 打包安装程序（参考 ListextEditor 的 per-machine NSIS 方式）。

用法：
    python build/build_installer.py                          # 自动选择 Nuitka/PyInstaller 产物
    python build/build_installer.py --source <dir>            # 指定应用目录
    python build/build_installer.py --source <dir> --out-name InspireCameraTools-1.0.0-Setup-win7-x64.exe
                                                              # 自定义产物文件名（Win7 变体用）
    python build/build_installer.py --source InspireCameraTools/build/win7_dist/InspireCameraTools \\
        --out-name InspireCameraTools-1.0.0-Setup-win7-x64.exe

默认安装目录为英文：Program Files\\InspireWorks\\InspireCameraTools
默认产物名保持 `release/InspireCameraTools-<版本>-Setup.exe` 不变；`--out-name` 只改文件名，
不改安装内容、安装目录与 UAC 行为。
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD_DIR = os.path.join(ROOT, "build")
RELEASE_DIR = os.path.join(ROOT, "release")
VERSION = "1.0.2"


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


def validate_out_name(name: str) -> str:
    """只允许文件名（不含目录），且必须是 .exe。"""
    cleaned = name.strip()
    if not cleaned:
        return ""
    if os.path.basename(cleaned) != cleaned or "/" in cleaned or "\\" in cleaned:
        raise SystemExit(f"[installer] --out-name 只能是文件名，不能带目录：{name}")
    if not cleaned.lower().endswith(".exe"):
        raise SystemExit(f"[installer] --out-name 必须以 .exe 结尾：{name}")
    return cleaned


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default="", help="要安装的应用目录（含 InspireCameraTools.exe）")
    parser.add_argument(
        "--out-name",
        default="",
        help="自定义产物文件名（仅文件名，如 InspireCameraTools-1.0.0-Setup-win7-x64.exe）；"
        "省略时保持默认 InspireCameraTools-<版本>-Setup.exe",
    )
    parser.add_argument("--version", default=VERSION, help=f"安装包版本号（默认 {VERSION}）")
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

    out_name = validate_out_name(args.out_name)
    os.makedirs(RELEASE_DIR, exist_ok=True)
    script = os.path.join(BUILD_DIR, "installer.nsi")
    cmd = [makensis, f"/DAPPVERSION={args.version}", f"/DSOURCE_DIR={source}"]
    if out_name:
        # installer.nsi 的 OutFile 默认是 `..\\release\\InspireCameraTools-<版本>-Setup.exe`；
        # 这里用相对 build/ 的路径覆盖，避免命令行里出现空格/中文绝对路径。
        rel_out = os.path.join("..", "release", out_name)
        cmd.append(f"/DOUT_FILE={rel_out}")
        out = os.path.join(RELEASE_DIR, out_name)
    else:
        out = os.path.join(RELEASE_DIR, f"InspireCameraTools-{args.version}-Setup.exe")
    cmd.append(script)

    print("[installer] " + " ".join(cmd))
    completed = subprocess.run(cmd, cwd=ROOT)
    if completed.returncode != 0:
        print(f"[installer] makensis 失败：{completed.returncode}")
        return completed.returncode
    if not os.path.isfile(out):
        print(f"[installer] makensis 已结束但未找到产物：{out}")
        return 3
    size = os.path.getsize(out)
    print(f"[installer] 完成：{out}（{size / 1024 / 1024:.1f} MB）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
