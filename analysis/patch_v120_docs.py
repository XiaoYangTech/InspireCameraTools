import io

BASE = r'D:\开发\SeewoCamera'

# ================= 根 README =================
p = BASE + r'\README.md'
s = io.open(p, encoding='utf-8').read()

s = s.replace(
    '| **一键相机** | 开机自启（HKCU Run，仅用户点击时写入）+ 后台监听展台 HID：按下机身**开关灯按键**后，用 **UI 自动化直接触发 EasiCamera 的「拍照」按钮**（等效机身拍照键/`ECCommands.CaptureImage`，无需键盘快捷键、不写 HID、不与希沃进程抢设备；800ms 防抖；页面可「检测拍照按钮」诊断） |',
    '| **一键相机** | 开机自启（HKCU Run，仅用户点击时写入）+ 后台监听展台 HID：按下机身**开关灯按键**后，**优先通过 EasiCamera 内部 IPC 模拟机身拍照键（`RemotingNotifyCamera` → `HandleCameraHidMessage(pid,vid,"Key5")` → `ECCommands.CaptureImage`）**，与 Guardian 转发机身按键同一条代码路径；可一键启用「通信模块补丁」解除 25 秒门控；未启用时回退 UI 自动化点击「拍照」按钮（800ms 防抖；页面含补丁状态/恢复原版/「检测拍照按钮」诊断） |',
)

old = '''### 一键相机：为什么不是"发快捷键"

EasiCamera 没有拍照快捷键。程序改为在按下展台机身开关灯键后，通过 Windows UI Automation
找到 EasiCamera 的「拍照」工具栏按钮并 Invoke（与按机身拍照键最终执行同一个
`ECCommands.CaptureImage`）；EasiCamera 工具栏按钮在 UIA 控制视图里没有名字，程序用
Raw 视图取按钮内 `TextBlock`（“拍照”）再找可 Invoke 的按钮祖先，已在本机真实 EasiCamera 进程
（解包版 2.0.10.4087）上实测 `capture` 返回 `uia-invoke` 成功。全程不写 HID、不抢设备，
也不依赖窗口焦点；HID 仅用于只读监听灯键。详见 [analysis/capture-trigger/README.md](analysis/capture-trigger/README.md)。'''
new = '''### 一键相机：模拟机身拍照键（IPC 优先，UIA 回退）

EasiCamera 没有拍照快捷键。最初版本通过 UIA 点击「拍照」按钮，但真机反馈"时好时坏"（窗口状态/焦点变化时
UIA 调用不稳定）。v1.2.0 起改为**直接模拟机身的拍照键通知**：

- EasiCamera 进程内有一个 `.NET Remoting` 对象 `RemotingNotifyCamera`，Guardian 转发机身按键用的就是它：
  `Notify(pid, vid, "Key5")` → `CommonHidComponent.HandleCameraHidMessage` → `ECCommands.CaptureImage`；
- 它有一个 **25 秒 `_needNotify` 门控**（启动 25 秒后静默忽略所有通知）。程序可给
  `EasiCamera.Communication.dll` 打 **1 字节补丁**（`TimerOnTick` 中 `ldc.i4.0` → `ldc.i4.1`，令门控永久放行），
  自动备份、可一键恢复；打完后重启 EasiCamera 生效；
- 触发时程序读取当前展台 HID 的 VID/PID，调用上述 IPC 发送 `Key5`，与物理拍照键走**完全相同**的代码路径，
  不依赖窗口焦点/UIA 树；物理按键与注入同时到达时由 EasiCamera 自身的按键冷却去重，不会双拍；
- 未启用补丁/未重启/无展台时自动回退 UIA（并在日志说明原因）。全程不写 HID、不抢设备，
  HID 仅用于只读监听灯键。

补丁覆盖 3816 / 4087 / 4229 / 4419 四个版本，偏移与补丁后 SHA-256 逐版本登记（见
`core/remote_key.py`），并已用 .NET 反射运行时验证：原版 `TimerOnTick` 后 `_needNotify=False`，
补丁版为 `True`。详见 [analysis/capture-trigger/README.md](analysis/capture-trigger/README.md)。'''
assert old in s
s = s.replace(old, new, 1)

s = s.replace(
    '- 上游仓库：`seewo-easicamera-analysis/`（克隆自 `github.com/XiaoYangTech/seewo-easicamera-analysis`，MIT/学习用途），含 HID 灯光协议、VID/PID 白名单、登录/第三方展台限制、AI/OCR 入口、国产化冻结逻辑的分析报告与原型补丁脚本。',
    '- 上游仓库：`seewo-easicamera-analysis/`（克隆自 `github.com/XiaoYangTech/seewo-easicamera-analysis`，**MIT**，学习用途），含 HID 灯光协议、VID/PID 白名单、登录/第三方展台限制、AI/OCR 入口、国产化冻结逻辑的分析报告与原型补丁脚本。上游 MIT 内容在本仓库中保留署名，并与本仓库的 GPL-3.0 兼容。',
)

s = s.replace(
    "- 「一键相机」与「状态调试」需要实际展台 HID 设备（无硬件时显示未连接）。",
    "- 「一键相机」与「状态调试」需要实际展台 HID 设备（无硬件时显示未连接）；机身键模拟需先启用 Communication.dll 补丁并重启 EasiCamera，未启用时回退 UI 自动化（窗口状态变化时可能不稳定）。",
)

s += '''

## 8. 许可证

- 本仓库（亿方展台管家 / InspireCameraTools）整体以 **GNU General Public License v3.0（GPL-3.0）** 发布，全文见 [LICENSE](LICENSE)。
- `seewo-easicamera-analysis/` 上游分析内容为 **MIT**（版权归原作者），在本仓库中保留署名；MIT 与 GPL-3.0 兼容。
- 希沃 EasiCamera 安装包、程序文件、界面资源等版权归希沃（CVTE）所有，本仓库不包含这些文件；补丁仅提供字节级修改规则，供个人学习与互操作研究使用。
- 历史版本下载页仅展示官方/公开接口提供的下载链接，安装包版权归原厂商所有。
'''
io.open(p, 'w', encoding='utf-8').write(s)
print('root README updated')

# ================= 应用 README =================
p = BASE + r'\InspireCameraTools\README.md'
s = io.open(p, encoding='utf-8').read()

s = s.replace(
    '| **一键相机** | 监听展台机身补光灯按键（HID 帧 `BB CC 05` / `BB CC 02`），触发时通过 Windows UI Automation 直接点击 EasiCamera 的「拍照」按钮（与机身拍照键最终执行同一 `ECCommands.CaptureImage`，无需键盘快捷键、不写 HID）。支持 800ms 防抖与开机自启（后台模式），页面可「检测拍照按钮」诊断。 |',
    '| **一键相机** | 监听展台机身补光灯按键（HID 帧 `BB CC 05` / `BB CC 02`）；**优先通过 EasiCamera 内部 `.NET Remoting` 通道模拟机身拍照键 `Key5`**（与 Guardian 转发按键同一路径，需先启用通信模块 1 字节补丁并重启 EasiCamera），未启用时回退 Windows UI Automation 点击「拍照」按钮。支持 800ms 防抖、开机自启（后台模式）、补丁启用/恢复与「检测拍照按钮」诊断。 |',
)

old = '''### 一键相机使用说明

1. 连接希沃展台并打开 EasiCamera 拍照界面（保持 EasiCamera 在前台）；
2. 打开「一键相机」开关（可同时开启开机自启）；
3. 按下展台机身上的补光灯按键即可触发目标按键完成拍照。

注意：同一按键 800ms 内只触发一次；若 EasiCamera/Guardian 同时占用展台 HID，可能收不到输入帧。'''
new = '''### 一键相机使用说明

1. 连接希沃展台并打开 EasiCamera（连接展台后进入拍照界面）；
2. 在「一键相机」页的「机身拍照键模拟（推荐）」中点「启用/修复」，按提示退出 EasiCamera 后打补丁，
   打完重启 EasiCamera（补丁自动备份，可「恢复原版通信模块」）；
3. 打开「一键相机」开关（可同时开启开机自启）；
4. 按下展台机身上的补光灯按键即可触发拍照：日志会显示「已模拟机身拍照键 Key5」；
   若补丁未启用/未重启/无展台，则自动回退 UI 自动化并在日志中注明原因。

说明：

- 机身键模拟通过 EasiCamera 内部 IPC 发送 `Key5`（Guardian 转发机身拍照键的同一入口），不依赖窗口焦点；
- 同一按键 800ms 内只触发一次（防抖）；
- HID 只读监听，不占设备，不受 EasiCamera/Guardian 同时读取影响。'''
assert old in s
s = s.replace(old, new, 1)

s = s.replace(
    '- 一键相机通过注入键盘事件实现，仅在 EasiCamera 前台且处于拍照界面时有效。',
    '- 一键相机默认回退的 UI 自动化在 EasiCamera 窗口状态变化时可能不稳定；建议启用「机身拍照键模拟」补丁（需重启 EasiCamera）。',
)

s += '''

---

## 许可证

本应用（亿方展台管家 / InspireCameraTools）以 **GNU General Public License v3.0（GPL-3.0）** 发布，全文见仓库根目录 `LICENSE`。
`seewo-easicamera-analysis/` 上游分析内容为 MIT，保留署名；希沃 EasiCamera 程序文件版权归希沃（CVTE）所有，本仓库不包含这些文件。
'''
io.open(p, 'w', encoding='utf-8').write(s)
print('app README updated')

# ================= settings 关于卡片：加入 GPL 行 =================
p = BASE + r'\InspireCameraTools\app\settings_page.py'
s = io.open(p, encoding='utf-8').read()
old = '''        tk.Label(
            text_box,
            text="提供一键补丁、HID 灯控调试、历史版本下载、自动更新防护与一键相机等功能。",
            bg=theme.WHITE,
            fg=theme.MUTED,
            font=theme.font(10),
            anchor="w",
        ).pack(anchor="w", pady=(2, 0))'''
new = '''        tk.Label(
            text_box,
            text="提供一键补丁、HID 灯控调试、历史版本下载、自动更新防护与一键相机等功能。",
            bg=theme.WHITE,
            fg=theme.MUTED,
            font=theme.font(10),
            anchor="w",
        ).pack(anchor="w", pady=(2, 0))
        tk.Label(
            text_box,
            text="开源协议：GNU General Public License v3.0（GPL-3.0）",
            bg=theme.WHITE,
            fg=theme.MUTED,
            font=theme.font(9),
            anchor="w",
        ).pack(anchor="w", pady=(2, 0))'''
assert old in s
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('settings about license line added')
