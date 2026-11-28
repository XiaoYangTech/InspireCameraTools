# v1.0.0「扫盲运动」— 亿方展台管家（InspireCameraTools）

> 1949–1956 年，新中国开展第一次全国性扫盲运动：办夜校、编识字课本、把课堂搬到田埂和车间，
> 让识字教育第一次真正走向普通大众。本项目的第一个公开版本也从这样"从零开始、面向所有人"的起点出发——
> 先把安装、兼容和核心功能打牢，让普通老师看得懂、装得上、用得了。
> 开发代号主题（中国教育发展之路）与取用规则见 [AGENTS.md](AGENTS.md)。

> 亿方展台管家（InspireCameraTools）是希沃视频展台（EasiCamera）的辅助工具箱。
> ⚠️ 与希沃（Seewo / CVTE）无关，仅供个人学习、兼容性研究与互操作使用；补丁会修改第三方软件文件，
> 使用前请自行备份，风险自负。许可证：**GPL-3.0**。

## 一个安装包，Windows x64

- 唯一安装包：`InspireCameraTools-1.0.0-Setup.exe`
- 构建链：**Python 3.8.10 x64 + PyInstaller 5.13.2**，产物自带运行时，目标机无需安装 Python
- **不按系统版本拆分兼容包**：只提供通用 Windows x64 安装包
- 安装包：NSIS，per-machine，需要管理员权限（一次 UAC）；默认安装目录
  `C:\Program Files\InspireWorks\InspireCameraTools`，安装时可更改；带桌面/开始菜单快捷方式与标准卸载项
- 静默安装：`InspireCameraTools-1.0.0-Setup.exe /S /D=C:\path`（静默模式不创建快捷方式）

## 本次更新（首个公开版本）

### 一键补丁

- 针对 `EasiCamera.UI.dll`、`EasiCamera.Business.dll` 等文件做**字节级等长 IL 补丁**：
  去除第三方展台限制、去除扫描限制、去除登录按钮、去除英文批改、去除 OCR、禁用 AI 按键、
  国产化平台锁画面相关处理等 8 类功能。
- 已逆向验证 4 个代表性版本（2.0.10.3816 / 2.0.10.4087 / 2.0.10.4229 / 2.1.0.4419）：这是**规则覆盖范围，
  不是版本白名单/黑名单**——未列入的版本不会被修改，会明确提示尚未逆向；机身拍照键补丁不受此限制。
- 打前逐字节校验原字节，打后校验哈希；应用前自动备份到 `_InspirePatchBackup`，可一键恢复。

### 一键相机：机身拍照键（完全启发式）

- 不再依赖 UI 自动化点击按钮：给 `EasiCamera.Communication.dll` 打 1 字节补丁，解除内部 25 秒通知门控，
  让一键相机直接模拟机身拍照键（Key5）。
- **不维护版本白名单/黑名单**：解析 .NET 元数据定位 `_needNotify` 字段，再按 IL 字节结构在 `TimerOnTick`
  中定位 `ldc.i4.0`；任意版本只要结构匹配即可识别、备份、修补。四个代表性版本仅作回归测试样本。
- 展台「展台灯」实体键可映射为拍照键，单人按一下直接拍照；800ms 防抖，支持后台模式与开机自启。

### 状态调试（HID）

- 纯 ctypes 读写展台 HID：补光灯（25/50/70 三档）、触摸指示灯、MCU 版本、原始帧日志、物理按键事件、
  心跳自动应答；按键/帧监听以只读方式打开，不占用设备。

### 历史版本下载

- 对接希沃软件包接口，按发布时间倒序列出 Windows 历史版本，支持搜索、断点续传、下载进度与打开目录，
  想回退旧版随时退。

### 破坏自动更新

- 检测展台更新器、专属计划任务、服务、更新缓存、防火墙与 hosts；执行时只处理本产品相关项
  （不触碰共享 `EasiUpdate` 服务与主程序），可一键还原。

### 亿方智云（更新与公告）

- 匿名上报（`client_ping`）、启动弹窗公告、手动检查更新；只提示打开下载页，不自动下载安装；
  网络失败全部静默降级。

### 权限、自启与界面

- 主程序整体 `requireAdministrator`（UAC 一次），便于直接写 Program Files / EasiCamera 目录；
  配置与日志写入 `%APPDATA%\InspireCameraTools`，下载默认在用户下载目录。
- 开机自启：管理员模式使用「登录时运行、最高权限」计划任务（`schtasks /SC ONLOGON /RL HIGHEST`），
  登录时不弹 UAC；旧 HKCU Run 自启自动清理。
- 高 DPI：Per-Monitor v2 + `tk scaling`，无展台/未装 EasiCamera/断网时优雅降级。

## 安装与校验

| 项目 | 值 |
| --- | --- |
| 安装包 | `InspireCameraTools-1.0.0-Setup.exe` |
| 大小 | 10.3 MB |
| SHA-256 | `e39c26f65bbc626b51a3affb0c270f58d79f2d5001c0678c7380fbc359563eea` |
| 默认安装目录 | `C:\Program Files\InspireWorks\InspireCameraTools` |
| 卸载 | 「应用和功能」标准卸载项；不删除 `%APPDATA%\InspireCameraTools` 配置与日志 |

## 已知限制

- 一键补丁的字节规则仅覆盖已逆向验证的版本；未覆盖版本不会被修改，不会写坏文件。
- 机身拍照键补丁虽为启发式，仍建议先在 EasiCamera 的**解包副本/临时目录**验证，再应用到真实安装；
  应用前必须完全退出 EasiCamera。
- 本工具不包含希沃官方程序文件；补丁后的软件行为与稳定性由使用者自行评估。
- 未做代码签名，Windows 可能提示「未知发布者」。

## 链接

- GitHub：<https://github.com/XiaoYangTech/InspireCameraTools>
- CNB：<https://cnb.cool/InspireWorks/InspireCameraTools>
- 历史版本与安装包：Releases 页面
