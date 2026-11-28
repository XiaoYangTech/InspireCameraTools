#!/usr/bin/env python3
"""本地校验 .github/workflows/release.yml 与发布链契约（不联网、不构建、不发布）。

用法：
    python build/ci/check_release_workflow.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github" / "workflows" / "release.yml"
NOTES = ROOT / "RELEASE_NOTES.md"
REQUIREMENTS = ROOT / "requirements-py38.txt"
BUILD_PY38 = ROOT / "InspireCameraTools" / "build" / "build_py38.py"
BUILD_INSTALLER = ROOT / "build" / "build_installer.py"
INSTALLER_NSI = ROOT / "build" / "installer.nsi"

failures: list[str] = []
warnings: list[str] = []


def check(ok: bool, message: str, detail: str = "") -> None:
    if ok:
        print(f"[PASS] {message}")
    else:
        failures.append(f"{message} {detail}".strip())
        print(f"[FAIL] {message} {detail}".strip())


def main() -> int:
    check(WORKFLOW.is_file(), ".github/workflows/release.yml 存在")
    check(NOTES.is_file(), "RELEASE_NOTES.md 存在（Release 正文唯一来源）")
    check(REQUIREMENTS.is_file(), "requirements-py38.txt 存在")
    check(BUILD_PY38.is_file(), "InspireCameraTools/build/build_py38.py 存在")
    check(BUILD_INSTALLER.is_file(), "build/build_installer.py 存在")
    check(INSTALLER_NSI.is_file(), "build/installer.nsi 存在")

    if not WORKFLOW.is_file():
        return 1
    text = WORKFLOW.read_text(encoding="utf-8")
    # YAML 1.1 解析器会把裸 on 识别成 True；这里只用文本/正则做契约校验，避免依赖 YAML 库。
    check(bool(re.search(r"^on:\s*$", text, re.M)), "workflow 声明 on 触发器")
    check("push:" in text and "tags:" in text and "'v*'" in text, "push tag v* 触发")
    check("workflow_dispatch:" in text, "支持 workflow_dispatch 手动重跑")
    check("permissions:" in text and "contents: write" in text, "声明 contents: write 以发布 Release")
    check("runs-on: windows-latest" in text, "在 windows-latest 构建 Windows x64")
    check("python-version: '3.8.10'" in text and "architecture: 'x64'" in text,
          "使用 Python 3.8.10 x64")
    check("requirements-py38.txt" in text, "安装 requirements-py38.txt")
    check("pyinstaller==5.13.2" in text, "固定 PyInstaller 5.13.2")
    check("build_py38.py" in text, "调用 build_py38.py")
    check("py38_dist/InspireCameraTools" in text, "构建输出到 build/py38_dist")
    check("choco install nsis" in text, "choco 安装 NSIS")
    check("build_installer.py --source InspireCameraTools/build/py38_dist/InspireCameraTools" in text,
          "用 build_installer.py --source 生成安装包")
    check("Invoke-WebRequest" not in text and "curl" not in text.lower(),
          "不依赖额外下载步骤")
    check("RELEASE_NOTES.md" in text, "Release 正文读取 RELEASE_NOTES.md")
    check("RELEASE_NOTES_v" not in text, "不保留分版本正文回退")
    check("action-gh-release" in text and "tag_name:" in text and "files: release/*Setup*.exe" in text,
          "上传 release/*Setup*.exe 到 tag Release")
    check("generate_release_notes: false" in text, "不自动生成额外正文")
    check("InspireCameraTools-$ver-Setup.exe" in text, "产物规范化命名为 InspireCameraTools-<ver>-Setup.exe")
    check("win7" not in text.lower() and "win10" not in text.lower(),
          "workflow 不区分 Win7/Win10 构建")
    check("${{ steps.tag.outputs.tag }}" in text, "版本/tag 由 Resolve tag 步骤统一解析")

    # 安装器与版本契约
    installer = INSTALLER_NSI.read_text(encoding="utf-8", errors="ignore")
    check("RequestExecutionLevel admin" in installer, "installer.nsi 请求管理员权限")
    check("$PROGRAMFILES64" in installer, "installer.nsi 安装到 Program Files")
    check("InspireWorks" in installer, "installer.nsi 使用英文安装目录")
    check('OutFile "${OUT_FILE}"' in installer, "installer.nsi 支持 OUT_FILE 覆盖")
    check("!define OUT_FILE" in installer and "InspireCameraTools-${APP_VERSION}-Setup.exe" in installer,
          "installer.nsi 默认产物为 InspireCameraTools-<ver>-Setup.exe")

    version_file = (ROOT / "InspireCameraTools" / "core" / "settings.py").read_text(encoding="utf-8")
    check('APP_VERSION = "1.0.0"' in version_file, "应用版本为 1.0.0")
    main_file = (ROOT / "InspireCameraTools" / "main.py").read_text(encoding="utf-8")
    check('APP_VERSION = "1.0.0"' in main_file, "入口版本为 1.0.0")
    installer_py = BUILD_INSTALLER.read_text(encoding="utf-8")
    check('VERSION = "1.0.0"' in installer_py, "build_installer.py VERSION 为 1.0.0")

    if warnings:
        print("\n警告：")
        for warning in warnings:
            print("  - " + warning)
    print()
    if failures:
        print(f"结论：FAIL（{len(failures)} 项失败，{len(warnings)} 项警告）")
        for failure in failures:
            print("  - " + failure)
        return 1
    print(f"结论：PASS（0 失败，{len(warnings)} 项警告）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
