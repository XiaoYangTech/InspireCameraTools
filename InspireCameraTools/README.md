# 亿方展台管家（InspireCameraTools）

Windows 桌面端「希沃视频展台（EasiCamera）」辅助工具箱，基于 Python + ttkbootstrap，
提供 **一键补丁、状态调试、历史版本下载、破坏自动更新、一键相机、设置与关于** 七个页面。
当前版本 **v1.1.1**，许可证 **GPL-3.0**。

> 完整的功能说明、7 个常见疑问的解答、界面截图、版本-功能矩阵与下载安装说明见仓库根 [README.md](../README.md)。
> 本项目与希沃（CVTE）无关，仅供个人学习、兼容性研究与互操作使用；使用前请阅读文末免责声明。

- GitHub：<https://github.com/XiaoYangTech/InspireCameraTools>
- CNB：<https://cnb.cool/InspireWorks/InspireCameraTools>
- 下载：<https://github.com/XiaoYangTech/InspireCameraTools/releases>（国内镜像 <https://cnb.cool/InspireWorks/InspireCameraTools/-/releases>）

---

## 运行要求

- Windows x64（源码运行）；发布安装包统一走 Python 3.8.10 x64 + PyInstaller 5.13.2，不按系统版本拆分
- 源码运行：Python 3.10+（开发验证环境 Python 3.14 **32 位**，`D:\Software\python314\python.exe`）
- 依赖（`requirements.txt`）：`ttkbootstrap==1.20.2`、`requests==2.33.0`、`pillow==12.2.0`
- 没有展台硬件也能启动，相关页面显示「未连接」并优雅降级

## 启动

```bat
:: 安装依赖（首次）
D:\Software\python314\python.exe -m pip install -r requirements.txt

:: 启动
cd InspireCameraTools
D:\Software\python314\python.exe main.py
```

自动化/自测参数：

```bat
python main.py --version           :: 版本号
python main.py --self-check        :: 环境自检（资源/主题/补丁规则/HID/自动更新模块）
python main.py --smoke-test        :: 构建 UI 后 3 秒自动退出（退出码 0）
python main.py --background        :: 后台模式（开机自启使用）
```

配置与日志：`%APPDATA%\InspireCameraTools\config.json`、`%APPDATA%\InspireCameraTools\logs\app.log`。

---

## 页面一览

| 页面 | 功能 |
|---|---|
| **主页** | 展台状态卡片（连接/机型/VID-PID/灯状态/EasiCamera 版本/补丁状态/MCU）+ 6 个功能入口 |
| **一键补丁** | 自动探测或手选 `Main` 目录 → 识别版本 → 按版本勾选功能（不可用置灰并说明原因）→ 应用 / 恢复最新备份 |
| **状态调试** | HID 枚举、补光灯（25/50/70 三档）、触摸灯开/关/闪、MCU 版本、原始帧与按键日志、心跳应答 |
| **历史版本下载** | 希沃软件包接口拉取 Windows 历史版本（50 条），搜索、双击下载、断点续传、打开目录 |
| **破坏自动更新** | 检测更新器/专属计划任务/服务/缓存/防火墙/hosts → 执行防护或还原（需管理员时明确提示） |
| **一键相机** | 展台补光灯键 → 拍照；双补丁机身拍照键模拟（IPC 优先，UIA 回退、新照片确认）、防抖、开机自启、诊断 |
| **设置与关于** | 安装目录探测/手选、数据与日志目录、DPI/系统信息、亿方智云（更新与公告）、版本与免责声明 |

### 一键补丁：支持范围

8 类功能、4 个已逆向验证的代表性版本（2.0.10.3816 / 2.0.10.4087 / 2.0.10.4229 / 2.1.0.4419；这是规则覆盖范围，不是版本白名单/黑名单），
共 14 个版本-功能组合、16 处字节级补丁点；完整的版本-功能矩阵见根 [README.md「一键补丁」](../README.md#一键补丁支持的版本与功能矩阵)。

- 规则模块：`core/rules/v2_*.py`（一版一模块，导出 `RULES`），新增版本只加模块、不改引擎接口。
- 应用前**自动备份**到 `<Main>\..\_InspirePatchBackup\<时间戳>\`，可一键恢复；应用前检测
  `EasiCamera.exe` / `EasiCameraGuardian.exe` 是否在运行。
- 字节级等长替换：打前逐字节校验原字节，打后校验哈希，失败整体回滚。
- 官方升级会覆盖补丁，升级后需重新检测并应用；配合「破坏自动更新」可延长有效期。

### 一键相机：机身拍照键模拟（IPC 优先，UIA 回退）

1. 连接希沃展台并打开 EasiCamera（进入拍照界面）；
2. 「一键相机」页 →「机身拍照键模拟（推荐）」→「启用/修复」：退出 EasiCamera 后给
   `EasiCamera.Communication.dll` 与 `EasiCamera.Business.dll` 各打 1 字节等长补丁
   （解除 `RemotingNotifyCamera` 启动 25 秒后失效的通知门控，以及 `HandleCameraHidMessage`
   在 EasiCamera 已注册 HID 时直接 return 的门控），打完重启 EasiCamera
   （自动备份，可「恢复原版通信模块」）；
3. 打开「一键相机」开关（可同时开启开机自启）；
4. 按展台机身**补光灯键**即触发拍照；日志会显示「已模拟机身拍照键 Key5」并附上
   `EasiCameraPhoto` 新照片路径，未确认到新照片时自动回退 UIA 点击「拍照」按钮。

说明：触发走 EasiCamera 进程内 `.NET Remoting`（`RemotingNotifyCamera` → `HandleCameraHidMessage` →
`ECCommands.CaptureImage`），与 Guardian 转发机身按键同一条路径，不依赖窗口焦点；同一按键 800ms 内只触发一次；
`Notify` 无论是否处理都返回 true，所以是否拍到以 `<盘符>:\EasiCameraPhoto\<日期>\` 出现新照片为准；
补丁未启用/补丁不完整/未重启/无展台/未确认到新照片时自动回退 Windows UI Automation 点击「拍照」按钮并在日志注明原因；
HID 只读监听，不占设备。

### 状态调试 / HID 协议

命令以 `AA BB CC` 开头，输出帧示例：

| 功能 | 帧 |
|---|---|
| 查询灯光状态 | `AA BB CC 02` |
| 开灯 | `AA BB CC 02 02 02 00 01 <level>`（0x19=25 / 0x32=50 / 0x46=70） |
| 关灯 | `AA BB CC 02 02 02 00 00 00` |
| 触摸灯开/关/闪 | `AA BB CC 03 02 01 00 01/00/02` |
| 查询触摸灯 | `AA BB CC 03` |
| 查询 MCU 版本 | `AA BB CC 06` |
| 心跳应答 | `AA BB CC 04 00` |

输入帧解析：`BB CC 02`（灯状态）、`BB CC 05`（机身灯按键）、`BB CC 01 <n>`（按键 1~5）、
`BB CC 04 01`（心跳，自动应答）、`BB CC 06`（MCU 版本）、`BB CC 0C`（镜头盖）等；
VID 兜底 `0x1FF7` / `0x254A`，机型识别表见 `core/hid.py::MODELS`。

---

## 打包（Windows x64 发布链）

```bat
:: 对外发布：Python 3.8.10 x64 + PyInstaller 5.13.2，产物为通用 Windows x64 安装包
D:\tools\python38\python.exe build\build_py38.py
:: 产物：build\py38_dist\InspireCameraTools\

:: 在仓库根目录生成 NSIS 安装包
cd ..
python build\build_installer.py --source InspireCameraTools\build\py38_dist\InspireCameraTools
:: 产物：release\InspireCameraTools-1.0.0-Setup.exe
```

本地开发/调试也可用 `build\build_nuitka.py` 或 `build\build.py`，但**对外 Release 只用上面的 3.8 x64 链**；
依赖清单见根 `requirements-py38.txt`，环境说明见 `packaging/py38/README.md`。

安装包约定（与根 README 一致）：per-machine（`RequestExecutionLevel admin`）、`$PROGRAMFILES64` 安装、
默认英文目录 `C:\Program Files\InspireWorks\InspireCameraTools`、允许更改安装位置、桌面/开始菜单快捷方式与标准卸载项；
静默安装 `Setup.exe /S /D=C:\path`（静默模式不创建快捷方式）。打 `v*` tag 会触发
`.github/workflows/release.yml` 云端构建并上传 `release/*Setup*.exe`。

> **权限说明**：主程序整体请求管理员权限（UAC 一次），便于直接修改 Program Files 下的 EasiCamera；
> 配置/日志仍写 `%APPDATA%`/`%LOCALAPPDATA%`；管理员模式下开机自启用最高权限计划任务（登录不弹 UAC），
> 非管理员模式回退 HKCU Run。

## 自测

```bat
python main.py --smoke-test
python -m unittest discover -s tests
python -m core.cli validate --json                  :: 全部版本规则合法性
python -m core.cli detect --main <Main目录> --json
python -m core.cli plan   --main <Main副本> --features remove_ocr
python -m core.cli apply  --main <Main副本> --features remove_ocr
python -m core.cli restore --main <Main副本> --backup <备份目录>
```

页面截图与历史自测记录见仓库 `analysis/app-shots/`、`docs/screenshots/`。

## 已知限制

- 补丁为静态分析 + 字节/IL 反编译验证，开发环境无展台硬件，真机效果（第三方展台扫描成像等）以实际使用为准。
- 补丁规则只对已登记版本有效，官方发新版本后需新增规则模块并重新定位偏移。
- 「破坏自动更新」「一键相机」的部分操作需要管理员权限，普通权限下会提示。
- 历史版本下载依赖官方公开接口，接口变更或网络受限时页面提示失败并可重试。
- 一键相机的 IPC 通道需要 Communication.dll + Business.dll 两处补丁同时生效；回退的 UI 自动化在 EasiCamera 窗口状态变化时可能不稳定，建议启用「机身拍照键模拟」并以日志中的新照片路径为准。

---

## 免责声明

1. 本工具是个人学习与研究用途的第三方辅助工具，与希沃（CVTE）官方无关，未获官方授权。
2. 「一键补丁」通过字节级修改第三方软件文件实现功能调整，存在导致程序异常的风险；请先备份原始安装包/文件，并自行承担使用风险。
3. 官方升级会覆盖补丁，升级后需要重新检测与应用；请遵守软件许可协议与当地法律法规。
4. 历史版本下载仅展示官方公开接口提供的链接，安装包版权归原厂商所有。
5. 「破坏自动更新」「一键相机」会改变软件原有行为，请在了解后果的前提下使用。
6. 使用本工具造成的一切直接或间接损失，作者不承担任何责任。

## 许可证

本应用以 **GNU General Public License v3.0（GPL-3.0）** 发布，全文见仓库根目录 [LICENSE](../LICENSE)。
希沃 EasiCamera 程序文件版权归希沃（CVTE）所有，本仓库不包含这些文件。
