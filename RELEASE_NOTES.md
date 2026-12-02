# v1.1.2「恢复高考」— 亿方展台管家（InspireCameraTools）

> 1977 年恢复高考：中断十年的考试秩序被重新接上，让一代人重新有了向上的通道。本版给一键相机
> 接上一条"怎么都能拍到"的兜底通道——Key5 不行就 UIA，UIA 慢就按缓存坐标点，最后还可以直接截
> EasiCamera 窗口画面；同时打补丁时可以自动结束/重启 EasiCamera，不再让"没重启"卡住链路。
> 开发代号主题（中国教育发展之路）与取用规则见 [AGENTS.md](AGENTS.md)。

> 亿方展台管家（InspireCameraTools）是希沃视频展台（EasiCamera）的辅助工具箱。
> ⚠️ 与希沃（Seewo / CVTE）无关，仅供个人学习、兼容性研究与互操作使用；补丁会修改第三方软件文件，
> 使用前请自行备份，风险自负。许可证：**GPL-3.0**。

## 一个安装包，Windows x64

- 唯一安装包：`InspireCameraTools-1.1.2-Setup.exe`
- 构建链：**Python 3.8.10 x64 + PyInstaller 5.13.2**，产物自带运行时，目标机无需安装 Python
- **不按系统版本拆分兼容包**：只提供通用 Windows x64 安装包
- 安装包：NSIS，per-machine，需要管理员权限（一次 UAC）；默认安装目录
  `C:\Program Files\InspireWorks\InspireCameraTools`，安装时可更改；带桌面/开始菜单快捷方式与标准卸载项
- 静默安装：`InspireCameraTools-1.1.2-Setup.exe /S /D=C:\path`（静默模式不创建快捷方式）

## 本次更新

### 一键相机：新增窗口截图兜底

针对 SC06 等"只有灯键、没有独立拍照键"的机型，或 EasiCamera 把相机识别为第三方设备
（`HidComponent` 为空、Key5 直接返回 false）的情况：

- Key5 → UIA 都没拍到照片时，**直接截取 EasiCamera 窗口画面**并保存为
  `图片\InspireCameraTools\ICT_<时间>.jpg`（PrintWindow 优先，全黑时退回屏幕 BitBlt）。
- 这条通道不依赖相机控制器、不依赖展台是否被识别为希沃设备，只要相机画面显示在 EasiCamera
  窗口里就能留下一张照片（会包含 EasiCamera 工具栏等界面元素，作为兜底而非首选）。

### UIA 优化：首次成功后按坐标点击

- 第一次成功定位「拍照」按钮后，把**窗口矩形 + 按钮矩形**缓存起来；之后按展台灯键直接按坐标
  点击（实测约 **80ms**，此前完整 UIA 需要 2.5–5 秒）。
- 完整 UIA 限时 2.5 秒；缓存点击没拍到照片时自动改走完整 UIA 重试一次。
- 窗口移动/缩放会自动让缓存失效并重新定位。

### 打补丁自动结束并重启 EasiCamera

- 应用/恢复补丁前检测到 EasiCamera 或 Guardian 在运行，会询问并**自动结束进程**（未保存批注会丢失），
  不再出现"文件被占用/打完没重启"的问题。
- 补丁写入成功后可选择**立即启动 EasiCamera**，让补丁马上生效。

### 诊断增强

- 「拍照诊断」新增：EasiCamera 窗口句柄/矩形、EasiCamera 自身日志里相机/HID/拍照相关行；
- 当 Key5 全部返回 false 时，报告会提示"没有活动相机控制器，或相机被当作第三方设备"；
- 触发日志继续写入 `%APPDATA%\InspireCameraTools\logs\app.log`。

## 安装与校验

| 项目 | 值 |
| --- | --- |
| 安装包 | `InspireCameraTools-1.1.2-Setup.exe` |
| 大小 / SHA-256 | 见本 Release 的资产详情 |
| 默认安装目录 | `C:\Program Files\InspireWorks\InspireCameraTools` |
| 卸载 | 「应用和功能」标准卸载项；不删除 `%APPDATA%\InspireCameraTools` 配置与日志 |

## 已知限制

- 窗口截图是兜底方案，分辨率等于屏幕/窗口，且包含 EasiCamera 界面元素，不能替代官方拍照画质。
- 若 EasiCamera 被最小化或相机画面没有显示，窗口截图也会失败；请保持 EasiCamera 窗口可见。
- Key5 通道仍要求 EasiCamera 识别到相机控制器；第三方展台/未知机型请以 UIA 或窗口截图为主。
- 未做代码签名，Windows 可能提示「未知发布者」。

## 链接

- GitHub：<https://github.com/XiaoYangTech/InspireCameraTools>
- CNB：<https://cnb.cool/InspireWorks/InspireCameraTools>
- 历史版本与安装包：Releases 页面
