# v1.0.0「恢复高考」— 亿方展台管家（InspireCameraTools）

> 1977 年冬，中断十年的高考重新开考。那不是凭空长出新东西，而是把断掉的线接回去：先让标准重新立起来，
> 后面的路才走得下去。这一版同理 —— 本项目把版本线从旧的 v1.0.1 / v1.1.0 / v1.1.1 收回，统一以 **1.0.0**
> 为基线重新出发。代号「恢复高考」取的正是这个"恢复"：恢复考试，也恢复版本号；先把地基重新钉稳，再往后走。
> 开发代号主题（中国教育发展之路）与取用规则见 [AGENTS.md](AGENTS.md)，后续版本严格排在 1977 年之后的时间线上。

> 希沃视频展台（EasiCamera）辅助工具箱：一键补丁 / 状态调试 / 历史版本下载 / 破坏自动更新 / 一键相机。
> ⚠️ 与希沃（Seewo/CVTE）无关，仅供个人学习、兼容性研究与互操作使用；补丁会修改第三方软件文件，使用前请自行备份，风险自负。
> 本版本起仓库许可证为 **GPL-3.0**。

## 本次更新

### 一键相机：模拟机身拍照键（修复"时好时坏"）
- 不再依赖 UI 自动化点击按钮：给 EasiCamera 的 `EasiCamera.Communication.dll` 打 **1 字节补丁**
  （`RemotingNotifyCamera.TimerOnTick` 中 `ldc.i4.0` → `ldc.i4.1`），解除启动 25 秒后失效的
  `_needNotify` 通知门控；
- 之后一键相机通过 EasiCamera 进程内 `.NET Remoting` 发送 `Key5`，与 Guardian 转发机身拍照键
  **走完全相同的代码路径**（`HandleCameraHidMessage` → `ECCommands.CaptureImage`），
  不依赖窗口焦点/界面状态；物理按键与注入同时到达时由 EasiCamera 自身按键冷却去重，不会双拍；
- 一键相机页新增「机身拍照键模拟（推荐）」：显示补丁状态、一键启用/修复、恢复原版（自动备份）；
  打补丁前要求完全退出 EasiCamera，打完重启生效（程序会检测是否已重启）；
- 未启用补丁/未重启/无展台时自动回退 UI 自动化，并在日志写明原因；
- 补丁点改为**启发式定位**：解析 .NET 元数据找到 `_needNotify` 字段，再按 IL 字节模式定位
  `TimerOnTick` 的 `ldc.i4.0`；不再限制版本号/文件哈希，任意版本只要结构匹配即可识别与修补
  （四个已知版本仅作为回归样例）。已用 ILSpy 反编译 + .NET 反射运行时验证
  （原版 `_needNotify=False`，补丁版 `True`）。

### 其它修复
- 修复后台线程 → UI 回调在部分场景静默丢失的问题（统一为主线程创建的全局 UI 分发器），
  拍照日志、状态刷新更可靠。

### 界面与 DPI
- 修正 `tk scaling` 语义错误（原误用 DPI/96，导致所有 pt 字号偏小约 25%）：改为 DPI/72，
  字体在 100%/125%/150% 缩放下均按正确物理尺寸渲染；
- 进程 DPI 感知优先 **Per-Monitor V2**，避免 Windows 位图拉伸导致的字体发虚；
- 9pt 说明文字统一提升到 10pt，整体更易读；
- 窗口默认 **1280×860**（随 DPI 缩放，且不超过工作区 96%）；设置/补丁/状态等页面改为两列紧凑布局，**页面本身不再出现滚动条**（版本列表、日志等控件自带的滚动条保留）。

### 许可证
- 仓库整体改为 **GNU General Public License v3.0（GPL-3.0）**，全文见 `LICENSE`；
- 希沃 EasiCamera 程序文件版权归希沃（CVTE），仓库不包含这些文件。

### 发布说明
- 旧版本 `v1.1.0` / `v1.1.1` 的 Release 已删除，本版本重新发布（含 zip + `SHA256SUMS.txt`）；
- 版本线合并回 1.0.0 后重新起算，本版即「恢复高考」；开发代号以 `AGENTS.md` 中的已用表为准。

## 功能一览

- **一键补丁**：4 个官方版本、14 个补丁点（去第三方展台限制/扫描限制、去登录按钮、去兆芯海光锁画面、
  海光加锁画面、去英文批改、去 OCR、禁用 AI 按键）；字节级 IL 补丁、逐字节校验、自动备份/一键恢复；
  补丁页支持粘贴路径自动检测。
- **一键相机**：机身补光灯按键 → 模拟机身拍照键（IPC Key5，推荐）或 UI 自动化回退；800ms 防抖、开机自启、检测诊断。
- **状态调试**：HID 灯光开关/亮度、触摸灯、MCU 版本、原始帧与机身按键日志、心跳应答。
- **历史版本下载**：接入希沃历史版本站 API，支持搜索与断点下载。
- **破坏自动更新**：只处理本产品更新器/缓存/专属任务与服务，可还原。
- **亿方智云**：匿名上报（启动 + 每 8 分钟，设备标识 `ict_` 开头）、启动弹窗公告（今日不再显示）、
  传统手动更新检查（提示打开下载页，不自动安装）。

## 安装 / 运行

1. 下载 `InspireCameraTools-1.0.0-Setup.exe`（NSIS 安装包）；
2. 默认安装到 `C:\Program Files\InspireWorks\InspireCameraTools`（英文路径，可更改）；
   安装需要管理员权限，提供桌面/开始菜单快捷方式与标准卸载；
3. 若使用免安装目录版，运行 `InspireCameraTools\InspireCameraTools.exe`（同目录依赖文件必须保留）；
4. 源码运行：`cd InspireCameraTools && python -m pip install -r requirements.txt && python main.py`。

> 主程序整体请求管理员权限（UAC 一次），便于直接修改 Program Files 下的 EasiCamera；
> 配置/日志仍写入用户目录。管理员模式的开机自启使用最高权限计划任务（登录时不弹 UAC），
> 旧版 HKCU Run 自启会被自动清理。

## 打包

- 发布链（Win7 SP1 x64 兼容）：**Python 3.8.10 x64 + PyInstaller 5.13.2** one-folder
  （`requirements-win7.txt` + `InspireCameraTools/build/build_win7.py`）；
- 备选：**Nuitka** standalone（`build/build_nuitka.py`）与 PyInstaller `build/build.py`；
- 安装包：**NSIS**（`build/installer.nsi` + `build/build_installer.py`，per-machine + UAC 管理员权限，
  仿照 ListextEditor 的打包方式），默认英文安装目录 `Program Files\InspireWorks\InspireCameraTools`。

## 校验与已知限制

- `SHA256SUMS.txt` 附在 release 附件中。
- 登录按钮、UIA 拍照在本机解包版 EasiCamera 上做过真实进程验证；机身拍照键补丁做了反编译与
  .NET 运行时门控验证，但**未在真实展台硬件上验证实际拍照动作**；其它功能补丁为静态分析验证。
- 软件升级/重装会覆盖被打补丁的 DLL、恢复更新器文件，需要重新执行补丁与「破坏自动更新」。
- 云端更新提示需要后台「版本管理」存在版本记录；没有记录时显示已是最新。
