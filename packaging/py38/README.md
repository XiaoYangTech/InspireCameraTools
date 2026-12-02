# Windows x64 发布打包链（Python 3.8.10 x64）

本目录记录「亿方展台管家（InspireCameraTools）1.0.1」官方 **Windows x64 安装包**的构建链：
解释器、依赖钉版、打包脚本、验证方式与发布命令。

- 解释器：**Python 3.8.10 (64-bit, MSC v.1928)**
- 打包器：**PyInstaller 5.13.2**（固定版本，兼容 Python 3.8）
- 安装器：**NSIS 3.11**（`build/installer.nsi`，per-machine + `RequestExecutionLevel admin`）
- 产物：`release/InspireCameraTools-1.0.1-Setup.exe`（Windows x64）

## 1. 安装 Python 3.8.10 x64

```bat
mkdir D:\tools
curl -x http://127.0.0.1:7897 -L -o D:\tools\python-3.8.10-amd64.exe ^
  https://www.python.org/ftp/python/3.8.10/python-3.8.10-amd64.exe

D:\tools\python-3.8.10-amd64.exe /quiet InstallAllUsers=1 TargetDir=D:\tools\python38 ^
  Include_pip=1 Include_test=0 Include_doc=0 Include_launcher=0 Include_tcltk=1 Include_tools=1 ^
  PrependPath=0 Shortcuts=0 AssociateFiles=0
```

验证：

```bat
D:\tools\python38\python.exe -c "import sys,struct;print(sys.version);print(struct.calcsize('P')*8)"
:: 3.8.10 ... [MSC v.1928 64 bit (AMD64)]
:: 64
```

## 2. 安装依赖

```bat
D:\tools\python38\python.exe -m pip install -r requirements-py38.txt
```

`requirements-py38.txt` 带 UTF-8 BOM；解释器、依赖版本与实际快照见
[`pip-freeze-py38.txt`](pip-freeze-py38.txt)。

## 3. 构建 one-folder 分发版

```bat
cd InspireCameraTools
D:\tools\python38\python.exe build\build_py38.py
```

脚本会拒绝非 Python 3.8 x64 解释器；产物输出到 `build/py38_dist/InspireCameraTools/`，
自动带 `assets/`、`core.rules`、`--uac-admin --windowed`，并执行 `--version/--self-check/--smoke-test` 自检。

## 4. 生成安装包

```bat
python build\build_installer.py --source InspireCameraTools\build\py38_dist\InspireCameraTools
```

产物：`release/InspireCameraTools-1.0.1-Setup.exe`（默认名；允许 `--out-name` 覆盖）。
安装目录、per-machine/UAC、快捷方式与卸载项由 `build/installer.nsi` 固定。

`build_py38.py` 打包完成后会把 UCRT（`ucrtbase.dll` + `api-ms-win-crt-*.dll`）复制进产物目录：
Windows 7/8.1 不自带 Universal CRT，PyInstaller 又会主动排除这些 DLL，少了它们启动会报 `0xc000007b`。
来源优先级：环境变量 `UCRT_REDIST_DIR` → `%ProgramFiles(x86)%\Windows Kits\10\Redist\ucrt\DLLs\x64`
→ 各版本 Windows SDK Redist 目录。没有 Windows SDK 的机器可先解包 Win7 的 UCRT 更新
（KB3118401 / KB2999226），把 `ucrtbase.dll` 与 `api-ms-win-crt-*.dll` 放到一个目录，
再 `set UCRT_REDIST_DIR=<该目录>` 后重新打包。

## 5. 静态校验（可选）

```bat
D:\tools\python38\python.exe packaging\py38\verify_py38_build.py
```

校验 PE 架构、子系统版本、主程序清单 `requireAdministrator`、随包 UCRT 与运行库版本等。

## 6. 发布

打 `v*` tag 后 GitHub Actions（`.github/workflows/release.yml`）会自动执行同一链路并上传安装包；
本地发布前请确认版本号四处一致，并整体覆盖 `RELEASE_NOTES.md`。
