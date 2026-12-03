"""Windows x64 发布打包脚本（Python 3.8.10 x64 + PyInstaller 5.13.2，one-folder）。

与 ``build/build.py`` 的区别：
  - 必须用 **Python 3.8.10 x64** 运行（Windows x64 发布链固定解释器）；
  - 固定使用 **PyInstaller 5.13.2**（兼容 Python 3.8 的固定版本）；
  - 产物输出到 ``build/py38_dist/InspireCameraTools/``，不覆盖现代链的 ``dist/``；
  - 单目录（one-folder）模式，自带运行时，目标机不需要装 Python。

用法（在 ``InspireCameraTools/`` 下）::

    D:\\tools\\python38\\python.exe build\\build_py38.py

参数（与 build.py 对齐）::

    --console          保留控制台窗口（默认 --windowed）
    --clean            打包前清理 build 缓存（默认启用）
    --no-verify        跳过打包后的产物自检
    --allow-any-python 跳过「必须 Python 3.8」的检查（仅排障用，产物不保证在非 3.8 环境可运行）

产物：``build/py38_dist/InspireCameraTools/InspireCameraTools.exe``

注意：``core/rules`` 与 ``app`` 下的页面模块是动态导入的，必须用
``--collect-submodules`` 收集，否则运行时会「补丁引擎未就绪 / 页面加载失败」。

UCRT：Windows 7/8.1 不自带 Universal CRT。打包完成后脚本会把构建机
``System32\\ucrtbase.dll`` 与 ``api-ms-win-crt-*.dll`` 复制进产物目录，
否则旧版 Windows 启动会报 ``0xc000007b``（校验见 ``packaging/py38/verify_py38_build.py``）。
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Windows CI/控制台的默认代码页可能不是 UTF-8，中文日志会直接抛 UnicodeEncodeError
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        pass

APP_DIR = Path(__file__).resolve().parent.parent
APP_NAME = "InspireCameraTools"
ENTRY = APP_DIR / "main.py"
ICON = APP_DIR / "assets" / "app.ico"
DIST_DIR = APP_DIR / "build" / "py38_dist"
BUILD_DIR = APP_DIR / "build" / "_pyinstaller_py38"
# spec 与中间产物一起放进 workpath：避免覆盖仓库里被跟踪的 build/InspireCameraTools.spec
SPEC_DIR = BUILD_DIR

TARGET_PYTHON = (3, 8)
PINNED_PYINSTALLER = "5.13.2"
#: 旧版 Windows 需要的 Universal CRT（构建机 System32 随包分发）
UCRT_STUB_PREFIX = "api-ms-win-crt-"
UCRT_MIN_STUBS = 10


def python_report() -> tuple[bool, str]:
    """返回 (是否满足 Python 3.8 x64, 人类可读的描述)。"""
    bits = 64 if sys.maxsize > 2**32 else 32
    detail = f"Python {sys.version.split()[0]} ({bits} 位) {sys.executable}"
    ok = sys.version_info[:2] == TARGET_PYTHON and bits == 64
    return ok, detail


def ensure_assets() -> None:
    """图标资源缺失时用 Pillow 脚本重新生成。"""
    logo = APP_DIR / "assets" / "icons" / "logo.png"
    if ICON.is_file() and logo.is_file():
        return
    print("[py38] 图标资源缺失，正在生成 assets/…")
    script = APP_DIR / "assets" / "gen_assets.py"
    subprocess.run([sys.executable, str(script)], check=True, cwd=str(APP_DIR))


def ensure_trigger_helper() -> None:
    """确保一键相机的拍照触发助手（UIA）已编译且可随包分发。

    助手源码在 ``assets/bin/EasiCameraTrigger.cs`` / ``EasiCameraRemotingProxy.cs``，
    正常随仓库提供已编译的 exe+dll；若缺失则用系统自带 csc 现场编译。
    """
    bin_dir = APP_DIR / "assets" / "bin"
    exe = bin_dir / "EasiCameraTrigger.exe"
    dll = bin_dir / "EasiCameraRemotingProxy.dll"
    if exe.is_file() and dll.is_file():
        return
    print("[py38] 拍照触发助手缺失，正在用系统 csc 编译…")
    sys.path.insert(0, str(APP_DIR))
    try:
        from core import capture_trigger

        capture_trigger._compile_to(bin_dir)  # noqa: SLF001 - 构建脚本复用同一编译逻辑
    except Exception as exc:  # noqa: BLE001
        raise SystemExit(f"[py38] 拍照触发助手编译失败：{exc}") from exc


def check_pyinstaller() -> bool:
    try:
        import PyInstaller
    except ImportError:
        return False
    version = getattr(PyInstaller, "__version__", "?")
    if version != PINNED_PYINSTALLER:
        print(f"[py38] 警告：当前 PyInstaller 为 {version}，发布链约定为 {PINNED_PYINSTALLER}")
    return True


def print_install_hint() -> None:
    print("=" * 70)
    print("未检测到 PyInstaller，无法打包。请先安装发布链依赖（只需一次）：")
    print()
    print(f'    "{sys.executable}" -m pip install -r requirements-py38.txt')
    print()
    print("如使用代理：")
    print(f'    set https_proxy=http://127.0.0.1:7897 && "{sys.executable}" -m pip install -r requirements-py38.txt')
    print("=" * 70)


def build(console: bool = False) -> int:
    if not ENTRY.is_file():
        print(f"[py38] 找不到入口文件：{ENTRY}")
        return 2
    ensure_assets()
    ensure_trigger_helper()

    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--name",
        APP_NAME,
        "--icon",
        str(ICON),
        "--distpath",
        str(DIST_DIR),
        "--workpath",
        str(BUILD_DIR),
        "--specpath",
        str(SPEC_DIR),
        # 资源文件（图标、ico、拍照触发助手 exe/dll）
        "--add-data",
        f"{APP_DIR / 'assets'}{os.pathsep}assets",
        # 动态导入的模块：页面与规则包必须显式收集
        "--collect-submodules",
        "app",
        "--collect-submodules",
        "core",
        "--collect-submodules",
        "core.rules",
        # ttkbootstrap 部分主题/资源为动态加载
        "--collect-data",
        "ttkbootstrap",
        "--collect-submodules",
        "pystray",
        # Pillow 在 Tk 场景下的隐藏依赖
        "--hidden-import",
        "PIL._tkinter_finder",
        # 不用的可选依赖：urllib3.contrib.pyopenssl 会因环境里装了 cryptography 而被收集
        "--exclude-module",
        "cryptography",
        "--exclude-module",
        "paramiko",
        "--exclude-module",
        "bcrypt",
        "--exclude-module",
        "OpenSSL",
        "--exclude-module",
        "zstandard",
    ]
    args.append("--console" if console else "--windowed")
    args.append("--uac-admin")  # 整个程序请求管理员权限（写 Program Files/EasiCamera 需要）
    args.append(str(ENTRY))

    print("[py38] 执行：")
    print("  " + " ".join(args))
    print()
    completed = subprocess.run(args, cwd=str(APP_DIR))
    if completed.returncode != 0:
        print(f"[py38] 打包失败，退出码 {completed.returncode}")
        return completed.returncode

    exe = DIST_DIR / APP_NAME / f"{APP_NAME}.exe"
    if not exe.is_file():
        print(f"[py38] 打包完成但未找到产物：{exe}")
        return 3
    copy_ucrt(exe.parent)
    prune_tcl_data(exe.parent)
    size_mb = exe.stat().st_size / (1024 * 1024)
    print()
    print("=" * 70)
    print(f"打包成功：{exe}（{size_mb:.1f} MB）")
    print(f"分发方式：将 {exe.parent} 整个目录交给安装脚本/用户。")
    print("=" * 70)
    return 0


def prune_tcl_data(dist_dir: Path) -> None:
    """删除 Tcl/Tk 自带的国家/语言/时区数据（本项目不使用）。"""
    removed = 0
    for relative in ("tcl/tzdata", "tcl/msgs", "tk/msgs"):
        target = dist_dir / relative
        if target.is_dir():
            shutil.rmtree(target, ignore_errors=True)
            removed += 1
    encoding = dist_dir / "tcl" / "encoding"
    keep = {"ascii.enc", "cp1252.enc", "cp936.enc", "gb2312.enc", "gb2312-raw.enc",
            "iso8859-1.enc", "symbol.enc"}
    if encoding.is_dir():
        for item in encoding.glob("*.enc"):
            if item.name not in keep:
                try:
                    item.unlink()
                except OSError:
                    pass
    print(f"[py38] 精简 Tcl/Tk 语言/时区数据：移除 {removed} 个目录，encoding 仅保留 {len(keep)} 个")


def _ucrt_redist_dirs() -> list[Path]:
    """候选 UCRT 本地部署目录（Windows SDK Redist 或 KB 解包副本）。"""
    dirs: list[Path] = []
    explicit = os.environ.get("UCRT_REDIST_DIR", "").strip()
    if explicit:
        dirs.append(Path(os.path.expandvars(explicit)))
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")):
        if not base:
            continue
        kits = Path(base) / "Windows Kits" / "10" / "Redist"
        dirs.append(kits / "ucrt" / "DLLs" / "x64")
        try:
            for child in sorted(kits.iterdir()):
                dirs.append(child / "ucrt" / "DLLs" / "x64")
        except OSError:
            pass
    return dirs


def copy_ucrt(dist_dir: Path) -> int:
    """把 UCRT（ucrtbase.dll + api-ms-win-crt-*.dll）复制进产物目录。

    Windows 7/8.1 不自带 Universal CRT；PyInstaller 又会主动排除这些 DLL，
    因此必须从 Windows SDK Redist（``Windows Kits\\10\\Redist\\ucrt\\DLLs\\x64``）
    或 ``UCRT_REDIST_DIR`` 指向的解包目录复制，否则旧版 Windows 启动报 0xc000007b。
    """
    source_dir = next((path for path in _ucrt_redist_dirs() if (path / "ucrtbase.dll").is_file()), None)
    if source_dir is None:
        system32 = Path(os.environ.get("WINDIR", r"C:\Windows")) / "System32"
        fallback = system32 / "ucrtbase.dll"
        if fallback.is_file():
            target = dist_dir / fallback.name
            if not target.is_file():
                shutil.copy2(fallback, target)
            print("[py38] 警告：未找到 UCRT Redist，只有 System32\\ucrtbase.dll；")
            print("        Windows 7/8.1 仍会缺 api-ms-win-crt-*.dll，请安装 Windows SDK 或设置 UCRT_REDIST_DIR")
        else:
            print("[py38] 警告：未找到可用的 UCRT 来源，旧版 Windows 可能无法启动")
        return 0

    sources = [source_dir / "ucrtbase.dll"]
    sources.extend(sorted(source_dir.glob("api-ms-win-crt-*.dll")))
    copied = 0
    for source in sources:
        target = dist_dir / source.name
        if target.is_file():
            continue
        try:
            shutil.copy2(source, target)
            copied += 1
        except OSError as exc:
            print(f"[py38] 复制 UCRT 失败：{source} -> {target}（{exc}）")
    stubs = len(list(dist_dir.glob("api-ms-win-crt-*.dll")))
    print(f"[py38] UCRT 随包：{source_dir} -> ucrtbase.dll + {stubs} 个 api-ms-win-crt-*.dll（新增 {copied} 个）")
    if stubs < UCRT_MIN_STUBS:
        print("[py38] 警告：api-ms-win-crt-*.dll 少于 10 个，旧版 Windows 可能缺少 CRT 转发")
    return copied


def verify(exe: Path | None = None) -> int:
    """对打包产物做最小自检：--version / --self-check / --smoke-test。"""
    exe = exe or (DIST_DIR / APP_NAME / f"{APP_NAME}.exe")
    if not exe.is_file():
        print(f"[verify] 未找到打包产物：{exe}")
        return 3
    print(f"[verify] 启动 {exe} --version …")
    completed = subprocess.run([str(exe), "--version"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    print(f"[verify] 退出码 {completed.returncode}，输出：{(completed.stdout or '').strip()}")
    if completed.returncode != 0:
        return 1
    print(f"[verify] 启动 {exe} --self-check（资源/主题/补丁规则/HID）…")
    completed = subprocess.run([str(exe), "--self-check"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
    output = (completed.stdout or "").strip()
    print(f"[verify] 退出码 {completed.returncode}")
    for line in output.splitlines()[-40:]:
        print("  " + line)
    if completed.returncode != 0:
        print("[verify] 自检失败，请检查上面的 FAIL 项")
        return 1
    print(f"[verify] 启动 {exe} --smoke-test（约 5 秒）…")
    completed = subprocess.run([str(exe), "--smoke-test"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
    print(f"[verify] 退出码 {completed.returncode}，输出：{(completed.stdout or '').strip()[:500]}")
    if completed.returncode != 0:
        return 1
    print("[verify] 打包产物自检通过")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="亿方展台管家 PyInstaller 打包脚本（Windows x64 发布链）")
    parser.add_argument("--console", action="store_true", help="保留控制台窗口（调试用）")
    parser.add_argument("--no-verify", action="store_true", help="跳过打包产物自检")
    parser.add_argument("--allow-any-python", action="store_true", help="跳过「必须 Python 3.8 x64」的检查（仅排障）")
    args = parser.parse_args(argv)

    if sys.platform != "win32":
        print("[py38] 本打包脚本仅支持 Windows。")
        return 2

    ok, detail = python_report()
    if not ok and not args.allow_any_python:
        print("[py38] 解释器不满足 Windows x64 发布链要求：")
        print(f"        当前：{detail}")
        print("        要求：Python 3.8.10 (64 位)，建议 D:\\tools\\python38\\python.exe")
        print("        如只做排障，可加 --allow-any-python（产物不保证在非 3.8 环境可运行）")
        return 2

    if not check_pyinstaller():
        print_install_hint()
        return 1
    code = build(console=args.console)
    if code != 0:
        return code
    if not args.no_verify:
        return verify()
    return 0


if __name__ == "__main__":
    sys.exit(main())
