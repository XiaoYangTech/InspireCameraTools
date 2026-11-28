<p align="center">
  <img src="InspireCameraTools/assets/icons/logo.png" width="128" alt="亿方展台管家 Logo">
</p>

<h1 align="center">亿方展台管家</h1>

<p align="center">
  <a href="https://github.com/XiaoYangTech/InspireCameraTools">GitHub</a> ·
  <a href="https://cnb.cool/InspireWorks/InspireCameraTools">CNB</a> ·
  <a href="https://github.com/XiaoYangTech/InspireCameraTools/releases">Releases</a>
</p>

<p align="center">希沃视频展台（EasiCamera）辅助工具箱：一键补丁 · 状态调试 · 历史版本下载 · 破坏自动更新 · 一键相机。</p>

---

## 简介

亿方展台管家（InspireCameraTools）是一款面向 **希沃视频展台（EasiCamera）** 的 Windows 桌面工具，用 Python + ttkbootstrap 写成。它不重写展台软件，只做两件事：**把官方软件挡住的用法放开**，以及**把展台硬件用起来**。

- **一键补丁**：对 `EasiCamera.UI.dll`、`EasiCamera.Business.dll`、`EasiCamera.Util.dll` 等文件做**字节级等长 IL 补丁**，覆盖 **4 个官方版本**（2.0.10.3816 / 2.0.10.4087 / 2.0.10.4229 / 2.1.0.4419）、**8 类功能**、**14 个版本-功能组合**、共 **16 处补丁点**；打前逐字节校验原字节，打后可一键恢复，应用前自动备份。
- **状态调试**：纯 ctypes 直接读写展台 HID（`hid.dll` / SetupAPI），灯控、触摸指示灯、MCU 版本、原始帧与按键日志、心跳应答。
- **历史版本下载**：从希沃软件包接口拉取 Windows 全量历史版本，支持搜索与断点续传，想退回旧版随时退。
- **破坏自动更新**：检测并阻断展台软件自动升级覆盖补丁（更新器、计划任务、服务、缓存），可一键还原。
- **一键相机**：把展台机身的**补光灯实体键**映射成**拍照键**，一键一拍。

当前版本 **v1.0.0**（开发代号「恢复高考」），以 **GPL-3.0** 开源。

## 先看这 7 个问题

这些都是真实用出来的坑。每条都按「痛点 → 本软件怎么做 → 入口页面」写清楚。

### 1. 海光智慧黑板配第三方展台，客服让用 4229，可新版没锁画面、一写批注就卡

- **痛点**：非希沃整机（海光平台）上装第三方展台，官方客服给的建议是退回 2.0.10.4229；但新版加入了国产化平台的「锁画面」逻辑，海光机型上又认不出来，结果**批注时画面不冻结，笔迹跟不上手**。
- **本软件怎么做**：两个方向各有一把钥匙 ——
  - 用 **2.1.0.4419**：打「去除兆芯/海光锁画面限制」，放开国产化平台的画面冻结限制，恢复实时画面；
  - 用 **2.0.10.4229**：打「为海光处理器加入锁画面功能」——把 `HardwareRecognizer.IsHomeMaidChip` 恒置为真，让「点画笔自动冻结画面」在海光上生效，**修复批注卡顿**。
- **入口**：一键补丁 → 勾选对应功能 → 应用。

### 2. 想体验新版视频展台，但新版不允许用第三方展台

- **痛点**：2.1.0.4419 起对非希沃展台做了拦截，插上第三方 USB 摄像头/采集卡会被挡在门外。
- **本软件怎么做**：打「去除新版本不允许使用第三方展台的限制」，普通 USB 摄像头、第三方展台也能正常出画面。
- **入口**：一键补丁 → 去除新版本不允许使用第三方展台的限制（仅 2.1.0.4419）。

### 3. 第三方展台竟然能扫试卷、扫作业？

- **痛点**：老版本把「扫描/文档」入口和希沃自家展台绑死，第三方展台只能看画面，扫不了。
- **本软件怎么做**：打「去除第三方展台不能用扫描的限制」，强制显示扫描 / 文档 / 拍试卷相关按钮，普通展台也能拍卷子。
- **入口**：一键补丁 → 去除第三方展台不能用扫描的限制（2.0.10.3816 / 2.0.10.4087 / 2.1.0.4419）。

### 4. 新版不好用，想退回旧版本

- **痛点**：官网只挂最新版，旧安装包遍寻不着。
- **本软件怎么做**：「历史版本下载」页直接对接希沃软件包接口，列出 **50 个 Windows 历史版本**（版本号 / 大小 / 发布时间），支持搜索、双击下载、断点续传，下载的仍是官方直链安装包。
- **入口**：历史版本下载。

### 5. 登录按钮、英文批改、OCR 都是鸡肋

- **痛点**：工具栏上的「登录/头像」点了没用，「英文批改」「OCR/智能识别」既用不上又容易误点，还占地方。
- **本软件怎么做**：按需逐个摘掉 —— 去除登录按钮、去除英文批改、去除 OCR（智能识别），互不牵连，勾哪个去哪个。
- **入口**：一键补丁 → 去除登录按钮 / 去除英文批改 / 去除 OCR（各版本支持情况见下表）。

### 6. 部分展台的 AI 键按了没反应，还老误触

- **痛点**：机身 AI 键在部分机型上既唤不出 AI，又会在讲课时被误碰打断。
- **本软件怎么做**：打「禁用展台 AI 按键」——在 `CommonHidComponent.DataProcess` 收到 AI 键（HID cmd 13）时直接返回，不再触发 AI 识别/AI 菜单。
- **入口**：一键补丁 → 禁用展台 AI 按键（2.0.10.4087 / 2.0.10.4229）。

### 7. 展台「展台灯」实体键鸡肋，单人拍照太麻烦

- **痛点**：机身那颗补光灯键平时几乎不用；想拍照却得回到电脑前点按钮，一个人根本忙不过来。
- **本软件怎么做**：**一键相机**把补光灯键变成拍照键 —— 监听 HID 帧识别灯键，然后**优先走 EasiCamera 进程内 `.NET Remoting` 发送机身拍照键 `Key5`**（`RemotingNotifyCamera` → `HandleCameraHidMessage` → `ECCommands.CaptureImage`，与 Guardian 转发机身按键同一条代码路径，不依赖窗口焦点）。这条通道有个启动 25 秒后失效的门控，程序会给 `EasiCamera.Communication.dll` 打 **1 字节补丁**解除；未启用/未重启时自动回退 Windows UI Automation 点击「拍照」按钮。
- **入口**：一键相机（含「机身拍照键模拟（推荐）」启用/修复/恢复与「检测拍照按钮」诊断）。

## 界面截图

<p align="center">
  <img src="docs/screenshots/home.png" alt="主页"><br>
  主页：展台连接、机型、EasiCamera 版本、补丁状态一屏看完，下方 6 个功能入口
</p>

<p align="center">
  <img src="docs/screenshots/patch.png" alt="一键补丁"><br>
  一键补丁：自动识别版本 → 按版本勾选功能（不支持的置灰）→ 应用 / 恢复备份
</p>

<p align="center">
  <img src="docs/screenshots/hid.png" alt="状态调试"><br>
  状态调试：HID 设备枚举、补光灯多档亮度、触摸指示灯、MCU 版本与原始帧监听
</p>

<p align="center">
  <img src="docs/screenshots/download.png" alt="历史版本下载"><br>
  历史版本下载：官方接口拉取的 Windows 版本列表，支持搜索与断点续传
</p>

<p align="center">
  <img src="docs/screenshots/autoupdate.png" alt="破坏自动更新"><br>
  破坏自动更新：更新器 / 计划任务 / 服务 / 缓存一键检测与阻断，可还原
</p>

<p align="center">
  <img src="docs/screenshots/camera.png" alt="一键相机"><br>
  一键相机：机身补光灯键 → 模拟机身拍照键（IPC 优先，UIA 回退）
</p>

<p align="center">
  <img src="docs/screenshots/settings.png" alt="设置与关于"><br>
  设置与关于：安装目录、数据与日志目录、亿方智云（更新与公告）、版本与许可证
</p>

> 截图取自 v1.0.0 源码运行界面（无展台硬件，故设备相关项显示「未连接」）。

## 功能特性

- **一键补丁（字节级 IL）**：4 个官方版本、8 类功能、14 个版本-功能组合、16 处补丁点；优先等长替换（不改方法体长度、不动 PE 布局），打前逐字节校验、打后校验哈希，失败整体回滚。
- **自动备份与恢复**：应用前备份到 `<Main>\..\_InspirePatchBackup\<时间戳>\`，界面一键恢复最新备份；应用前检测 `EasiCamera.exe` / `EasiCameraGuardian.exe` 是否在运行。
- **不靠哈希白名单的启发式定位**：机身拍照键补丁用 `dotnet_meta` 解析 .NET 元数据定位 `_needNotify` 字段，再按 IL 字节模式在 `TimerOnTick` 里找 `ldc.i4.0`；任意版本只要结构匹配即可识别，四个已知版本仅作回归样例（已用 ILSpy 反编译 + .NET 反射运行时验证：原版 `_needNotify=False`，补丁版 `True`）。
- **状态调试（HID）**：28 条机型 / VID-PID 白名单（SC01–SC31、F 系列、视熙兜底）；开关补光灯（25/50/70 三档）、触摸灯开/关/闪、查 MCU 版本、原始帧日志、物理按键事件、心跳自动应答；按键/帧监听以只读方式打开，不占用设备（灯控才向展台控制口发命令）。
- **历史版本下载**：对接希沃软件包接口，Windows 版本按发布时间倒序，支持搜索、断点续传、下载进度与打开目录。
- **破坏自动更新**：检测更新器文件、专属计划任务、服务、更新缓存、防火墙与 hosts；执行时只重命名本产品更新器 + 清理专属缓存 + 禁用专属任务/服务（不触碰共享 `EasiUpdate` 服务与主程序），可还原。
- **一键相机**：机身补光灯键 → 拍照；800ms 防抖；支持后台模式与开机自启；提供补丁状态、修复、恢复原版与诊断。
- **亿方智云（更新与公告）**：匿名上报（`client_ping`）、启动弹窗公告（`popup`，支持今日不再显示）、手动检查更新（`app_info`，只提示打开下载页，不自动下载安装）；全部请求失败静默降级。
- **权限与自启**：主程序整体请求管理员权限（UAC 一次）；管理员模式下开机自启用「登录时运行、最高权限」的计划任务（不弹 UAC），旧 HKCU Run 自启自动清理。
- **高 DPI 与降级**：Per-Monitor v2 感知 + `tk scaling`，100% 缩放默认 1200×800（最小 1000×680）；无展台 / 未装 EasiCamera / 断网时优雅降级，不崩溃。

## 一键补丁：支持的版本与功能矩阵

| 功能（feature id） | 2.0.10.3816 | 2.0.10.4087 | 2.0.10.4229 | 2.1.0.4419 |
| --- | :-: | :-: | :-: | :-: |
| 去除新版本不允许使用第三方展台的限制 `no_third_party_block` | — | — | — | ✓ |
| 去除第三方展台不能用扫描的限制 `force_scan` | ✓ | ✓ | — | ✓ |
| 去除登录按钮 `hide_login` | — | ✓ | — | ✓ |
| 去除兆芯/海光锁画面限制 `disable_freeze` | — | — | — | ✓ |
| 为海光处理器加入锁画面功能（修复批注卡顿） `enable_hygon_freeze` | — | — | ✓ | — |
| 去除英文批改 `remove_english` | ✓ | ✓ | — | — |
| 去除 OCR（智能识别） `remove_ocr` | — | ✓ | ✓ | — |
| 禁用展台 AI 按键 `disable_ai_key` | — | ✓ | ✓ | — |

> `—` = 该版本静态分析确认不存在对应入口/逻辑（界面上置灰并显示原因），不是「未实现」。

## 项目结构

```
SeewoCamera/
├── InspireCameraTools/          # 桌面应用
│   ├── main.py                  # 入口（DPI 感知、主题、--version/--self-check/--smoke-test/--background）
│   ├── app/                     # 7 个页面：主页/一键补丁/状态调试/历史版本下载/破坏自动更新/一键相机/设置关于
│   ├── core/                    # patch_engine、features、rules/v2_*.py、autoupdate、hid、downloader、startup、cli
│   ├── assets/                  # 图标与运行时资源（含 app.ico、remoting 助手）
│   ├── tests/                   # unittest 自测
│   └── build/                   # build.py / build_nuitka.py（Win7 发布链另含 build_win7.py）
├── build/                       # 安装包：build_installer.py + installer.nsi
├── docs/screenshots/            # README 界面截图（v1.0.0）
├── analysis/                    # 各版本逆向证据与可用性矩阵（4087 / 3816 / 4229_4419 / capture-trigger）
└── .github/workflows/           # tag 触发的云端构建（release.yml）
```

## 下载安装

前往 Releases 页面下载 Windows x64 安装包：

- [GitHub Releases](https://github.com/XiaoYangTech/InspireCameraTools/releases)
- [CNB Releases](https://cnb.cool/InspireWorks/InspireCameraTools/-/releases)（国内镜像，同步更新）

| 安装包 | 说明 |
| --- | --- |
| `InspireCameraTools-1.0.0-Setup.exe` | NSIS 安装包；**per-machine 安装**，需要管理员权限（一次 UAC）；默认安装目录 `C:\Program Files\InspireWorks\InspireCameraTools`，安装时可更改 |
| `InspireCameraTools-1.0.0-Setup-win7-x64.exe` | 打 `v*` tag 后由云端构建产出并规范化命名的安装包（Python 3.8.10 x64 + PyInstaller 5.13.2 链，Windows 7 SP1 x64 起可运行）；未经云端构建的 Release 可能只提供上面那个默认包，见「构建与发布」 |

安装包附带桌面与开始菜单快捷方式、标准卸载信息；静默安装：`Setup.exe /S /D=C:\path`（静默模式不创建快捷方式）。

**Windows 7 用户注意**：Win7 SP1 x64 请使用 `win7-x64` 变体（现代 Python 打出的包在 Win7 上无法启动）；其他系统用默认安装包即可。

### 权限与 Program Files 说明

- 主程序清单声明 `requireAdministrator`：直接改 Program Files 下的 EasiCamera、写计划任务/服务都需要它，因此**启动即一次 UAC**。
- 配置与日志**不写安装目录**：`%APPDATA%\InspireCameraTools\config.json`、`%APPDATA%\InspireCameraTools\logs\app.log`，下载默认落在 `%USERPROFILE%\Downloads\InspireCameraTools`；安装目录只读即可运行。
- 开机自启：管理员模式用计划任务（`schtasks /SC ONLOGON /RL HIGHEST`），登录时不弹 UAC；非管理员模式（源码运行）才回退 HKCU `Run`。
- 卸载：走「应用和功能」标准卸载项；卸载**不删除** `%APPDATA%\InspireCameraTools` 下的配置与日志，需要清理请手动删除。

## 从源码运行

```bat
:: 依赖：ttkbootstrap、requests、pillow（见 InspireCameraTools/requirements.txt）
pip install -r InspireCameraTools\requirements.txt

cd InspireCameraTools
python main.py
```

开发/自动化参数：`--version`、`--self-check`（环境自检）、`--smoke-test`（构建 UI 后 3 秒退出）、`--background`（后台模式，开机自启用）。

## 构建与发布

### 现代环境（Nuitka 推荐，非 Win7 目标）

```bat
python InspireCameraTools\build\build_nuitka.py
:: 产物：InspireCameraTools\build\nuitka_dist\InspireCameraTools.dist\
```

备选 PyInstaller one-folder：`python InspireCameraTools\build\build.py` → `InspireCameraTools\dist\InspireCameraTools\`。

### Windows 7 SP1 x64 兼容链（对外发布用）

对外发布的安装包走 **Python 3.8.10 x64 + PyInstaller 5.13.2**（Win7 能用的最后一版 x64 Python）：

```bat
python InspireCameraTools\build\build_win7.py
:: 产物：InspireCameraTools\build\win7_dist\InspireCameraTools\

python build\build_installer.py --source InspireCameraTools\build\win7_dist\InspireCameraTools ^
  --out-name InspireCameraTools-1.0.0-Setup-win7-x64.exe
:: 产物：release\InspireCameraTools-1.0.0-Setup-win7-x64.exe
```

Win7 兼容链的依赖清单与脚本为 `requirements-win7.txt`、`InspireCameraTools\build\build_win7.py`，说明见 `packaging\win7\README.md`（属于 v1.0.0 发布链的一部分，源码保持 3.8 语法兼容）；已用 Python 3.8.10 x64 + PyInstaller 5.13.2 实测构建、自检与 NSIS 打包通过；云构建同样走这条链。

### NSIS 安装包（两条链共用）

安装 NSIS 3.x 后执行 `python build\build_installer.py`，脚本自动挑选 Nuitka/PyInstaller 产物（也可 `--source` 指定），默认输出 `release\InspireCameraTools-1.0.0-Setup.exe`。安装包约定：`RequestExecutionLevel admin`、`$PROGRAMFILES64` 安装、`InstallDirRegKey HKLM` 记忆安装位置、允许更改安装目录。

### tag 触发云端构建

`.github/workflows/release.yml` 在推送 `v*` 标签（或 Actions 手动填入 tag）时触发，在 `windows-latest` 上：

1. `actions/setup-python` 装 Python 3.8.10 x64（并断言版本/架构）；
2. `pip install -r requirements-win7.txt` + `pyinstaller==5.13.2`；
3. 运行 `build_win7.py` 打 one-folder 分发版（校验主程序声明 `requireAdministrator`）；
4. `choco install nsis` 后 `python build/build_installer.py --source InspireCameraTools/build/win7_dist/InspireCameraTools`；
5. 校验安装包版本与 tag 一致，规范化命名为 `InspireCameraTools-<x.y.z>-Setup-win7-x64.exe`；
6. 用 `softprops/action-gh-release` 上传 `release/*Setup*.exe`，**Release 正文取自根目录 `RELEASE_NOTES.md`**（不自动生成正文）。

本仓库没有 `.cnb.yml` 流水线约定，CNB 侧仅作镜像，不额外配置构建。

## 验证

```bat
:: 补丁引擎单元测试
cd InspireCameraTools && python -m unittest discover -s tests

:: 全部版本规则合法性（原字节可定位、补丁字节等长）
python -m core.cli validate --json

:: 版本识别 / 试运行 / 应用 / 恢复（请先复制 Main 副本再打补丁）
python -m core.cli detect --main <Main目录> --json
python -m core.cli plan   --main <Main副本> --features remove_ocr
python -m core.cli apply  --main <Main副本> --features remove_ocr
python -m core.cli restore --main <Main副本> --backup <备份目录>

:: 界面冒烟
python main.py --smoke-test
python main.py --self-check
```

各版本的字节证据、原/补丁字节与可用性矩阵见 `analysis/`（`4087/`、`3816/`、`4229_4419/`、`capture-trigger/`）。

## 亿方智云（InspireWorksCloud）

应用接入亿方智云的免费运营接口（`slug=ict`，Base URL `https://api.yfyw.top/apps/ict/api.php`）：

- **匿名上报** `client_ping`：仅随机设备标识（`ict_` 开头）+ 系统描述 + 计算机名，启动后一次、之后每 8 分钟一次，不含账号与个人信息，可在设置页关闭。
- **启动公告** `popup`：文本/链接公告，支持「今日不再显示」。
- **手动检查更新** `app_info`：比对最新版本后提示打开下载页，**不做自动下载/安装**，可跳过指定版本。

所有云请求异常均静默降级，不影响本地功能。

## 已知限制

- 全部补丁为**静态分析 + 字节/IL 反编译验证**，开发环境无展台硬件，界面效果、第三方展台扫描成像等以真机为准。
- 官方升级/重装会覆盖已打补丁的 DLL 并恢复更新器文件，需要重跑补丁与「破坏自动更新」；部分升级方式（修复安装、手动双击新版安装包）无法彻底阻止。
- 历史版本下载依赖官方公开接口的签名直链，链接过期时以官方渠道为准。
- 「状态调试」「一键相机」需要实际展台 HID 设备；机身键模拟需先启用通信模块补丁并重启 EasiCamera，未启用时回退 UI 自动化（窗口状态变化时可能不稳定）。
- 补丁规则只对规则模块中登记的版本有效；官方发新版本后需要新增规则模块并重新定位偏移。

## 许可证与免责声明

本项目以 [GPL-3.0](LICENSE) 开源。

- 本项目与希沃（Seewo / CVTE）**无关**，未获官方授权，仅供个人学习、兼容性研究与互操作使用。
- 仓库**不包含**希沃 EasiCamera 的安装包与程序文件，只提供字节级修改规则；这些文件的版权归希沃（CVTE）所有。
- 「一键补丁」会修改第三方软件文件，存在导致程序异常的风险：请先备份安装目录/原始安装包，自行承担使用后果。
- 「破坏自动更新」「一键相机」会改变软件原有行为，请在了解后果的前提下使用，并遵守软件许可协议与当地法律法规。
- 历史版本下载仅展示官方公开接口提供的链接，安装包版权归原厂商所有。
- 使用本工具造成的一切直接或间接损失，作者不承担任何责任。

## 致谢

- 打包方式（per-machine NSIS + 英文安装目录 + 标准卸载项）参考同门项目 [ListextEditor](https://github.com/XiaoYangTech/ListextEditor)。
- 云端构建与 tag 发布流程参考 [AnyThingDraw](https://github.com/XiaoYangTech/AnyThingDraw) 的 Actions 做法。
- 感谢早期 HID 灯光协议、登录/第三方展台限制等静态分析工作（本地 `seewo-easicamera-analysis/` 工作目录），本项目在其基础上补齐 2.0.10.4087 / 2.0.10.3816 的逆向、补丁引擎、桌面应用与自动更新阻断模块。
