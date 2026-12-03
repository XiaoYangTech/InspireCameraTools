# v1.0.2「义务教育」— 亿方展台管家（InspireCameraTools）

> 1986 年《义务教育法》把"每个孩子都要上学"从愿望变成制度：不是靠临时补丁，而是把规则立起来。
> 本版把一键相机的使用规则补完整——关窗口不再等于退出，程序藏到系统托盘继续监听；单击/双击
> 按你的习惯来；EasiCamera 明明开着不会再误报未运行；打补丁/恢复补丁都会自动结束进程。
> 开发代号主题（中国教育发展之路）与取用规则见 [AGENTS.md](AGENTS.md)。

> 亿方展台管家（InspireCameraTools）是希沃视频展台（EasiCamera）的辅助工具箱。
> ⚠️ 与希沃（Seewo / CVTE）无关，仅供个人学习、兼容性研究与互操作使用；补丁会修改第三方软件文件，
> 使用前请自行备份，风险自负。许可证：**GPL-3.0**。

## 一个安装包，Windows x64

- 唯一安装包：`InspireCameraTools-1.0.2-Setup.exe`
- 构建链：**Python 3.8.10 x64 + PyInstaller 5.13.2**，产物自带运行时，目标机无需安装 Python
- **不按系统版本拆分兼容包**：只提供通用 Windows x64 安装包
- 安装包：NSIS，per-machine，需要管理员权限（一次 UAC）；默认安装目录
  `C:\Program Files\InspireWorks\InspireCameraTools`，安装时可更改；带桌面/开始菜单快捷方式与标准卸载项
- 静默安装：`InspireCameraTools-1.0.2-Setup.exe /S /D=C:\path`（静默模式不创建快捷方式）

## 本次更新

### 一键补丁改为「按当前文件逐项检测」

- 不再显示或依赖「已知版本号」；直接对 8 个功能逐个检查当前 EasiCamera 文件的补丁点字节，
  能补的显示可用，不能补的显示原因；打拍照补丁后也不会再出现「版本未识别」。

### 关闭窗口后继续在托盘运行

- 点窗口右上角关闭不再退出，而是**隐藏到系统托盘**；一键相机、HID 监听、云端上报继续运行。
- 托盘图标双击恢复主窗口；右键菜单有「显示主窗口」和「退出」。
- `--background` 开机自启模式也改为隐藏到托盘，真正后台运行。

### 修复「EasiCamera 已打开却提示未运行」

- 触发时不再复用页面缓存的 `running=false`；每次按灯键前重新查询 `EasiCamera.exe` 进程和启动时间，
  缓存只用于补丁偏移/桥状态。
- 打补丁/恢复补丁时也会刷新状态，不会再出现“明明开着说没开”。
- 打过拍照补丁后，一键补丁仍能按原版指纹识别 EasiCamera 版本（Business/Communication 的已知拍照补丁状态会被视为有效）。

### 打补丁 / 恢复补丁自动结束进程

- 启用/修复补丁：确认后自动结束 `EasiCamera.exe` 与 `EasiCameraGuardian.exe`，不再二次确认；
- 恢复原版：同样先自动结束这两个进程，再恢复文件；
- 没有运行则直接跳过；主确认框会提示未保存的批注会丢失。

### 拍照响应更快

- 复用已检测的补丁状态，省去每次约 0.4 秒的 DLL 解析；
- 照片确认 0.5 秒、失败补发 0.4 秒，照片目录只扫根目录 + 当天目录；
- `CaptureBridge` 用 `DispatcherPriority.Send` 投递；
- 防抖默认 250ms，单击/双击触发可选。

### 继承 v1.0.1

- 通用拍照桥 `CaptureBridge`，不依赖相机型号/HID/UI 自动化；
- 云端 `client_ping` 上报软件版本；
- 下载页与客户端更新页统一指向 CNB Releases；
- 安装目录已精简 Tcl 语言/时区数据与未使用依赖。

## 安装与校验

| 项目 | 值 |
| --- | --- |
| 安装包 | `InspireCameraTools-1.0.2-Setup.exe` |
| 大小 / SHA-256 | 见安装包实际文件 |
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
