# v1.0.3「普九」— 亿方展台管家（InspireCameraTools）

> 1990 年代到 2000 年代，"普九"把"基本普及九年义务教育"从口号变成普遍事实：不是喊出来的，
> 是一所学校一所学校、一个孩子一个孩子落实出来的。本版补的也是这种基础问题——EasiCamera
> 明明开着却提示没开、打补丁/恢复补丁不自动结束进程；同时保留 1.0.2 的托盘后台与拍照提速。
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

### 修复「EasiCamera 已打开却提示未运行」

- 1.0.2 为了提速，触发时复用了页面打开时缓存的补丁状态；如果 EasiCamera 是在那之后才打开的，
  缓存里的 `running=false` 就会误报"EasiCamera 未运行"。
- 1.0.3 每次按灯键前重新查询 `EasiCamera.exe` 进程和启动时间，再决定是否可触发；缓存只用于
  补丁偏移/桥状态，不再用于"是否在运行"。

### 打补丁 / 恢复补丁都会自动结束进程

- 启用/修复补丁：确认后自动结束正在运行的 `EasiCamera.exe` 与 `EasiCameraGuardian.exe`，
  不再弹第二次确认框；
- 恢复原版：同样先自动结束这两个进程，再恢复文件，避免"文件被占用"或"恢复后没重启"。
- 结束进程前的主确认框会明确提示"未保存的批注会丢失"。

### 保留 1.0.2 的后台与速度改进

- 关闭窗口隐藏到系统托盘，一键相机继续监听；托盘双击恢复、右键退出；
- 触发复用补丁状态（省约 0.4 秒 DLL 解析）、确认 0.5 秒、补发 0.4 秒、`DispatcherPriority.Send`；
- 单击/双击触发方式可选；
- 通用拍照桥、云端版本上报、CNB 更新页、精简安装目录均保留。

## 安装与校验

| 项目 | 值 |
| --- | --- |
| 安装包 | `InspireCameraTools-1.0.3-Setup.exe` |
| 大小 / SHA-256 | 见本 Release 的资产详情（GitHub digest，CNB 同文件） |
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
