# v1.1.0「院系调整」— 亿方展台管家（InspireCameraTools）

> 1952 年，全国高校按国家建设需要展开院系调整：拆并院系、重组专业，把原本分散的力量重新编排成
> 能支撑工业建设的结构。本版也做了一次结构调整——把「一键相机」的触发链路从"一处 25 秒补丁"
> 重整为"Communication + Business 双门控补丁 + 拍照落盘确认"，顺手把设置页里不该露面的设备 ID 收了起来。
> 开发代号主题（中国教育发展之路）与取用规则见 [AGENTS.md](AGENTS.md)。

> 亿方展台管家（InspireCameraTools）是希沃视频展台（EasiCamera）的辅助工具箱。
> ⚠️ 与希沃（Seewo / CVTE）无关，仅供个人学习、兼容性研究与互操作使用；补丁会修改第三方软件文件，
> 使用前请自行备份，风险自负。许可证：**GPL-3.0**。

## 一个安装包，Windows x64

- 唯一安装包：`InspireCameraTools-1.1.0-Setup.exe`
- 构建链：**Python 3.8.10 x64 + PyInstaller 5.13.2**，产物自带运行时，目标机无需安装 Python
- **不按系统版本拆分兼容包**：只提供通用 Windows x64 安装包
- 安装包：NSIS，per-machine，需要管理员权限（一次 UAC）；默认安装目录
  `C:\Program Files\InspireWorks\InspireCameraTools`，安装时可更改；带桌面/开始菜单快捷方式与标准卸载项
- 静默安装：`InspireCameraTools-1.1.0-Setup.exe /S /D=C:\path`（静默模式不创建快捷方式）

## 本次更新

### 一键相机：修好"能识别灯键、打补丁也不拍照"

- **根因**：EasiCamera 的 `RemotingNotifyCamera.Notify` 无论消息是否被处理都返回 `true`；而
  `CommonHidComponent.HandleCameraHidMessage` 开头还有一道「EasiCamera 自己已注册 HID 就直接
  return」的门控。Windows 允许多进程共享读 HID，正常连接展台时 EasiCamera 必然注册成功，
  于是 Remoting 注入的 `Key5` 被静默丢弃——只解除 25 秒通知门控当然不拍照。
- **双补丁**：「机身拍照键模拟」现在同时给 `EasiCamera.Communication.dll`（25 秒通知门控）与
  `EasiCamera.Business.dll`（HID 已注册门控）各打 1 字节等长补丁；两处必须同时生效，
  缺一个会显示"补丁不完整"并继续回退 UI 自动化。仍为启发式定位，不维护版本白名单/黑名单；
  自动备份、一键恢复原版。
- **结果确认**：发送 Key5 后以 `<盘符>:\EasiCameraPhoto\<日期>\` 出现新的 `.jpg/.png` 为准，
  日志会写出照片路径；不再把 Remoting 返回的 `true` 当成功。未确认到时自动回退 UI 自动化，
  并在日志说明原因（例如不在相机视图、窗口最小化）。
- **回退更稳**：UI 自动化触发前若 EasiCamera 最小化，会先恢复窗口，避免 "点了没反应"。

### 设置与关于

- 移除「匿名设备标识」展示；设备标识仍在后台生成并随匿名统计上报，功能不变。
- 「展台连接」只显示机型 / 未连接，不再展示 VID/PID；展台检测与一键相机不受影响。

## 安装与校验

| 项目 | 值 |
| --- | --- |
| 安装包 | `InspireCameraTools-1.1.0-Setup.exe` |
| 大小 | 10.1 MB（10,586,590 字节） |
| SHA-256 | `46c729fe1c2367c651a3cf6bfc0783f3c4254556eedb32d834a8708ada54f65c` |
| 默认安装目录 | `C:\Program Files\InspireWorks\InspireCameraTools` |
| 卸载 | 「应用和功能」标准卸载项；不删除 `%APPDATA%\InspireCameraTools` 配置与日志 |

## 已知限制

- 开发环境无展台硬件，本次「按灯键 → 拍到照片」端到端仍未在真机实测；若有问题，日志会明确写出
  "已发送 Key5 但未确认到新照片"，可按提示检查相机视图/窗口状态，并用「检测拍照按钮」诊断。
- `EasiCamera.Communication.dll` 与 `EasiCamera.Business.dll` 两处补丁必须同时启用，且需重启
  EasiCamera 生效；官方升级会覆盖补丁，升级后需重新启用。
- 一键补丁的字节规则仅覆盖已逆向验证的版本；未覆盖版本不会被修改，不会写坏文件。
- 未做代码签名，Windows 可能提示「未知发布者」。

## 链接

- GitHub：<https://github.com/XiaoYangTech/InspireCameraTools>
- CNB：<https://cnb.cool/InspireWorks/InspireCameraTools>
- 历史版本与安装包：Releases 页面
