# v1.0.3「普九」— 亿方展台管家（InspireCameraTools）

> 1990 年代到 2000 年代，"普九"把"基本普及九年义务教育"从口号变成普遍事实：一所学校一所学校、
> 一个孩子一个孩子落实。本版也是收尾基础问题：remoting 代理类型不再依赖单独 DLL、开机启动不再
> 闪主窗口、退出托盘时不再弹最小化通知；一键补丁继续按当前文件逐项判断功能。
> 开发代号主题（中国教育发展之路）与取用规则见 [AGENTS.md](AGENTS.md)。

> 亿方展台管家（InspireCameraTools）是希沃视频展台（EasiCamera）的辅助工具箱。
> ⚠️ 与希沃（Seewo / CVTE）无关，仅供个人学习、兼容性研究与互操作使用；补丁会修改第三方软件文件，
> 使用前请自行备份，风险自负。许可证：**GPL-3.0**。

## 一个安装包，Windows x64

- 唯一安装包：`InspireCameraTools-1.0.3-Setup.exe`
- 构建链：**Python 3.8.10 x64 + PyInstaller 5.13.2**，产物自带运行时，目标机无需安装 Python
- **不按系统版本拆分兼容包**：只提供通用 Windows x64 安装包
- 安装包：NSIS，per-machine，需要管理员权限（一次 UAC）；默认安装目录
  `C:\Program Files\InspireWorks\InspireCameraTools`，安装时可更改；带桌面/开始菜单快捷方式与标准卸载项
- 静默安装：`InspireCameraTools-1.0.3-Setup.exe /S /D=C:\path`（静默模式不创建快捷方式）

## 本次更新

### 打开展台不再自动拍照

- EasiCamera 启动/轮询时会发送 `led` 灯状态应答帧，旧逻辑把它也当成按键，导致每次打开展台自动拍一张。
  现在只认真正的按键帧 `led_key`（cmd 5）和 `key`（cmd 1），灯状态帧只记录不触发。

### 修复 remoting「无法加载类型」错误

- 以前拍照助手 `EasiCameraTrigger.exe` 依赖同目录的 `EasiCameraRemotingProxy.dll`；该 DLL 丢失、
  被安全软件拦截或版本不一致时，会报
  `无法加载类型 EasiCamera.Communication.Remoting.RemotingNotifyCamera, EasiCameraRemotingProxy`。
- 现在把 Remoting 代理类型直接编进 `EasiCameraTrigger.exe`，不再依赖单独 DLL；实测删掉
  `EasiCameraRemotingProxy.dll` 后 `remoting` 仍能正常连接（无 EasiCamera 时只报端口不存在）。

### 去掉最小化通知

- 关闭窗口隐藏到托盘时，不再弹出“已最小化到后台”的气泡通知。

### 开机启动不再闪主窗口 / 残留任务栏图标

- `--background` 开机自启时，窗口在创建后立即 `withdraw()`，不会先显示再隐藏。
- 增加单实例互斥：开机自启和手动启动同时发生时，第二个进程直接退出，不再出现两个托盘/任务栏图标；
  手动再次启动会提示“已在运行，请双击托盘图标恢复”。

### 继承 v1.0.2

- 一键补丁不再识别已知版本号，按当前文件逐项检测 8 个功能能否补丁；
- 关闭窗口隐藏到系统托盘，一键相机继续监听；
- EasiCamera 运行状态每次触发前实时刷新；
- 打/恢复补丁自动结束 EasiCamera/Guardian；
- 拍照进程检测走 Toolhelp32 快照，拍照确认 0.5s、补发 0.4s；
- 通用拍照桥、云端版本上报、CNB 更新页、安装目录精简均保留。

## 安装与校验

| 项目 | 值 |
| --- | --- |
| 安装包 | `InspireCameraTools-1.0.3-Setup.exe` |
| 大小 / SHA-256 | 见本 Release 的资产详情 |
| 默认安装目录 | `C:\Program Files\InspireWorks\InspireCameraTools` |
| 卸载 | 「应用和功能」标准卸载项；不删除 `%APPDATA%\InspireCameraTools` 配置与日志 |

## 已知限制

- 关闭窗口后程序仍在托盘运行；需要完全退出请用托盘右键「退出」。
- 通用拍照桥修改 `EasiCamera.Communication.dll` 的元数据（非等长），必须保留自动备份才能一键恢复；
  官方升级/重装会覆盖补丁，需要重新启用。
- 补丁需要重启 EasiCamera 生效；打补丁/恢复都会结束 EasiCamera/Guardian，未保存的批注会丢失。
- 未做代码签名，Windows 可能提示「未知发布者」。

## 链接

- GitHub：<https://github.com/XiaoYangTech/InspireCameraTools>
- CNB：<https://cnb.cool/InspireWorks/InspireCameraTools>
- 历史版本与安装包：Releases 页面
