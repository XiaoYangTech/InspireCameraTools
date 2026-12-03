# v1.0.2「义务教育」— 亿方展台管家（InspireCameraTools）

> 1986 年《义务教育法》把"每个孩子都要上学"从愿望变成制度：不是靠临时补丁，而是把规则立起来。
> 本版把一键相机的使用规则补完整——关窗口不再等于退出，程序会藏到系统托盘继续监听；单击/双击
> 按你的习惯来；拍照确认也不再每次重新解析补丁文件，响应更快。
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

### 关闭窗口后继续在托盘运行

- 点窗口右上角关闭不再退出程序，而是**隐藏到系统托盘**；一键相机、HID 监听、云端上报都继续运行。
- 托盘图标双击恢复主窗口；右键菜单有「显示主窗口」和「退出」。
- `--background` 开机自启模式也改为隐藏到托盘，真正后台运行。
- 只有托盘菜单「退出」才会停止监听并结束进程。

### 一键相机响应更快

- 每次触发不再重新读取/解析 `Communication.dll`，直接复用页面已检测的补丁状态（本机实测省约 0.4 秒）。
- 照片落盘确认从 0.8 秒缩到 0.5 秒，失败补发等待 0.4 秒；照片目录只扫根目录 + 当天目录。
- `CaptureBridge` 改用 `DispatcherPriority.Send` 投递拍照命令，减少 UI 线程排队。
- 单击/双击、防抖 250ms 保持不变；正常一张约 0.5–1 秒内完成。

### 继承 v1.0.1

- 通用拍照桥 `CaptureBridge`，不依赖相机型号/HID/UI 自动化；
- 一键相机支持单击/双击；
- 云端 `client_ping` 上报软件版本；
- 下载页与客户端更新页统一指向 CNB Releases；
- 安装目录已精简 Tcl 语言/时区数据与未使用依赖。

## 安装与校验

| 项目 | 值 |
| --- | --- |
| 安装包 | `InspireCameraTools-1.0.2-Setup.exe` |
| 大小 / SHA-256 | 见本 Release 的资产详情（GitHub digest，CNB 同文件） |
| 默认安装目录 | `C:\Program Files\InspireWorks\InspireCameraTools` |
| 卸载 | 「应用和功能」标准卸载项；不删除 `%APPDATA%\InspireCameraTools` 配置与日志 |

## 已知限制

- 关闭窗口后程序仍在托盘运行；需要完全退出请用托盘右键「退出」，否则会继续监听灯键。
- 通用拍照桥修改 `EasiCamera.Communication.dll` 的元数据（非等长），必须保留自动备份才能一键恢复；
  官方升级/重装会覆盖补丁，需要重新启用。
- 补丁需要重启 EasiCamera 生效；打补丁会结束 EasiCamera/Guardian，未保存的批注会丢失。
- 未做代码签名，Windows 可能提示「未知发布者」。

## 链接

- GitHub：<https://github.com/XiaoYangTech/InspireCameraTools>
- CNB：<https://cnb.cool/InspireWorks/InspireCameraTools>
- 历史版本与安装包：Releases 页面
