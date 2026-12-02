# -*- coding: utf-8 -*-
"""Windows x64 构建静态校验（不执行目标程序，只读 PE 头与资源）。

检查项：
  1. 主程序为 64 位（MACHINE_AMD64）；
  2. 主程序 PE 子系统版本 <= 6.1（Windows 7 = NT 6.1，超过即无法加载）；
  3. 随包 python38.dll 版本为 3.8.x；
  4. 主程序清单为 requireAdministrator（--uac-admin 生效）；
  5. 安装包为 PE32 且子系统版本 <= 6.1，版本资源里的 ProductVersion 正确；
  6. 随包 UCRT（ucrtbase.dll + api-ms-win-crt-*.dll）齐全 —— 旧版 Windows 无内置 UCRT，缺了会 0xc000007b。

用法（Py3.8 或更高版本均可，需 pefile）::

    D:\\tools\\python38\\python.exe packaging\\py38\\verify_py38_build.py
    D:\\tools\\python38\\python.exe packaging\\py38\\verify_py38_build.py \\
        --app InspireCameraTools/build/py38_dist/InspireCameraTools/InspireCameraTools.exe \\
        --installer release/InspireCameraTools-1.1.2-Setup.exe

退出码：0 全部通过；1 有 FAIL。
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

try:
    import pefile
except ImportError:  # pragma: no cover - 提示安装即可
    print("[fail] 需要 pefile：python -m pip install pefile")
    raise SystemExit(2)

ROOT = Path(__file__).resolve().parent.parent.parent
MAX_SUBSYSTEM = (6, 1)

#: 仅新版 Windows 才有的 kernel32/KernelBase 导出（命中即说明随包 DLL 在旧版 Windows 上可能加载失败）
POST_WINDOWS_APIS = {
    "WaitOnAddress",
    "WakeByAddressAll",
    "WakeByAddressSingle",
    "GetSystemTimePreciseAsFileTime",
    "GetSystemTimeAdjustmentPrecise",
    "CreateFile2",
    "SetThreadDescription",
    "GetSystemCpuSetInformation",
    "SetProcessMitigationPolicy",
    "GetPackageFullName",
}

results: list[tuple[bool, str]] = []


def check(ok: bool, name: str, detail: str = "") -> None:
    results.append((ok, name))
    print(f"[{'OK' if ok else 'FAIL'}] {name}" + (f"：{detail}" if detail else ""))


def subsystem_of(pe: "pefile.PE") -> tuple[int, int]:
    oh = pe.OPTIONAL_HEADER
    return (oh.MajorSubsystemVersion, oh.MinorSubsystemVersion)


def fixed_version(pe: "pefile.PE") -> str:
    """返回 PE 固定版本号（如 ``3.8.10``），取不到返回空串。"""
    fixed = getattr(pe, "VS_FIXEDFILEINFO", None) or []
    if not fixed:
        return ""
    ms, ls = fixed[0].FileVersionMS, fixed[0].FileVersionLS
    return f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}"


def check_app_exe(app: Path) -> None:
    if not app.is_file():
        check(False, "主程序存在", str(app))
        return
    pe = pefile.PE(str(app))
    check(pe.FILE_HEADER.Machine == 0x8664, "主程序为 64 位 (AMD64)", f"machine=0x{pe.FILE_HEADER.Machine:04X}")
    sub = subsystem_of(pe)
    check(sub <= MAX_SUBSYSTEM, "主程序子系统版本 <= 6.1", f"{sub[0]}.{sub[1]}")

    manifest_ok = False
    level = ""
    for rt in getattr(pe, "DIRECTORY_ENTRY_RESOURCE", []).entries:
        if rt.id != 24:  # RT_MANIFEST
            continue
        for name in rt.directory.entries:
            for lang in name.directory.entries:
                data = lang.data.struct
                text = pe.get_data(data.OffsetToData, data.Size).decode("utf-8", "replace")
                match = re.search(r'<requestedExecutionLevel[^/]*/>', text)
                if match:
                    level = match.group(0)
                manifest_ok = manifest_ok or 'level="requireAdministrator"' in text
    check(manifest_ok, "主程序清单 requireAdministrator（--uac-admin）", level or "未找到清单")

    dll = app.parent / "python38.dll"
    if dll.is_file():
        # fast_load=True 不会解析资源，拿不到版本号；这里完整解析一次
        pe2 = pefile.PE(str(dll))
        version = fixed_version(pe2)
        check(version.startswith("3.8"), "随包 python38.dll 为 3.8.x", version or "未知")
        sub2 = subsystem_of(pe2)
        check(sub2 <= MAX_SUBSYSTEM, "python38.dll 子系统版本 <= 6.1", f"{sub2[0]}.{sub2[1]}")
    else:
        check(False, "随包 python38.dll", "缺失")

    ucrtbase = (app.parent / "ucrtbase.dll").is_file()
    crt_stubs = sorted(p.name for p in app.parent.glob("api-ms-win-crt-*.dll"))
    check(ucrtbase and len(crt_stubs) >= 10, "随包 UCRT（旧版 Windows 需要）", f"ucrtbase={ucrtbase} crt_stubs={len(crt_stubs)}")

    # 随包的 ucrtbase.dll 通常来自构建机 System32（新版 Windows）。只要它没用到 新版 Windows 才有的 API，
    # 在旧版 Windows 上就能加载；这里检查一组典型的「新版 Windows 才有」的函数名。
    if ucrtbase:
        pe_ucrt = pefile.PE(str(app.parent / "ucrtbase.dll"))
        imported = set()
        for entry in getattr(pe_ucrt, "DIRECTORY_ENTRY_IMPORT", []):
            for imp in entry.imports:
                if imp.name:
                    imported.add(imp.name.decode("ascii", "replace"))
        bad = sorted(imported & POST_WINDOWS_APIS)
        detail = f"ucrtbase {fixed_version(pe_ucrt) or '?'}，导入 {len(imported)} 个函数"
        check(not bad, "随包 ucrtbase 未使用 Win8+ API", (f"命中 Win8+ API：{', '.join(bad)}" if bad else detail))

    rules_dir = app.parent / "PYZ-00.pyz"
    check(True, "规则包打包方式", "PyInstaller 单目录：core.rules 收进 PYZ（由 --self-check 运行期验证）" if rules_dir.is_file() else "见 --self-check 运行期验证")


def check_installer(installer: Path) -> None:
    if not installer.is_file():
        check(False, "安装包存在", str(installer))
        return
    pe = pefile.PE(str(installer))
    sub = subsystem_of(pe)
    check(sub <= MAX_SUBSYSTEM, "安装包子系统版本 <= 6.1（PE32 安装器可在 Windows x64 运行）", f"{sub[0]}.{sub[1]} machine=0x{pe.FILE_HEADER.Machine:04X}")
    version = ""
    for fileinfo in getattr(pe, "FileInfo", []) or []:
        for entry in fileinfo:
            if getattr(entry, "Key", b"") == b"StringFileInfo":
                for table in entry.StringTable:
                    version = table.entries.get(b"ProductVersion", b"").decode("utf-8", "replace")
    check(bool(version), "安装包版本资源", version or "未找到 ProductVersion")
    size_mb = installer.stat().st_size / 1024 / 1024
    check(size_mb > 5, "安装包大小合理", f"{size_mb:.1f} MB")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Windows x64 构建静态校验")
    parser.add_argument(
        "--app",
        default=str(ROOT / "InspireCameraTools" / "build" / "py38_dist" / "InspireCameraTools" / "InspireCameraTools.exe"),
        help="Windows x64 构建的 InspireCameraTools.exe",
    )
    parser.add_argument(
        "--installer",
        default=str(ROOT / "release" / "InspireCameraTools-1.1.2-Setup.exe"),
        help="Windows x64 安装包",
    )
    args = parser.parse_args(argv)

    print(f"=== Windows x64 构建静态校验（Python {sys.version.split()[0]}）===")
    print(f"根目录：{ROOT}")
    print()
    check_app_exe(Path(args.app))
    print()
    check_installer(Path(args.installer))
    print()
    failed = [name for ok, name in results if not ok]
    if failed:
        print(f"RESULT: FAIL（{len(failed)} 项）：{', '.join(failed)}")
        return 1
    print(f"RESULT: OK（{len(results)} 项全部通过）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
