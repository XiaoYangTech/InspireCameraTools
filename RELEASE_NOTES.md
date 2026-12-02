# v1.1.1「半工半读」— 亿方展台管家（InspireCameraTools）

> 1958 年，教育战线提出"两条腿走路"、半工半读：课堂不只在学校，也在车间和田间，让学习与生产互相补位。
> 本版沿用这个思路：一键相机不再只有"能用/不能用"两种状态，而是把补丁、进程、HID、Key5 与 UIA
> 每一环都摊开成可回传的诊断报告，同时把回退 UIA 的等待时间压短，让"不灵"时能查、能快。
> 开发代号主题（中国教育发展之路）与取用规则见 [AGENTS.md](AGENTS.md)。

> 亿方展台管家（InspireCameraTools）是希沃视频展台（EasiCamera）的辅助工具箱。
> ⚠️ 与希沃（Seewo / CVTE）无关，仅供个人学习、兼容性研究与互操作使用；补丁会修改第三方软件文件，
> 使用前请自行备份，风险自负。许可证：**GPL-3.0**。

## 一个安装包，Windows x64

- 唯一安装包：`InspireCameraTools-1.1.1-Setup.exe`
- 构建链：**Python 3.8.10 x64 + PyInstaller 5.13.2**，产物自带运行时，目标机无需安装 Python
- **不按系统版本拆分兼容包**：只提供通用 Windows x64 安装包
- 安装包：NSIS，per-machine，需要管理员权限（一次 UAC）；默认安装目录
  `C:\Program Files\InspireWorks\InspireCameraTools`，安装时可更改；带桌面/开始菜单快捷方式与标准卸载项
- 静默安装：`InspireCameraTools-1.1.1-Setup.exe /S /D=C:\path`（静默模式不创建快捷方式）

## 本次更新

### 一键相机：不灵的时候能查、能快

- **新增「拍照诊断」**：一键相机页新增按钮（也可 `InspireCameraTools.exe --camera-doctor`），
  一次输出并保存 `camera-doctor-<时间>.txt`，包含：
  - Communication / Business 两处补丁状态、补丁点、文件大小/mtime/SHA-256；
  - EasiCamera 进程列表与启动时间、补丁后是否还没重启；
  - 当前展台 HID（VID/PID/机型）；
  - 逐个 Key5 候选的 pid/vid、返回结果与耗时；
  - `EasiCameraPhoto` 落盘目录与本次是否拍到新照片；
  - UIA 拍照按钮探测结果与耗时。
- **触发日志落盘**：按灯键后的"Key5 结果 / 回退原因 / UIA 耗时 / 总耗时"现在写入
  `%APPDATA%\InspireCameraTools\logs\app.log`，不再只停留在界面日志里。
- **Key5 候选更全**：除 HID 枚举与内置机型表外，还会从**已安装的** `EasiCamera.Business.dll` 里
  解析 `new CommonHidComponent(8183, pid)` 常量，覆盖 EasiCamera 实际支持的全部机型 PID，
  减少"能识别灯键但 pid 对不上"导致的静默丢弃。
- **回退还快一点**：Key5 落盘确认从 3 秒缩到 1.2 秒，回退 UIA 后的新照片确认从 3 秒缩到 1.5 秒；
  总等待时间约从 6 秒降到 3 秒左右。

### 智云更新

- v1.1.0 起发布流水线已接入亿方智云 `ci_publish`；本版 Release 构建完成后会自动写入智云版本记录
  （`app_info.latest_version`），旧版客户端可直接检测到更新。

## 安装与校验

| 项目 | 值 |
| --- | --- |
| 安装包 | `InspireCameraTools-1.1.1-Setup.exe` |
| 大小 / SHA-256 | 见本 Release 的资产详情（GitHub 显示 digest，CNB 同文件） |
| 默认安装目录 | `C:\Program Files\InspireWorks\InspireCameraTools` |
| 卸载 | 「应用和功能」标准卸载项；不删除 `%APPDATA%\InspireCameraTools` 配置与日志 |

## 已知限制

- 开发环境无展台硬件，「按灯键 → 拍到照片」仍需真机确认；若仍失败，请把「拍照诊断」生成的
  `camera-doctor-*.txt` 与 `logs\app.log` 一起回传，报告里能直接看到卡在哪一环。
- `EasiCamera.Communication.dll` 与 `EasiCamera.Business.dll` 两处补丁必须同时启用，且需重启
  EasiCamera 生效；官方升级会覆盖补丁，升级后需重新启用。
- 未做代码签名，Windows 可能提示「未知发布者」。

## 链接

- GitHub：<https://github.com/XiaoYangTech/InspireCameraTools>
- CNB：<https://cnb.cool/InspireWorks/InspireCameraTools>
- 历史版本与安装包：Releases 页面
