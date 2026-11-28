# Win7 SP1 x64 兼容打包链

本目录记录「亿方展台管家（InspireCameraTools）1.0.0」的 **Windows 7 SP1 x64** 构建链：
解释器、依赖钉版、打包脚本、验证结果与已知风险。

- 解释器：**Python 3.8.10 (64-bit, MSC v.1928)** —— python.org 最后一批支持 Win7 的 x64 发行版
- 打包器：**PyInstaller 5.13.2** —— 最后一个 bootloader 仍支持 Win7 的版本（6.x 起只保证 Win8+）
- 安装器：**NSIS 3.10**（`build/installer.nsi`，per-machine + `RequestExecutionLevel admin`）
- 产物：`release/InspireCameraTools-1.0.0-Setup-win7-x64.exe`

---

## 1. 安装 Python 3.8.10 x64

```bat
mkdir D:\tools
curl -L -o D:\tools\python-3.8.10-amd64.exe ^
  https://www.python.org/ftp/python/3.8.10/python-3.8.10-amd64.exe
:: 直连太慢时走代理：curl -x http://127.0.0.1:7897 -L -o ...
:: SHA-256（官方安装包）：7628244cb53408b50639d2c1287c659f4e29d3dfdb9084b11aed5870c0c6a48a

:: 静默安装到 D:\tools\python38（per-machine，需管理员）
D:\tools\python-3.8.10-amd64.exe /quiet InstallAllUsers=1 TargetDir=D:\tools\python38 ^
  Include_pip=1 Include_test=0 Include_doc=0 Include_launcher=0 Include_tcltk=1 Include_tools=1 ^
  PrependPath=0 Shortcuts=0 AssociateFiles=0
```

验证（必须看到 `64 bit (AMD64)`）：

```bat
D:\tools\python38\python.exe -c "import sys,struct;print(sys.version);print(struct.calcsize('P')*8)"
:: 3.8.10 (tags/v3.8.10:3d8993a, May  3 2021, 11:48:03) [MSC v.1928 64 bit (AMD64)]
:: 64
```

> 该安装包预置 `pip 21.1.1`，先升到 3.8 能吃到的最后一个大版本，避免解析现代元数据报错：
>
> ```bat
> D:\tools\python38\python.exe -m pip install --upgrade "pip==24.3.1"
> ```

## 2. 安装依赖

```bat
D:\tools\python38\python.exe -m pip install -r requirements-win7.txt
```

`requirements-win7.txt` 的内容与选型理由：

| 包 | 版本 | 说明 |
| --- | --- | --- |
| ttkbootstrap | 1.10.1 | 仍支持 Py3.8 的稳定线；`bootstrap-light` 主题由 `app/theme.py` 动态注册，1.10 也能用 |
| requests | 2.31.0 | Py3.7+ 通吃，避免 uchardet/新 urllib3 约束 |
| Pillow | 9.5.0 | 提供 `cp38-win_amd64` 轮子（免编译） |
| pyinstaller | 5.13.2 | Win7 兼容的最后一个版本 |

`pyinstaller-hooks-contrib` 由 pip 按 Py3.8 自动解析（本机解析到 `2026.10`，与 5.13.2 配合正常）。
本机实测的完整版本快照见 [`pip-freeze-win7.txt`](pip-freeze-win7.txt)。

> 注意：`requirements-win7.txt` 带 **UTF-8 BOM**。中文 Windows 上 pip 用 GBK 读 requirements 文件，
> 不带 BOM 会直接 `UnicodeDecodeError`；带 BOM 后 pip 走 `utf-8-sig`，本地与 CI 都不会踩坑。

## 3. 安装 NSIS

`build/build_installer.py` 依次查找：`%MAKENSIS%`、`D:\tools\nsis\makensis.exe`、
`C:\Program Files (x86)\NSIS\makensis.exe`、`C:\Program Files\NSIS\makensis.exe`、`PATH`。

本机用的是 **NSIS 3.10 便携版**（免安装，解压即可）：

```bat
curl -L -o D:\tools\nsis-3.10.zip ^
  https://downloads.sourceforge.net/project/nsis/NSIS%203/3.10/nsis-3.10.zip
:: 解压后目录名 nsis-3.10 → 重命名为 D:\tools\nsis，使 makensis.exe 落在默认搜索路径
D:\tools\nsis\makensis.exe /VERSION
:: v3.10
```

安装包由 NSIS 生成，32 位 PE、子系统 4.0，可在 Win7 x64 上正常安装（与是否 64 位无关）。

## 4. Py3.8 兼容性审计

```bat
cd InspireCameraTools
D:\tools\python38\python.exe -m compileall main.py core app tests
```

`compileall` 只是一半：`from __future__ import annotations` 会让 3.9+/3.10+ 的**注解**在 3.8 上也没问题，
但**运行期真的会求值的地方**照样会炸。所以除了 `compileall`，还要逐个 import：

```bat
D:\tools\python38\python.exe -c "import importlib;[importlib.import_module(m) for m in ('app.app_window','app.download_page','core.downloader','core.patch_engine','core.rules')]"
```

本次审计发现的唯一真问题（已修复，行为不变）：

```python
# InspireCameraTools/core/downloader.py（原）
ProgressCallback = Callable[[int, int | None, float], None]   # 模块级类型别名 → 导入即求值 → Py3.8 TypeError
# 修复后
ProgressCallback = Callable[[int, Optional[int], float], None]  # from typing import Callable, Optional
```

其余部分（`list[str]` / `Path | None` 等）都在注解位置，已有 `from __future__ import annotations` 兜住；
未发现 `str.removeprefix` / `removesuffix`、`match` 语句、`dict | dict`、`graphlib`、`zoneinfo`、
`functools.cache`、`dataclass(slots=)` 等 3.9+/3.10+ 用法。

### 审计结果（Py3.8.10 x64 实测）

| 检查 | 命令 | 结果 |
| --- | --- | --- |
| 语法 | `python -m compileall main.py core app tests` | OK（0 error） |
| 全模块 import | 见上（27 个模块含 4 个规则模块） | OK（0 failure） |
| 单元测试 | `python -m unittest discover -s tests` | **Ran 89 tests … OK** |
| 版本 | `python main.py --version` | `InspireCameraTools 1.0.0` |
| 自检 | `python main.py --self-check` | `SELF-CHECK OK：全部检查通过`（含 4 个规则版本、14 个功能项、HID 22 个接口） |
| GUI 冒烟 | `python main.py --smoke-test` | `[smoke] UI 构建完成，3 秒后自动退出…` |

## 5. 构建（one-folder）

```bat
cd InspireCameraTools
D:\tools\python38\python.exe build\build_win7.py
```

脚本行为与 `build/build.py` 对齐，只是换了目标与解释器校验：

- `--distpath InspireCameraTools/build/win7_dist`、`--workpath InspireCameraTools/build/_pyinstaller_win7`
  （spec 也落在 workpath，**不会覆盖仓库里被跟踪的 `build/InspireCameraTools.spec`**）
- `--add-data assets;assets`、`--collect-submodules app|core|core.rules`、`--collect-data ttkbootstrap`、
  `--hidden-import PIL._tkinter_finder`、`--windowed`、`--uac-admin`、`--icon assets/app.ico`
- 非 3.8.x 或非 64 位解释器直接拒绝执行（`--allow-any-python` 仅用于排障）
- 打包后自动跑 `--version` / `--self-check` / `--smoke-test`（`--no-verify` 可跳过）

产物：`InspireCameraTools/build/win7_dist/InspireCameraTools/`（~32 MB，平铺结构，无 `_internal` 子目录）。

## 6. 生成安装包

```bat
cd D:\开发\SeewoCamera
D:\tools\python38\python.exe build\build_installer.py ^
  --source InspireCameraTools/build/win7_dist/InspireCameraTools ^
  --out-name InspireCameraTools-1.0.0-Setup-win7-x64.exe
```

- `--out-name` 只改**文件名**（不含目录、必须以 `.exe` 结尾），安装内容/安装目录/UAC 行为不变；
  省略时保持默认 `release/InspireCameraTools-<版本>-Setup.exe`，不会覆盖既有产物。
- 实现方式：`build_installer.py` 传 `/DOUT_FILE=..\release\<名字>`，`build/installer.nsi` 用
  `!ifndef OUT_FILE` 提供默认值。

最终产物：

```
release/InspireCameraTools-1.0.0-Setup-win7-x64.exe   10.3 MB
  SHA-256 2b2c14c4364c14be16a0e0c1d6deb5ecba126f6c0f4fc741484f355d08c02b77

InspireCameraTools/build/win7_dist/InspireCameraTools/InspireCameraTools.exe
  SHA-256 366077f0745012ccf458f9261aea2d5a1d1cc2cda8a17ec6f4dfecd8c720755d
```

## 7. 静态兼容性校验

```bat
D:\tools\python38\python.exe packaging\win7\verify_win7_build.py
```

实测 `RESULT: OK（11 项全部通过）`：

| 检查项 | 结果 |
| --- | --- |
| 主程序 64 位 | `machine=0x8664` |
| 主程序子系统版本 ≤ 6.1（Win7 = NT 6.1） | `5.2` |
| UAC 清单 | `requestedExecutionLevel level="requireAdministrator"` |
| 随包 `python38.dll` | `3.8.10150`（= 3.8.10），子系统 `6.0` |
| 随包 UCRT | `ucrtbase.dll` + 13 个 `api-ms-win-crt-*.dll` |
| 随包 `ucrtbase.dll` 是否用到 Win8+ API | 否（版本 `10.0.26100`，导入 143 个函数，无 `WaitOnAddress` / `GetSystemTimePreciseAsFileTime` 等） |
| 安装包 | PE32、子系统 `4.0`、`ProductVersion=1.0.0`、10.3 MB |

随包 DLL 还有 `tcl86t.dll` / `tk86t.dll`（6.0）、`libcrypto-1_1.dll` / `libssl-1_1.dll`（OpenSSL 1.1.1，6.0），
都在 Win7 的 API 面内。

## 8. Win7 注意事项

1. **UCRT**：Win7 没有内置 Universal C Runtime。PyInstaller 已把 `ucrtbase.dll` 与
   `api-ms-win-crt-*.dll` 一起打进 `win7_dist`，因此**不需要**用户另装 KB2999226；
   但若有人手工删掉这些 DLL，启动会 `0xc000007b`。
2. **VC 运行库**：`VCRUNTIME140.dll` 已随包（Py3.8 的二进制只依赖它，不需要 `VCRUNTIME140_1.dll`），
   目标机不必装 VC++ 2015-2022 可再发行包。
3. **WebView2 / Edge**：不需要。界面是 Tk（ttkbootstrap），无 WebView。
4. **UAC**：主程序带 `requireAdministrator`（写 `Program Files` 与 `EasiCamera` 目录需要）。
   Win7 上每次启动都会有一次 UAC 确认，这是预期行为；安装包本身也要求管理员。
5. **开机自启**：管理员模式下走计划任务 `InspireCameraTools_AutoStart`
   （`schtasks /SC ONLOGON /RL HIGHEST`），Win7 支持该参数组合；非管理员模式回退 `HKCU\...\Run`
   （登录时会弹 UAC，属已知限制）。
6. **HID**：`hid.dll` / `setupapi.dll` 在 Win7 上行为一致；展台未连接时程序优雅降级。
7. **TLS**：`requests` 走 OpenSSL 1.1.1（随包）。Win7 的根证书库较旧，若目标机缺少新根证书，
   下载页可能报证书错误——程序已有"降级不校验证书"的重试路径并提示用户。
8. **Python 3.8 已 EOL（2024-10）**：本链是"为了 Win7"而固定，不带安全更新；
   非 Win7 目标应走 Nuitka 现代链（`build/build_nuitka.py`）。
9. **长路径 / ACP**：Win7 无 UTF-8 代码页选项。安装目录保持英文
   `C:\Program Files\InspireWorks\InspireCameraTools`，用户数据在 `%APPDATA%\InspireCameraTools`。

## 9. 已知风险与未验证项

- **未在真实 Win7 SP1 x64 机器上跑过**。目前的结论来自：PE 头（子系统 / 机器类型）、
  随包运行库（UCRT / VCRT / OpenSSL 1.1）、PyInstaller 5.13.2 bootloader 的 Win7 支持声明，
  以及在 **Windows 11 x64** 上对**冻结产物**跑通的 `--version` / `--self-check` / `--smoke-test`。
  发布前建议在一台干净 Win7 SP1 x64（无 KB2999226、无 VC++ 运行库）上做一次安装+启动实测。
- 打包用的 `ucrtbase.dll` 取自构建机 `System32`（版本 `10.0.26100`，Win11 24H2），这是 PyInstaller
  5.x 的标准做法（`_win_includes` 强制收集）。已实测它的 143 个导入函数里**没有** Win8+ 才有的
  `WaitOnAddress` / `GetSystemTimePreciseAsFileTime` 等，Win7 能解析全部导入；但 Windows 会优先用
  系统已装的 UCRT，因此极老或打过奇怪补丁的机器仍可能出现加载问题——真遇到时，把
  `InspireCameraTools/build/win7_dist/InspireCameraTools/` 里的 `ucrtbase.dll` 与 `api-ms-win-*.dll`
  换成 KB2999226 里的同名文件，再跑一次第 6 节生成安装包即可。
- Win7 上 `schtasks /RL HIGHEST` 必须由管理员创建（本程序满足）；普通用户手动执行会失败。
- 未做：代码签名（Win7 会弹"未知发布者"SmartScreen/UAC 黄色提示，属预期）。
- 本轮没有实际静默安装 `Setup-win7-x64.exe` 到本机（避免污染 `Program Files` 与注册表，影响并行任务），
  NSIS 脚本参数（`/DAPPVERSION`、`/DSOURCE_DIR`、`/DOUT_FILE`、`File /r`）经 makensis 编译与体积比对确认。

## 10. 相关文件

| 路径 | 作用 |
| --- | --- |
| `requirements-win7.txt` | Py3.8 依赖钉版（UTF-8 BOM） |
| `InspireCameraTools/build/build_win7.py` | Win7 链打包脚本（one-folder） |
| `build/build_installer.py` | NSIS 调用脚本（新增可选 `--out-name`） |
| `build/installer.nsi` | NSIS 脚本（`OUT_FILE` 可由外部覆盖，默认值不变） |
| `packaging/win7/verify_win7_build.py` | PE 头 / 清单 / 运行库静态校验 |
| `packaging/win7/pip-freeze-win7.txt` | 本次构建的实际依赖快照 |
