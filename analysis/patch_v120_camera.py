import io

p = r'D:\开发\SeewoCamera\InspireCameraTools\app\camera_page.py'
s = io.open(p, encoding='utf-8').read()

# ---- 模块说明 / 导入 / 常量 ----
s = s.replace('''"""一键相机页：按下展台机身补光灯按键 → 自动触发 EasiCamera 拍照。

原理：后台监听展台 HID 输入帧 ``BB CC 05``（机身补光灯按键通知）或 ``BB CC 02``
（灯状态变化），触发时**通过 UI Automation 调用 EasiCamera 的「拍照」按钮**
（``ECCommands.CaptureImage``，与按机身拍照键执行的同一命令），不发送键盘快捷键、
不写入 HID、不与希沃进程抢设备；也不再发送任何键盘快捷键。
无展台时允许开启，监听会等待设备接入。
"""''','''"""一键相机页：按下展台机身补光灯按键 → 自动触发 EasiCamera 拍照。

触发通道（按优先级）：

1. **模拟机身拍照键（推荐）**：给 EasiCamera 的 ``EasiCamera.Communication.dll`` 打 1 字节补丁，
   解除 ``RemotingNotifyCamera`` 的 25 秒通知门控；随后通过 EasiCamera 进程内的 ``.NET Remoting``
   通道发送 ``Key5``，与 Guardian 转发机身拍照键走**完全相同**的代码路径
   （``HandleCameraHidMessage`` → ``ECCommands.CaptureImage``），不依赖窗口焦点/UIA 树；
2. **UI 自动化（备用）**：未打补丁/未重启/无展台时回退为 UIA 点击「拍照」按钮。

HID 只做只读监听（``BB CC 05`` / ``BB CC 02``），不写设备、不抢设备；
无展台时允许开启，监听会等待设备接入。
"""''')

s = s.replace('from core import capture_trigger, hid, settings, startup',
              'from core import capture_trigger, hid, remote_key, settings, startup')

s = s.replace('''    title = "一键相机"
    subtitle = "展台机身补光灯按键 → 自动触发 EasiCamera 拍照（UI 自动化，等效机身拍照键）"''','''    title = "一键相机"
    subtitle = "展台机身补光灯按键 → 模拟机身拍照键触发 EasiCamera 拍照（IPC 优先，UIA 回退）"''')

s = s.replace('''    "3. 按下展台机身上的补光灯按键，程序会通过 UI 自动化点击 EasiCamera 的「拍照」按钮完成拍照。\\n\\n"
    "说明：\\n"
    "· 触发的是 EasiCamera 自己的拍照命令（与机身拍照键最终执行的动作一致），不是键盘快捷键；\\n"
    "· 期间若 EasiCamera 未运行或不在拍照界面，日志会提示「未找到 EasiCamera 窗口/拍照按钮」；\\n"
    "· 同一按键 800ms 内只触发一次（防抖），避免连拍；\\n"
    "· 找不到按钮时可点「检测拍照按钮」查看诊断信息，或确认 EasiCamera 处于拍照界面后重试。"''','''    "3. 按下展台机身上的补光灯按键，程序会触发 EasiCamera 拍照。\\n\\n"
    "两种触发通道：\\n"
    "· 推荐：在下方「机身拍照键模拟」中点「启用/修复」，给 EasiCamera 打补丁并重启软件；\\n"
    "  之后程序通过 EasiCamera 内部通道发送 Key5（与 Guardian 转发机身拍照键同一路径），稳定可靠；\\n"
    "· 备用：未启用补丁时，回退 UI 自动化点击 EasiCamera「拍照」按钮（窗口状态变化时可能失败）。\\n\\n"
    "说明：\\n"
    "· 不发送键盘快捷键、不写 HID，不受希沃进程占用影响；\\n"
    "· 同一按键 800ms 内只触发一次（防抖），避免连拍；\\n"
    "· 补丁只改通信模块的 1 个字节，自动备份，可在本页「恢复原版通信模块」回滚。"''')

# ---- __init__ 增加状态缓存 ----
s = s.replace('''        self._debounce_ms = int(settings.get("camera_debounce_ms") or 800)
        super().__init__(master, app)''','''        self._debounce_ms = int(settings.get("camera_debounce_ms") or 800)
        self._remote_state: remote_key.RemoteKeyState | None = None
        super().__init__(master, app)''')

# ---- 状态卡：在说明文字后增加「机身拍照键模拟」区域 ----
old = '''        tk.Frame(card.body, bg=theme.BORDER, height=1).pack(fill="x", pady=theme.px(10))
        tk.Label(
            card.body,
            text=INSTRUCTIONS,'''
new = '''        tk.Frame(card.body, bg=theme.BORDER, height=1).pack(fill="x", pady=theme.px(10))
        remote_box = tk.Frame(card.body, bg=theme.WHITE)
        remote_box.pack(fill="x")
        tk.Label(
            remote_box,
            text="机身拍照键模拟（推荐）",
            bg=theme.WHITE,
            fg=theme.TEXT,
            font=theme.font(11, "bold"),
            anchor="w",
        ).pack(fill="x")
        self._remote_hint = tk.Label(
            remote_box,
            text="正在检测…",
            bg=theme.WHITE,
            fg=theme.MUTED,
            font=theme.font(9),
            anchor="w",
            justify="left",
            wraplength=theme.px(620),
        )
        self._remote_hint.pack(fill="x", pady=(theme.px(4), theme.px(8)))
        remote_buttons = tk.Frame(remote_box, bg=theme.WHITE)
        remote_buttons.pack(fill="x")
        self._remote_patch_button = tb.Button(
            remote_buttons,
            text="启用/修复机身拍照键模拟",
            bootstyle="primary-outline",
            command=self._on_remote_patch_click,
            cursor="hand2",
        )
        self._remote_patch_button.pack(side="left")
        self._remote_restore_button = tb.Button(
            remote_buttons,
            text="恢复原版通信模块",
            bootstyle="secondary-outline",
            command=self._on_remote_restore_click,
            cursor="hand2",
        )
        self._remote_restore_button.pack(side="left", padx=(theme.px(8), 0))

        tk.Frame(card.body, bg=theme.BORDER, height=1).pack(fill="x", pady=theme.px(10))
        tk.Label(
            card.body,
            text=INSTRUCTIONS,'''
assert old in s
s = s.replace(old, new, 1)

s = s.replace('''        self._status_values["trigger"].configure(text="模拟机身拍照键（UIA）")''',
              '''        self._status_values["trigger"].configure(text="检测中…")''')

# ---- on_show / start_camera：刷新状态 ----
s = s.replace('''    def on_show(self) -> None:
        self._run_badge.set("运行中" if self._enabled else "已停止", "success" if self._enabled else "secondary")
        self._autostart_var.set(startup.is_autostart_enabled())
        self._refresh_autostart_hint()''','''    def on_show(self) -> None:
        self._run_badge.set("运行中" if self._enabled else "已停止", "success" if self._enabled else "secondary")
        self._autostart_var.set(startup.is_autostart_enabled())
        self._refresh_autostart_hint()
        self._refresh_remote_state()''')

s = s.replace('''        self._log.log(
            f"拍照触发：UI 自动化点击 EasiCamera「拍照」按钮（防抖 {self._debounce_ms} ms）",
            "info",
        )''','''        self._log.log(
            f"拍照触发：优先模拟机身拍照键（IPC Key5），未启用补丁时回退 UI 自动化（防抖 {self._debounce_ms} ms）",
            "info",
        )
        self._refresh_remote_state()''')

# ---- _do_trigger：IPC 优先，UIA 回退 ----
old_trigger = '''    def _do_trigger(self, frame: hid.FrameInfo) -> None:
        """后台线程：通过 UI 自动化触发 EasiCamera 拍照按钮。"""
        try:
            result = capture_trigger.trigger_capture()
        except capture_trigger.CaptureTriggerError as exc:
            result = capture_trigger.TriggerResult(ok=False, message=f"拍照触发助手不可用：{exc}")
        except Exception as exc:  # noqa: BLE001
            result = capture_trigger.TriggerResult(ok=False, message=f"拍照触发异常：{exc}")

        def _report() -> None:
            try:
                if result.ok:
                    self._trigger_count += 1
                    self._status_values["count"].configure(text=str(self._trigger_count))
                    name = (result.element or {}).get("name") or (result.element or {}).get("automationId") or "拍照按钮"
                    self._log.log(
                        f"检测到机身灯光按键（{frame.description}）→ 已点击 EasiCamera「{name}」"
                        f"（{result.method or 'UIA'}，第 {self._trigger_count} 次）",
                        "success",
                    )
                    self.set_status(f"已触发拍照（第 {self._trigger_count} 次）", "success", 2500)
                    return
                self._log.log(f"拍照触发失败：{result.message}", "error")
                self.set_status(f"拍照触发失败：{result.message}", "error", 4000)
            finally:
                self._triggering = False

        self._ui(_report)'''
new_trigger = '''    def _do_trigger(self, frame: hid.FrameInfo) -> None:
        """后台线程：优先模拟机身拍照键（IPC Key5），不可用时回退 UI 自动化。"""
        fallback_reason = ""
        result: capture_trigger.TriggerResult | None = None
        try:
            result = remote_key.trigger_capture()
        except Exception as exc:  # noqa: BLE001
            fallback_reason = f"机身键通道异常：{exc.__class__.__name__}: {exc}"
            result = None
        if result is None or not result.ok:
            fallback_reason = fallback_reason or (getattr(result, "message", "") or "机身键通道未启用")
            try:
                result = capture_trigger.trigger_capture()
                result.raw = dict(result.raw or {})
                result.raw["fallback_reason"] = fallback_reason
                result.raw["fallback_from"] = "remote-key"
            except capture_trigger.CaptureTriggerError as exc:
                result = capture_trigger.TriggerResult(
                    ok=False, method="uia", message=f"拍照触发助手不可用：{exc}"
                )
            except Exception as exc:  # noqa: BLE001
                result = capture_trigger.TriggerResult(ok=False, method="uia", message=f"拍照触发异常：{exc}")

        def _report() -> None:
            try:
                if result.ok:
                    self._trigger_count += 1
                    self._status_values["count"].configure(text=str(self._trigger_count))
                    if result.method == "remote-key":
                        model = (result.element or {}).get("model") or "展台"
                        self._log.log(
                            f"检测到机身灯光按键（{frame.description}）→ 已模拟机身拍照键 Key5"
                            f"（{model}，第 {self._trigger_count} 次）",
                            "success",
                        )
                    else:
                        name = (
                            (result.element or {}).get("name")
                            or (result.element or {}).get("automationId")
                            or "拍照按钮"
                        )
                        reason = str((result.raw or {}).get("fallback_reason") or "")
                        reason_text = f"；机身键未用：{reason}" if reason else ""
                        self._log.log(
                            f"检测到机身灯光按键（{frame.description}）→ 已点击 EasiCamera「{name}」"
                            f"（UI 自动化回退{reason_text}，第 {self._trigger_count} 次）",
                            "warning",
                        )
                    self.set_status(f"已触发拍照（第 {self._trigger_count} 次）", "success", 2500)
                    return
                self._log.log(f"拍照触发失败：{result.message}", "error")
                self.set_status(f"拍照触发失败：{result.message}", "error", 4000)
            finally:
                self._triggering = False

        self._ui(_report)'''
assert old_trigger in s
s = s.replace(old_trigger, new_trigger, 1)

# ---- 新增远程补丁相关方法（插到 _on_probe_click 之前） ----
anchor = '''    def _on_probe_click(self) -> None:'''
remote_methods = '''    # ------------------------------------------------------------------
    # 机身拍照键模拟（Communication.dll 门控补丁）
    # ------------------------------------------------------------------
    def _refresh_remote_state(self) -> None:
        def _worker() -> None:
            try:
                state = remote_key.detect()
            except Exception:  # noqa: BLE001
                log.debug("检测机身拍照键补丁状态失败", exc_info=True)
                return
            self._ui(lambda: self._apply_remote_state(state))

        threading.Thread(target=_worker, name="remote-key-state", daemon=True).start()

    def _apply_remote_state(self, state: remote_key.RemoteKeyState) -> None:
        self._remote_state = state
        try:
            self._status_values["trigger"].configure(text=state.trigger_mode_text)
            self._remote_hint.configure(text=self._remote_hint_text(state))
            patched = state.state == "patched"
            self._remote_restore_button.configure(state="normal" if patched else "disabled")
            if state.state == "patched":
                self._remote_patch_button.configure(state="disabled", text="机身拍照键模拟已启用")
            elif state.state == "original":
                self._remote_patch_button.configure(state="normal", text="启用机身拍照键模拟")
            else:
                self._remote_patch_button.configure(state="disabled", text="启用/修复机身拍照键模拟")
        except tk.TclError:
            pass

    @staticmethod
    def _remote_hint_text(state: remote_key.RemoteKeyState) -> str:
        if state.state == "missing":
            return "未找到 EasiCamera 安装目录：请先在「设置与关于」页选择安装目录，或先安装/解包 EasiCamera。"
        if state.state == "unsupported":
            return f"当前版本（{state.version or '未知'}）暂不支持该补丁；一键相机将继续使用 UI 自动化（可能不稳定）。"
        if state.state == "original":
            return (
                "未启用：当前使用 UI 自动化点击「拍照」按钮，可能因窗口状态变化而失败。"
                "启用后通过 EasiCamera 内部通道模拟机身拍照键，可靠性更高（需重启 EasiCamera）。"
            )
        if state.pending_restart:
            return "补丁已写入。请完全退出并重新打开 EasiCamera（含后台进程）后生效；重启前仍回退 UI 自动化。"
        if state.running:
            return "已启用：将直接通过 EasiCamera 内部通道模拟机身拍照键（Key5），不依赖窗口焦点/界面状态。"
        return "已启用；打开 EasiCamera 并连接展台后即可使用。"

    def _on_remote_patch_click(self) -> None:
        if not common.ask_yes_no(
            self,
            "启用机身拍照键模拟",
            "将修改 EasiCamera 的 EasiCamera.Communication.dll（1 字节补丁，自动备份原文件，可一键恢复）。\\n\\n"
            "作用：解除 EasiCamera 内部 25 秒通知门控，让一键相机能模拟机身拍照键（Key5）触发拍照。\\n"
            "注意：请先完全退出 EasiCamera；应用补丁后必须重启 EasiCamera 才生效。\\n\\n继续？",
        ):
            return
        try:
            self._remote_patch_button.configure(state="disabled")
        except tk.TclError:
            pass
        self._log.log("正在应用机身拍照键补丁…", "info")

        def _worker() -> None:
            result = remote_key.apply_patch()

            def _report() -> None:
                try:
                    if result.get("ok"):
                        message = str(result.get("message") or "机身拍照键补丁已启用")
                        self._log.log(message, "success")
                        backup_dir = result.get("backup_dir")
                        if backup_dir:
                            self._log.log(f"原文件已备份到：{backup_dir}", "muted")
                        self.set_status(message, "success", 5000)
                    else:
                        message = str(result.get("message") or "未知错误")
                        self._log.log(f"启用机身拍照键模拟失败：{message}", "error")
                        self.set_status("启用失败（详见日志）", "error", 4000)
                        common.show_warning(self, "启用失败", message)
                finally:
                    self._refresh_remote_state()

            self._ui(_report)

        threading.Thread(target=_worker, name="remote-key-apply", daemon=True).start()

    def _on_remote_restore_click(self) -> None:
        if not common.ask_yes_no(
            self,
            "恢复原版通信模块",
            "将把 EasiCamera.Communication.dll 恢复为原版（同样自动备份当前文件）。\\n"
            "恢复后一键相机回到 UI 自动化触发，需要重启 EasiCamera 生效。\\n\\n继续？",
        ):
            return
        try:
            self._remote_restore_button.configure(state="disabled")
        except tk.TclError:
            pass
        self._log.log("正在恢复原版 Communication.dll…", "info")

        def _worker() -> None:
            result = remote_key.restore_patch()

            def _report() -> None:
                try:
                    if result.get("ok"):
                        message = str(result.get("message") or "已恢复")
                        self._log.log(message, "success")
                        self.set_status(message, "success", 4000)
                    else:
                        message = str(result.get("message") or "未知错误")
                        self._log.log(f"恢复失败：{message}", "error")
                        common.show_warning(self, "恢复失败", message)
                finally:
                    self._refresh_remote_state()

            self._ui(_report)

        threading.Thread(target=_worker, name="remote-key-restore", daemon=True).start()

    def _on_probe_click(self) -> None:'''
assert anchor in s
s = s.replace(anchor, remote_methods, 1)

io.open(p, 'w', encoding='utf-8').write(s)
print('camera_page patched')
