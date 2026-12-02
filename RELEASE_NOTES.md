# v1.0.1「恢复高考」— 亿方展台管家（InspireCameraTools）

> 1977 年恢复高考，中断十年的考试秩序重新接上，让一代人重新有了向上的通道。本版把一键相机
> 从"UIA 点按钮 / 截图兜底"里拉回来：直接给 EasiCamera 注入一条通用拍照桥，不管展台是不是
> 希沃机型、有没有被识别，只要画面出得来就能拍；同时补上单击/双击触发、速度优化与云端版本上报。
> 开发代号主题（中国教育发展之路）与取用规则见 [AGENTS.md](AGENTS.md)。

> 亿方展台管家（InspireCameraTools）是希沃视频展台（EasiCamera）的辅助工具箱。
> ⚠️ 与希沃（Seewo / CVTE）无关，仅供个人学习、兼容性研究与互操作使用；补丁会修改第三方软件文件，
> 使用前请自行备份，风险自负。许可证：**GPL-3.0**。

## 一个安装包，Windows x64

- 唯一安装包：`InspireCameraTools-1.0.1-Setup.exe`
- 构建链：**Python 3.8.10 x64 + PyInstaller 5.13.2**，产物自带运行时，目标机无需安装 Python
- **不按系统版本拆分兼容包**：只提供通用 Windows x64 安装包
- 安装包：NSIS，per-machine，需要管理员权限（一次 UAC）；默认安装目录
  `C:\Program Files\InspireWorks\InspireCameraTools`，安装时可更改；带桌面/开始菜单快捷方式与标准卸载项
- 静默安装：`InspireCameraTools-1.0.1-Setup.exe /S /D=C:\path`（静默模式不创建快捷方式）

## 本次更新

### 一键相机：通用拍照桥，不再依赖 UI 自动化/截图

- 补丁会往 `EasiCamera.Communication.dll` 注入 `CaptureBridge`，把
  `RemotingNotifyCamera.Notify` 改成在 EasiCamera 的 UI 线程直接执行 `ECCommands.CaptureImage`；
  不再访问 `CurrentCameraController.HidComponent`，所以**未识别机型（例如视频 PID 0521）、
  第三方展台也能拍**。
- 删除了窗口截图兜底和 UIA 自动回退/检测按钮：不点按钮、不截屏，失败就明确报错并落日志。
- 打补丁前自动结束 EasiCamera/Guardian，写入后可选立即启动；恢复时先还原注入前备份，再回滚字节补丁。

### 单击/双击可选，速度更快

- 「一键相机」页新增「单击 / 双击」触发方式：
  - 单击：按一下灯键拍一张；
  - 双击：1.2 秒内连续两下拍一张，同一次按键的多帧会按 250ms 合并，不会误算成两下。
- 照片确认只扫当天目录 + 根目录，轮询 50ms；确认 0.8s、失败补发一次 0.5s；防抖默认 250ms。
- 正常一张约 0.3–0.5s 完成，最坏（首张补发）约 1.3s。

### 云端与更新

- `client_ping` 现在上报 `app_version`，智云后台设备列表可直接看到客户端版本。
- 智云版本记录的下载页、客户端兜底更新页统一改为 **CNB Releases**
  （`https://cnb.cool/InspireWorks/InspireCameraTools/-/releases`）。
- Release 构建后仍会自动同步 CNB Release 并写入智云版本记录。

### 安装目录精简

- 删除 Tcl/Tk 自带的 `tzdata`（国家/时区目录树）、`msgs`（各语言消息目录）；
  `tcl/encoding` 只保留中文/ASCII 等 7 个必要编码。
- 排除 `cryptography/paramiko/bcrypt/zstandard` 等未使用的可选依赖，安装包约 11 MB。

## 安装与校验

| 项目 | 值 |
| --- | --- |
| 安装包 | `InspireCameraTools-1.0.1-Setup.exe` |
| 大小 / SHA-256 | 见本 Release 的资产详情（GitHub digest，CNB 同文件） |
| 默认安装目录 | `C:\Program Files\InspireWorks\InspireCameraTools` |
| 卸载 | 「应用和功能」标准卸载项；不删除 `%APPDATA%\InspireCameraTools` 配置与日志 |

## 已知限制

- 通用拍照桥修改 `EasiCamera.Communication.dll` 的元数据（非等长），必须保留自动备份才能一键恢复；
  官方升级/重装会覆盖补丁，需要重新启用。
- 补丁需要重启 EasiCamera 生效；打补丁会结束 EasiCamera/Guardian，未保存的批注会丢失。
- 窗口截图已移除；EasiCamera 必须处于相机画面，批注/白板/冻结状态下拍照命令会被 EasiCamera 拒绝。
- 未做代码签名，Windows 可能提示「未知发布者」。

## 链接

- GitHub：<https://github.com/XiaoYangTech/InspireCameraTools>
- CNB：<https://cnb.cool/InspireWorks/InspireCameraTools>
- 历史版本与安装包：Releases 页面
