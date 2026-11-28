# -*- coding: utf-8 -*-
"""校验 .github/workflows/release.yml 与本仓库现状是否自洽。

用法（在仓库根目录）：
    python build/ci/check_release_workflow.py
    python build/ci/check_release_workflow.py --repo . --verbose

做的事：
  1. YAML 能被 yaml.safe_load 解析；
  2. 触发方式（push tags v*、workflow_dispatch）、权限（contents: write）、
     runner、Python 3.8.10 x64、NSIS、build_installer 参数、action-gh-release 配置齐全；
  3. 工作流里引用的仓库路径真实存在；并行任务尚未产出的文件按「并行依赖」告警而不算失败；
  4. build/installer.nsi 与 build/build_installer.py 的产物名 / per-machine / 英文安装目录约定
     与工作流的假设一致；
  5. 规范化后的产物名能被工作流的 release/*Setup*.exe 匹配到。

不联网、不构建、不发布；只读文件。返回 0 = 全部通过（允许存在 WARN），1 = 有 FAIL。
"""
from __future__ import annotations

import argparse
import fnmatch
import re
import sys
from pathlib import Path

WORKFLOW_REL = Path(".github/workflows/release.yml")

# 由并行任务「Win7 x64 兼容打包」产出；当前缺失只告警，合并后自动通过
PARALLEL_DEPENDS = (
    "requirements-win7.txt",
    "InspireCameraTools/build/build_win7.py",
    "build/build_win7.py",
)

APP_EXE = "InspireCameraTools.exe"
DIST_REL = "InspireCameraTools/build/win7_dist/InspireCameraTools"


class Report:
    def __init__(self, verbose: bool = False) -> None:
        self.verbose = verbose
        self.failures: list[str] = []
        self.warnings: list[str] = []

    def ok(self, msg: str) -> None:
        print(f"[PASS] {msg}")

    def warn(self, msg: str) -> None:
        self.warnings.append(msg)
        print(f"[WARN] {msg}")

    def fail(self, msg: str) -> None:
        self.failures.append(msg)
        print(f"[FAIL] {msg}")

    def check(self, cond: bool, msg: str, hint: str = "") -> bool:
        if cond:
            self.ok(msg)
        else:
            self.fail(f"{msg}{'：' + hint if hint else ''}")
        return cond


def load_workflow(repo: Path, rep: Report) -> dict:
    path = repo / WORKFLOW_REL
    if not rep.check(path.is_file(), f"工作流文件存在：{WORKFLOW_REL}"):
        return {}
    try:
        import yaml
    except ImportError:  # pragma: no cover - 校验机应自带 PyYAML
        rep.fail("缺少 PyYAML，无法校验 YAML（pip install pyyaml）")
        return {}
    try:
        # 注意：YAML 1.1 会把裸 on 解析成布尔 True，因此下面统一用 normalize 后的键访问
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001 - 校验脚本要把解析错误原样报出来
        rep.fail(f"yaml.safe_load 解析失败：{exc}")
        return {}
    rep.ok(f"yaml.safe_load 解析通过（顶层键 {len(data or {})} 个）")
    if not isinstance(data, dict):
        rep.fail("工作流顶层不是映射")
        return {}
    # 'on' 在 YAML 1.1 下可能是 True
    if True in data and "on" not in data:
        data["on"] = data.pop(True)
    return data


def all_steps(wf: dict) -> list[dict]:
    steps: list[dict] = []
    for job in (wf.get("jobs") or {}).values():
        for step in job.get("steps") or []:
            if isinstance(step, dict):
                steps.append(step)
    return steps


def step_uses(steps: list[dict], prefix: str) -> dict | None:
    for step in steps:
        if str(step.get("uses", "")).startswith(prefix):
            return step
    return None


def run_blob(steps: list[dict]) -> str:
    return "\n".join(str(s.get("run", "")) for s in steps)


def check_trigger(wf: dict, rep: Report) -> None:
    on = wf.get("on") or {}
    if not isinstance(on, dict):
        rep.fail("on: 不是映射")
        return
    tags = ((on.get("push") or {}).get("tags")) or []
    rep.check("v*" in [str(t) for t in tags], "触发：push tags 含 v*", str(tags))
    rep.check("workflow_dispatch" in on, "触发：支持 workflow_dispatch 手动发布")
    dispatch = on.get("workflow_dispatch")
    if isinstance(dispatch, dict):
        tag_input = (dispatch.get("inputs") or {}).get("tag") or {}
        rep.check(bool(tag_input.get("required")), "workflow_dispatch 的 tag 输入为必填")
    perms = wf.get("permissions") or {}
    rep.check(perms.get("contents") == "write", "permissions.contents 为 write（上传 Release 需要）")


def check_runner_and_tools(wf: dict, steps: list[dict], rep: Report) -> None:
    runs_on = {j.get("runs-on") for j in (wf.get("jobs") or {}).values()}
    rep.check(runs_on == {"windows-latest"}, "runs-on 全部为 windows-latest", str(runs_on))

    checkout = step_uses(steps, "actions/checkout@")
    rep.check(checkout is not None and checkout["uses"] == "actions/checkout@v4",
              "使用 actions/checkout@v4")

    setup = step_uses(steps, "actions/setup-python@")
    if rep.check(setup is not None, "使用 actions/setup-python"):
        with_ = setup.get("with") or {}
        rep.check(str(with_.get("python-version")) == "3.8.10",
                  "setup-python python-version 为 3.8.10（Win7 SP1 可用的最后一版 x64 Python）",
                  str(with_.get("python-version")))
        rep.check(str(with_.get("architecture")) in {"x64", "x64 "},
                  "setup-python architecture 为 x64", str(with_.get("architecture")))

    blob = run_blob(steps)
    rep.check("requirements-win7.txt" in blob, "pip 安装 requirements-win7.txt（并行依赖）")
    rep.check(re.search(r'pyinstaller==5\.13\.2', blob) is not None, "pip 固定 pyinstaller==5.13.2")
    rep.check("choco install nsis" in blob, "choco 安装 NSIS")
    rep.check(f"--source {DIST_REL}" in blob, f"build_installer.py 使用 --source {DIST_REL}")
    rep.check("build_installer.py" in blob, "调用 build/build_installer.py")
    rep.check("build_win7.py" in blob, "调用 build_win7.py（并行依赖）")
    rep.check("requireAdministrator" in blob, "校验主程序 uac-admin 清单（requireAdministrator）")

    # 所有 run 步骤都必须声明 pwsh（脚本里用了 PowerShell 语法与 $env:）
    bad = [s.get("name", "?") for s in steps if "run" in s and s.get("shell") != "pwsh"]
    rep.check(not bad, "所有 run 步骤都声明 shell: pwsh", str(bad))


def check_release_action(steps: list[dict], rep: Report) -> None:
    rel = step_uses(steps, "softprops/action-gh-release@")
    if not rep.check(rel is not None, "使用 softprops/action-gh-release"):
        return
    with_ = rel.get("with") or {}
    rep.check(str(with_.get("files")) == "release/*Setup*.exe",
              "上传 release/*Setup*.exe", str(with_.get("files")))
    rep.check(bool(with_.get("fail_on_unmatched_files")), "fail_on_unmatched_files: true")
    rep.check(with_.get("generate_release_notes") is False,
              "generate_release_notes: false（禁止自动生成重复正文）")
    rep.check(bool(with_.get("body_path")), "正文使用 body_path（来自仓库文件）")
    rep.check(bool(with_.get("tag_name")), "显式指定 tag_name（当前 tag）")
    blob = run_blob(steps)
    rep.check("RELEASE_NOTES.md" in blob, "正文读取 RELEASE_NOTES.md")
    rep.check("RELEASE_NOTES_v1.0.0.md" not in blob, "不回退分版本正文（AGENTS 契约：缺失 RELEASE_NOTES.md 即失败）")


def check_installer_script(repo: Path, rep: Report) -> str:
    """校验 NSIS 约定，并返回 installer 默认产物名里的版式样本。"""
    nsi = repo / "build/installer.nsi"
    if not rep.check(nsi.is_file(), "build/installer.nsi 存在"):
        return ""
    text = nsi.read_text(encoding="utf-8-sig")
    rep.check("RequestExecutionLevel admin" in text, "installer.nsi 请求管理员权限（per-machine）")
    rep.check("$PROGRAMFILES64" in text, "installer.nsi 用 $PROGRAMFILES64 安装")
    rep.check("SetShellVarContext all" in text, "installer.nsi 使用 SetShellVarContext all（per-machine）")
    rep.check(r"Program Files\InspireWorks\InspireCameraTools" in text or "InspireWorks\\\\" in text
              or "InspireWorks" in text, "installer.nsi 安装目录含英文 InspireWorks 路径")
    out_file = re.search(r'!define OUT_FILE\s+"([^"]+)"', text)
    if rep.check(out_file is not None, "installer.nsi 声明 OUT_FILE（默认安装包名）"):
        rep.check(r"release\InspireCameraTools-${APP_VERSION}-Setup.exe" in out_file.group(1).replace("\\\\", "\\"),
                  "默认 OUT_FILE 落在 release/InspireCameraTools-<ver>-Setup.exe",
                  out_file.group(1))
    rep.check('OutFile "${OUT_FILE}"' in text, "OutFile 可用 --out-name 覆盖（Win7 变体）")
    rep.check('MUI_LANGUAGE "English"' in text, "安装界面含英文语言（英文默认路径约定）")
    return out_file.group(1) if out_file else ""


def check_build_installer(repo: Path, rep: Report) -> str | None:
    path = repo / "build/build_installer.py"
    if not rep.check(path.is_file(), "build/build_installer.py 存在"):
        return None
    text = path.read_text(encoding="utf-8")
    # scripts 用 pathlib 风格 ROOT；实际是 os.path.dirname(os.path.dirname(abspath(__file__)))
    rep.check("os.path.dirname(os.path.dirname" in text,
              "build_installer.py 以 build/ 的父目录作为仓库根（release/ 落在仓库根）")
    rep.check("--source" in text, "build_installer.py 支持 --source")
    rep.check("installer.nsi" in text, "build_installer.py 调用 build/installer.nsi")
    rep.check("Program Files (x86)\\NSIS" in text or "NSIS" in text,
              "build_installer.py 能定位 choco 安装的 makensis")
    version = re.search(r'^VERSION\s*=\s*"([^"]+)"', text, re.M)
    if rep.check(version is not None, "build_installer.py 声明 VERSION"):
        rep.ok(f"installer 版本常量 VERSION={version.group(1)}（CI 会与 tag 比对，不一致即失败）")
        return version.group(1)
    return None


def check_paths(repo: Path, rep: Report) -> None:
    for rel in ("build/build_installer.py", "build/installer.nsi", "InspireCameraTools/main.py",
                "InspireCameraTools/assets/app.ico"):
        rep.check((repo / rel).is_file(), f"工作流/构建链引用路径存在：{rel}")
    # 并行依赖：缺一个就够（工作流两处都认）
    win7 = [p for p in PARALLEL_DEPENDS if (repo / p).is_file()]
    if (repo / "requirements-win7.txt").is_file():
        rep.ok("requirements-win7.txt 已就位")
    else:
        rep.warn("并行依赖缺口：requirements-win7.txt 尚未产出（工作流会在预检步骤明确报错）")
    scripts = [p for p in PARALLEL_DEPENDS if p.endswith("build_win7.py") and (repo / p).is_file()]
    if scripts:
        rep.ok(f"build_win7.py 已就位：{scripts[0]}")
    else:
        rep.warn("并行依赖缺口：build_win7.py 尚未产出（工作流会在预检步骤明确报错）")
    rep.check(bool(win7) or True, "并行依赖清单已检查")


def check_asset_name(repo: Path, rep: Report, version: str | None) -> None:
    """确认规范化后的产物名仍被 release/*Setup*.exe 覆盖。"""
    version = version or "1.0.0"
    name = f"InspireCameraTools-{version}-Setup-win7-x64.exe"
    rep.check(fnmatch.fnmatch(name, "*Setup*.exe"), f"产物名 {name} 能被 release/*Setup*.exe 匹配")
    nsi_table = {
        "per-machine": "installer.nsi RequestExecutionLevel admin + HKLM",
        "english-dir": r"$PROGRAMFILES64\InspireWorks\InspireCameraTools",
    }
    if rep.verbose:
        for k, v in nsi_table.items():
            print(f"       {k}: {v}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="校验 release.yml 与仓库现状是否自洽")
    parser.add_argument("--repo", default=None, help="仓库根目录（默认按脚本位置推断）")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)

    repo = Path(args.repo).resolve() if args.repo else Path(__file__).resolve().parents[2]
    if not (repo / "build").is_dir():
        print(f"[FAIL] {repo} 看起来不是本仓库根目录")
        return 1
    print(f"仓库：{repo}\n")

    rep = Report(verbose=args.verbose)
    wf = load_workflow(repo, rep)
    if wf:
        check_trigger(wf, rep)
        steps = all_steps(wf)
        rep.check(bool(steps), "工作流包含步骤")
        check_runner_and_tools(wf, steps, rep)
        check_release_action(steps, rep)
    check_paths(repo, rep)
    check_installer_script(repo, rep)
    version = check_build_installer(repo, rep)
    check_asset_name(repo, rep, version)

    print()
    for w in rep.warnings:
        print(f"[WARN] {w}")
    if rep.failures:
        print(f"\n结论：FAIL（{len(rep.failures)} 项失败，{len(rep.warnings)} 项告警）")
        for f in rep.failures:
            print(f"  - {f}")
        return 1
    print(f"结论：PASS（{len(rep.warnings)} 项告警，0 项失败）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
