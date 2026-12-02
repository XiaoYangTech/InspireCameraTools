"""一键相机页：按下展台机身补光灯按键 → 自动触发 EasiCamera 拍照。

触发通道（按优先级）：

1. **模拟机身拍照键（推荐）**：给 EasiCamera 打两处等长 IL 补丁——
   ``EasiCamera.Communication.dll`` 解除 ``RemotingNotifyCamera`` 的 25 秒通知门控，
   ``EasiCamera.Business.dll`` 解除 ``HandleCameraHidMessage`` 开头「HID 已注册就直接 return」
   的门控（EasiCamera 正常打开展台 HID 时该门控为真，Remoting 通知会被静默丢弃）；
   随后通过 ``.NET Remoting`` 发送 ``Key5``，与 Guardian 转发机身拍照键走**完全相同**的代码路径
   （``HandleCameraHidMessage`` → ``ECCommands.CaptureImage``），不依赖窗口焦点/UIA 树；
2. **UI 自动化（备用）**：未打补丁/未重启/未确认到新照片时回退为 UIA 点击「拍照」按钮。

HID 只做只读监听（``BB CC 05`` / ``BB CC 02``），不写设备、不抢设备；
无展台时允许开启，监听会等待设备接入。
"""

from __future__ import annotations

import logging
import threading
import time
import tkinter as tk

import ttkbootstrap as tb

from core import camera_doctor, capture_trigger, hid, remote_key, settings, startup, sysinfo, window_capture

from . import common, theme
from .base_page import BasePage

log = logging.getLogger(__name__)

#: 触发一键相机的 HID 帧类型
TRIGGER_KINDS = ("led", "led_key")

INSTRUCTIONS = (
    "使用说明：\n"
    "1. 连接希沃展台并打开 EasiCamera；\n"
    "2. 建议先在下方启用「机身拍照键模拟」（打补丁后重启 EasiCamera）；\n"
    "3. 打开上方「一键相机」开关，按机身补光灯键即可拍照。"
)


class CameraPage(BasePage):
    """一键相机页面。"""

    title = "一键相机"
    subtitle = "展台机身补光灯按键 → 模拟机身拍照键触发 EasiCamera 拍照（IPC 优先，UIA 回退）"
    icon = "camera"

    def __init__(self, master: tk.Misc, app) -> None:
        self._monitor: hid.HidMonitor | None = None
        self._enabled = False
        self._syncing = False
        self._last_trigger = 0.0
        self._trigger_count = 0
        self._triggering = False
        self._debounce_ms = int(settings.get("camera_debounce_ms") or 800)
        self._remote_state: remote_key.RemoteKeyState | None = None
        super().__init__(master, app)

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------
    def build_body(self) -> None:
        self.body.grid_columnconfigure(0, weight=1)
        self.body.grid_rowconfigure(1, weight=1)
        self._build_switch_card()
        content = tk.Frame(self.body, bg=theme.PAGE_BG)
        content.grid(row=1, column=0, sticky="nsew")
        content.grid_columnconfigure(0, weight=3, uniform="cam-cols")
        content.grid_columnconfigure(1, weight=2, uniform="cam-cols")
        content.grid_rowconfigure(0, weight=1)
        self._build_status_card(content)
        self._build_log_card(content)

    def _build_switch_card(self) -> None:
        card = common.Card(
            self.body,
            title="开关与目标按键",
            subtitle="设置会自动保存；开机自启通过 HKCU Run 注册，命令带 --background 参数",
            icon="camera",
        )
        card.grid(row=0, column=0, sticky="ew", pady=(0, theme.px(12)))

        switch_row = tk.Frame(card.body, bg=theme.WHITE)
        switch_row.pack(fill="x")
        self._enabled_var = tk.BooleanVar(value=False)
        self._switch = tb.Checkbutton(
            switch_row,
            text="一键相机",
            variable=self._enabled_var,
            bootstyle="round-toggle",
            command=self._on_switch_toggled,
            cursor="hand2",
        )
        self._switch.pack(side="left")
        self._switch_desc = tk.Label(
            switch_row,
            text="关闭状态",
            bg=theme.WHITE,
            fg=theme.MUTED,
            font=theme.font(10),
            anchor="w",
        )
        self._switch_desc.pack(side="left", padx=(theme.px(12), 0))
        self._run_badge = common.Badge(switch_row, text="已停止", kind="secondary")
        self._run_badge.pack(side="right")

        options = tk.Frame(card.body, bg=theme.WHITE)
        options.pack(fill="x", pady=(theme.px(14), 0))
        # 防抖
        tk.Label(options, text="防抖(ms)", bg=theme.WHITE, fg=theme.MUTED, font=theme.font(10)).pack(
            side="left", padx=(0, theme.px(6))
        )
        self._debounce_var = tk.IntVar(value=self._debounce_ms)
        debounce_spin = tb.Spinbox(
            options,
            from_=100,
            to=3000,
            increment=100,
            textvariable=self._debounce_var,
            width=6,
            bootstyle="secondary",
            command=self._on_debounce_changed,
        )
        debounce_spin.pack(side="left", padx=(0, theme.px(18)))
        debounce_spin.bind("<FocusOut>", lambda _e: self._on_debounce_changed())
        # 开机自启
        self._autostart_var = tk.BooleanVar(value=startup.is_autostart_enabled())
        self._autostart_switch = tb.Checkbutton(
            options,
            text="开机自启（后台运行）",
            variable=self._autostart_var,
            bootstyle="round-toggle",
            command=self._on_autostart_toggled,
            cursor="hand2",
        )
        self._autostart_switch.pack(side="left")
        self._probe_button = tb.Button(
            options,
            text="检测拍照按钮",
            bootstyle="outline-secondary",
            command=self._on_probe_click,
            cursor="hand2",
        )
        self._probe_button.pack(side="left", padx=(theme.px(18), 0))
        self._doctor_button = tb.Button(
            options,
            text="拍照诊断",
            bootstyle="outline-secondary",
            command=self._on_doctor_click,
            cursor="hand2",
        )
        self._doctor_button.pack(side="left", padx=(theme.px(8), 0))
        self._autostart_hint = tk.Label(
            card.body,
            text="",
            bg=theme.WHITE,
            fg=theme.MUTED,
            font=theme.font(9),
            anchor="w",
            justify="left",
            wraplength=theme.px(940),
        )
        self._autostart_hint.pack(fill="x", pady=(theme.px(8), 0))
        self._refresh_autostart_hint()

    def _build_status_card(self, parent: tk.Misc) -> None:
        card = common.Card(parent, title="运行状态", subtitle="", icon="hid")
        card.grid(row=0, column=0, sticky="nsew", padx=(0, theme.px(14)))

        grid = tk.Frame(card.body, bg=theme.WHITE)
        grid.pack(fill="x")
        self._status_values: dict[str, tk.Label | common.Badge] = {}
        items = [
            ("state", "运行状态"),
            ("connection", "展台连接"),
            ("trigger", "拍照触发方式"),
            ("count", "已触发次数"),
        ]
        for index, (key, label_text) in enumerate(items):
            row, col = divmod(index, 2)
            cell = tk.Frame(grid, bg=theme.WHITE)
            cell.grid(row=row, column=col, sticky="w", padx=(0, theme.px(20)), pady=theme.px(5))
            tk.Label(cell, text=label_text, bg=theme.WHITE, fg=theme.MUTED, font=theme.font(10)).pack(anchor="w")
            if key in ("state", "connection"):
                value_widget = common.Badge(cell, text="—", kind="secondary")
                value_widget.pack(anchor="w", pady=(theme.px(2), 0))
            else:
                value_widget = tk.Label(
                    cell, text="—", bg=theme.WHITE, fg=theme.TEXT, font=theme.font(12, "bold"), anchor="w"
                )
                value_widget.pack(anchor="w", pady=(theme.px(2), 0))
            self._status_values[key] = value_widget

        tk.Frame(card.body, bg=theme.BORDER, height=1).pack(fill="x", pady=theme.px(10))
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
            text=INSTRUCTIONS,
            bg=theme.WHITE,
            fg=theme.MUTED,
            font=theme.font(10),
            anchor="w",
            justify="left",
            wraplength=theme.px(620),
        ).pack(fill="x")
        self._status_values["trigger"].configure(text="检测中…")

    def _build_log_card(self, parent: tk.Misc) -> None:
        card = common.Card(parent, title="监听日志", subtitle="HID 监听、拍照触发与诊断记录", icon="download")
        card.grid(row=0, column=1, sticky="nsew")
        if card.header_right is not None:
            tb.Button(
                card.header_right, text="清空", bootstyle="link", command=lambda: self._log.clear(), cursor="hand2"
            ).pack(side="right")
        self._log = common.LogText(card.body, height=20, max_lines=1500)
        self._log.pack(fill="both", expand=True)
        self._log.log("一键相机尚未开启。", "muted")

    # ------------------------------------------------------------------
    # 生命周期
    # ------------------------------------------------------------------
    def on_show(self) -> None:
        self._run_badge.set("运行中" if self._enabled else "已停止", "success" if self._enabled else "secondary")
        self._autostart_var.set(startup.is_autostart_enabled())
        self._refresh_autostart_hint()
        self._refresh_remote_state()

    def on_hide(self) -> None:
        # 页面隐藏时保持后台监听（关闭开关才会停止）
        pass

    def on_close(self) -> None:
        self._stop_monitor()
        try:
            self.app.set_camera_indicator(False)
        except Exception:  # noqa: BLE001
            pass

    # ------------------------------------------------------------------
    # 开关逻辑
    # ------------------------------------------------------------------
    def _on_switch_toggled(self) -> None:
        if self._syncing:
            return
        want_enabled = bool(self._enabled_var.get())
        if want_enabled:
            self.start_camera()
        else:
            self.stop_camera()

    def _set_switch(self, enabled: bool) -> None:
        self._syncing = True
        try:
            self._enabled_var.set(enabled)
        finally:
            self._syncing = False

    def start_camera(self, auto: bool = False) -> None:
        """开启一键相机（无展台时也允许开启，监听线程会等待设备接入）。"""
        if self._enabled and self._monitor is not None and self._monitor.running:
            self._set_switch(True)
            self._update_running_state(True)
            return
        monitor = self._ensure_monitor()
        monitor.heartbeat_reply = True
        monitor.start()
        self._enabled = True
        self._set_switch(True)
        try:
            settings.set("camera_enabled", True)
        except Exception:  # noqa: BLE001
            pass
        try:
            self.app.set_camera_indicator(True)
        except Exception:  # noqa: BLE001
            pass
        self._update_running_state(True)
        if auto:
            self._log.log("检测到上次已开启一键相机，已自动恢复后台监听。", "primary")
        else:
            self._log.log("一键相机已开启，开始监听展台 HID 输入帧…", "primary")
        self._log.log(
            f"拍照触发：优先模拟机身拍照键（IPC Key5），未启用补丁时回退 UI 自动化（防抖 {self._debounce_ms} ms）",
            "info",
        )
        self._refresh_remote_state()
        self.set_status("一键相机已开启", "success", 3000)

    def stop_camera(self) -> None:
        if not self._enabled and not (self._monitor and self._monitor.running):
            self._set_switch(False)
            return
        self._stop_monitor()
        self._enabled = False
        self._set_switch(False)
        try:
            settings.set("camera_enabled", False)
        except Exception:  # noqa: BLE001
            pass
        try:
            self.app.set_camera_indicator(False)
        except Exception:  # noqa: BLE001
            pass
        self._update_running_state(False)
        self._log.log("一键相机已关闭，停止监听。", "muted")
        self.set_status("一键相机已关闭", "info", 3000)

    def _stop_monitor(self) -> None:
        if self._monitor is not None and self._monitor.running:
            self._monitor.stop(timeout=1.5)

    def _update_running_state(self, running: bool) -> None:
        try:
            self._run_badge.set("运行中" if running else "已停止", "success" if running else "secondary")
            self._status_values["state"].set("运行中" if running else "已停止", "success" if running else "secondary")
            self._switch_desc.configure(
                text="正在监听展台按键（页面可切换，后台继续工作）" if running else "关闭状态"
            )
        except tk.TclError:
            pass

    # ------------------------------------------------------------------
    # 监听器
    # ------------------------------------------------------------------
    def _ensure_monitor(self) -> hid.HidMonitor:
        if self._monitor is None:
            self._monitor = hid.HidMonitor(
                on_frame=self._on_frame,
                on_log=self._on_log,
                on_connection=self._on_connection,
                heartbeat_reply=True,
            )
        return self._monitor

    def _on_log(self, message: str) -> None:
        self._ui(lambda: self._log.log(message, "info"))

    def _on_connection(self, connected: bool, devices: list[hid.HidDeviceInfo]) -> None:
        def _update() -> None:
            if connected:
                names = "、".join(device.model for device in devices[:2]) or "展台"
                self._status_values["connection"].set(f"已连接 · {names}", "success")
                self._log.log(f"展台已连接：{names}", "success")
            else:
                self._status_values["connection"].set("未连接（等待接入）", "warning")
                self._log.log("展台未连接，等待设备接入…", "warning")

        self._ui(_update)

    def _on_frame(self, frame: hid.FrameInfo) -> None:
        if frame.kind not in TRIGGER_KINDS:
            return
        self._ui(lambda: self._handle_trigger_frame(frame))

    def _handle_trigger_frame(self, frame: hid.FrameInfo) -> None:
        if not self._enabled:
            return
        now = time.monotonic()
        elapsed_ms = (now - self._last_trigger) * 1000.0
        if self._last_trigger and elapsed_ms < self._debounce_ms:
            self._log.log(
                f"检测到灯光按键变化帧，但距上次触发 {elapsed_ms:.0f}ms < 防抖 {self._debounce_ms}ms，已忽略",
                "muted",
            )
            return
        if self._triggering:
            self._log.log("上一次拍照触发尚未完成，本次忽略", "muted")
            return
        self._last_trigger = now
        self._triggering = True
        worker = threading.Thread(target=self._do_trigger, args=(frame,), name="capture-trigger", daemon=True)
        worker.start()

    def _do_trigger(self, frame: hid.FrameInfo) -> None:
        """后台线程：优先模拟机身拍照键（IPC Key5），未确认到照片时回退 UI 自动化。"""
        started = time.monotonic()
        log.info("灯键触发：%s", frame.description)
        fallback_reason = ""
        result: capture_trigger.TriggerResult | None = None
        try:
            result = remote_key.trigger_capture(confirm_timeout=1.2)
            log.info(
                "Key5 结果：ok=%s method=%s message=%s 用时 %.2fs",
                result.ok, result.method, result.message, time.monotonic() - started,
            )
        except Exception as exc:  # noqa: BLE001
            fallback_reason = f"机身键通道异常：{exc.__class__.__name__}: {exc}"
            result = None
        if result is None or not result.ok:
            fallback_reason = fallback_reason or (getattr(result, "message", "") or "机身键通道未启用")
            log.info("回退 UIA：%s", fallback_reason)
            before = remote_key.photo_snapshot()
            uia_started = time.monotonic()
            photo = None
            try:
                # 先试缓存坐标（毫秒级）；首次或缓存失效时才走完整 UIA，并限时 2.5s
                result = capture_trigger.trigger_capture(timeout=2.5)
                log.info(
                    "UIA 结果：ok=%s method=%s 用时 %.2fs message=%s",
                    result.ok, result.method, time.monotonic() - uia_started, result.message,
                )
                result.raw = dict(result.raw or {})
                result.raw["fallback_reason"] = fallback_reason
                result.raw["fallback_from"] = "remote-key"
                if result.ok:
                    photo = remote_key.wait_for_new_photo(before, 1.5)
                    if not photo and result.method == "uia-cached-click":
                        log.info("缓存坐标未拍到照片，改走完整 UIA 重试")
                        result = capture_trigger.trigger_capture(timeout=5.0, force_full=True)
                        result.raw = dict(result.raw or {})
                        result.raw["fallback_reason"] = fallback_reason
                        result.raw["fallback_from"] = "remote-key"
                        if result.ok:
                            photo = remote_key.wait_for_new_photo(before, 1.5)
            except capture_trigger.CaptureTriggerError as exc:
                result = capture_trigger.TriggerResult(
                    ok=False, method="uia", message=f"拍照触发助手不可用：{exc}"
                )
            except Exception as exc:  # noqa: BLE001
                result = capture_trigger.TriggerResult(ok=False, method="uia", message=f"拍照触发异常：{exc}")

            if not photo:
                # 最后兜底：直接截 EasiCamera 窗口（不依赖相机控制器/内部命令）
                shot = window_capture.capture_window()
                if shot:
                    result = capture_trigger.TriggerResult(
                        ok=True,
                        method="window-capture",
                        message=f"已截取 EasiCamera 窗口画面：{shot}",
                        element={"name": "窗口截图", "path": shot},
                        raw={"photo": shot, "fallback_reason": fallback_reason,
                             "fallback_from": "remote-key"},
                    )
                    photo = shot
                elif result.ok:
                    result.ok = False
                    result.message = (
                        "已点击 EasiCamera「拍照」按钮，但 1.5 秒内没有出现新照片，"
                        "窗口截图也失败：请确认 EasiCamera 窗口可见、展台画面已出图"
                    )
            if photo and result.ok:
                result.raw = dict(result.raw or {})
                result.raw["photo"] = photo

        def _report() -> None:
            try:
                if result.ok:
                    self._trigger_count += 1
                    self._status_values["count"].configure(text=str(self._trigger_count))
                    if result.method == "remote-key":
                        model = (result.element or {}).get("model") or "展台"
                        photo = str((result.raw or {}).get("photo") or "")
                        photo_text = f"，照片：{photo}" if photo else ""
                        self._log.log(
                            f"检测到机身灯光按键（{frame.description}）→ 已模拟机身拍照键 Key5"
                            f"（{model}，第 {self._trigger_count} 次{photo_text}）",
                            "success",
                        )
                    elif result.method == "window-capture":
                        shot_path = str((result.element or {}).get("path") or (result.raw or {}).get("photo") or "")
                        self._log.log(
                            f"检测到机身灯光按键（{frame.description}）→ Key5/UIA 未拍到，"
                            f"已截取 EasiCamera 窗口画面（第 {self._trigger_count} 次）：{shot_path}",
                            "warning",
                        )
                    else:
                        name = (
                            (result.element or {}).get("name")
                            or (result.element or {}).get("automationId")
                            or "拍照按钮"
                        )
                        reason = str((result.raw or {}).get("fallback_reason") or "")
                        reason_text = f"；机身键未用：{reason}" if reason else ""
                        photo = str((result.raw or {}).get("photo") or "")
                        photo_text = f"，照片：{photo}" if photo else ""
                        self._log.log(
                            f"检测到机身灯光按键（{frame.description}）→ 已点击 EasiCamera「{name}」"
                            f"（UI 自动化回退{reason_text}，第 {self._trigger_count} 次{photo_text}）",
                            "warning",
                        )
                    self.set_status(f"已触发拍照（第 {self._trigger_count} 次）", "success", 2500)
                    return
                self._log.log(f"拍照触发失败：{result.message}", "error")
                self.set_status(f"拍照触发失败：{result.message}", "error", 4000)
            finally:
                self._triggering = False
                log.info("本次触发总耗时 %.2fs，结果=%s", time.monotonic() - started, "成功" if getattr(result, "ok", False) else "失败")

        self._ui(_report)

    # ------------------------------------------------------------------
    # 机身拍照键模拟（Communication.dll + Business.dll 双门控补丁）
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
            installed = state.state in ("patched", "partial")
            self._remote_restore_button.configure(state="normal" if installed else "disabled")
            if patched:
                self._remote_patch_button.configure(state="disabled", text="机身拍照键模拟已启用")
            elif state.state == "original":
                self._remote_patch_button.configure(state="normal", text="启用机身拍照键模拟")
            elif state.state == "partial":
                self._remote_patch_button.configure(state="normal", text="修复机身拍照键模拟（补丁不完整）")
            else:
                self._remote_patch_button.configure(state="disabled", text="启用/修复机身拍照键模拟")
        except tk.TclError:
            pass

    @staticmethod
    def _remote_hint_text(state: remote_key.RemoteKeyState) -> str:
        if state.state == "missing":
            return "未找到 EasiCamera 安装目录：请先在「设置与关于」页选择安装目录，或先安装/解包 EasiCamera。"
        if state.state == "unsupported":
            return "启发式未找到可修补的结构（不是版本黑名单）：Communication.dll 的 25 秒门控或 Business.dll 的 HID 已注册门控缺失；一键相机继续使用 UI 自动化。"
        if state.state == "partial":
            return (
                "补丁不完整（Communication 与 Business 需要同时启用）：请点「修复机身拍照键模拟」重新写入，"
                "完成后重启 EasiCamera；修复前回退 UI 自动化。"
            )
        if state.state == "original":
            points = state.patch_points_text if state.offset or state.business_offset else "自动识别"
            return (
                f"未启用（补丁点：{points}）：当前使用 UI 自动化点击「拍照」按钮，可能因窗口状态变化而失败。"
                "启用后会同时解除 Communication.dll 的 25 秒通知门控与 Business.dll 的「HID 已注册就不再处理通知」门控，"
                "通过 EasiCamera 内部通道模拟机身拍照键（需重启 EasiCamera）。"
            )
        if state.pending_restart:
            return "补丁已写入。请完全退出并重新打开 EasiCamera（含后台进程）后生效；重启前仍回退 UI 自动化。"
        if state.running:
            return (
                "已启用：发送 Key5 后会确认真实出现新照片；不依赖窗口焦点。若未拍到，请确认展台处于相机视图"
                "（批注/白板/画面增强时 EasiCamera 会拒绝拍照）。"
            )
        return "已启用；打开 EasiCamera 并连接展台后即可使用。"

    def _on_remote_patch_click(self) -> None:
        if not common.ask_yes_no(
            self,
            "启用机身拍照键模拟",
            "将修改 EasiCamera 的两个文件（各 1 字节等长 IL 补丁，自动备份原文件，可一键恢复）：\n"
            "· EasiCamera.Communication.dll — 解除 25 秒通知门控；\n"
            "· EasiCamera.Business.dll — 解除「EasiCamera 已注册 HID 就丢弃 Remoting 通知」门控"
            "（这是此前“能识别灯键但拍不了照”的根因）。\n\n"
            "作用：让一键相机能通过 EasiCamera 内部通道模拟机身拍照键（Key5），并在拍照后确认新照片落盘。\n"
            "注意：如果 EasiCamera 正在运行，会先自动结束 EasiCamera 与 Guardian（未保存的批注会丢失），"
            "写入补丁后可直接从这里重新启动 EasiCamera。\n\n继续？",
        ):
            return
        try:
            self._remote_patch_button.configure(state="disabled")
        except tk.TclError:
            pass
        if not common.require_admin(
            self, "应用机身拍照键补丁需要写入 EasiCamera 安装目录。", ["--page", self.app._current_key]
        ):
            return
        running = sysinfo.find_easicamera_processes()
        if running:
            if not common.ask_yes_no(
                self,
                "结束 EasiCamera 后打补丁",
                "检测到 EasiCamera 相关进程：" + "、".join(running) + "\n\n"
                "将强制结束它们再写入补丁（未保存的批注会丢失）。继续？",
            ):
                try:
                    self._remote_patch_button.configure(state="normal")
                except tk.TclError:
                    pass
                return
            ok, detail = sysinfo.terminate_easicamera()
            self._log.log(detail if ok else f"结束 EasiCamera 失败：{detail}", "info" if ok else "error")
            if not ok:
                try:
                    self._remote_patch_button.configure(state="normal")
                except tk.TclError:
                    pass
                return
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
                if result.get("ok"):
                    try:
                        main_dir = remote_key.detect().main_dir
                    except Exception:  # noqa: BLE001
                        main_dir = ""
                    if main_dir and common.ask_yes_no(
                        self, "启动 EasiCamera", "补丁已写入。是否立即启动 EasiCamera，让补丁生效？"
                    ):
                        launched, detail = sysinfo.launch_easicamera(main_dir)
                        self._log.log(detail, "info" if launched else "error")

            self._ui(_report)

        threading.Thread(target=_worker, name="remote-key-apply", daemon=True).start()

    def _on_remote_restore_click(self) -> None:
        if not common.ask_yes_no(
            self,
            "恢复原版通信与业务模块",
            "将把 EasiCamera.Communication.dll 与 EasiCamera.Business.dll 恢复为原版（同样自动备份当前文件）。\n"
            "恢复后一键相机回到 UI 自动化触发，需要重启 EasiCamera 生效。\n\n继续？",
        ):
            return
        try:
            self._remote_restore_button.configure(state="disabled")
        except tk.TclError:
            pass
        if not common.require_admin(
            self, "恢复 Communication.dll / Business.dll 需要写入 EasiCamera 安装目录。", ["--page", self.app._current_key]
        ):
            return
        self._log.log("正在恢复原版 Communication.dll 与 Business.dll…", "info")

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

    def _on_probe_click(self) -> None:
        """检测 EasiCamera 拍照按钮是否可被 UI 自动化定位（不实际点击）。"""
        self._log.log("正在检测 EasiCamera 拍照按钮…", "info")
        try:
            self._probe_button.configure(state="disabled")
        except tk.TclError:
            pass

        def _worker() -> None:
            try:
                data = capture_trigger.probe_capture_button()
            except Exception as exc:  # noqa: BLE001
                data = {"ok": False, "error": f"检测失败：{exc}"}

            def _report() -> None:
                try:
                    if data.get("ok"):
                        element = data.get("element") or {}
                        name = element.get("name") or element.get("automationId") or "（无名称）"
                        self._log.log(
                            f"已找到拍照按钮：{name}（type={element.get('type')}，"
                            f"automationId={element.get('automationId')}，method={data.get('method')}）",
                            "success",
                        )
                        self.set_status("拍照按钮检测成功", "success", 3000)
                    else:
                        self._log.log(f"未找到拍照按钮：{data.get('error')}", "warning")
                        self.set_status("未找到拍照按钮（详见日志）", "warning", 4000)
                finally:
                    try:
                        self._probe_button.configure(state="normal")
                    except tk.TclError:
                        pass

            self._ui(_report)

        threading.Thread(target=_worker, name="capture-probe", daemon=True).start()

    def _on_doctor_click(self) -> None:
        """拍照链路诊断：采集补丁/进程/HID/Key5/UIA 状态并保存报告。"""
        if not common.ask_yes_no(
            self,
            "拍照诊断",
            "诊断会真实发送一次「模拟机身拍照键」并检查是否落盘（可能拍下一张照片），"
            "同时探测 UIA 按钮。\n\n结果会写入日志目录的 camera-doctor-*.txt。\n\n继续？",
        ):
            return
        try:
            self._doctor_button.configure(state="disabled")
        except tk.TclError:
            pass
        self._log.log("正在诊断拍照链路（约 2-10 秒）…", "info")

        def _worker() -> None:
            try:
                _data, text, path = camera_doctor.run()
            except Exception as exc:  # noqa: BLE001
                message = f"{exc.__class__.__name__}: {exc}"
                self._ui(lambda: self._report_doctor_error(message))
                return
            self._ui(lambda: self._report_doctor(text, path))

        threading.Thread(target=_worker, name="camera-doctor", daemon=True).start()

    def _report_doctor(self, text: str, path) -> None:
        try:
            for line in text.splitlines()[:40]:
                self._log.log(line, "info")
            self._log.log(f"完整报告：{path}", "success")
            log.info("camera doctor report: %s", path)
            self.set_status("诊断完成（报告已保存）", "success", 5000)
            common.show_info(self, "拍照诊断", f"{text[-1800:]}\n\n报告文件：{path}")
        finally:
            try:
                self._doctor_button.configure(state="normal")
            except tk.TclError:
                pass

    def _report_doctor_error(self, message: str) -> None:
        try:
            self._log.log(f"诊断失败：{message}", "error")
            log.warning("camera doctor failed: %s", message)
            common.show_warning(self, "拍照诊断", message)
        finally:
            try:
                self._doctor_button.configure(state="normal")
            except tk.TclError:
                pass

    def _ui(self, func) -> None:
        common.post_ui(self, func)

    # ------------------------------------------------------------------
    # 设置项
    # ------------------------------------------------------------------
    def _on_debounce_changed(self) -> None:
        try:
            value = int(self._debounce_var.get())
        except (tk.TclError, ValueError):
            return
        value = max(100, min(3000, value))
        if value == self._debounce_ms:
            return
        self._debounce_ms = value
        self._debounce_var.set(value)
        try:
            settings.set("camera_debounce_ms", value)
        except Exception:  # noqa: BLE001
            pass

    def _on_autostart_toggled(self) -> None:
        want = bool(self._autostart_var.get())
        ok, message = startup.set_autostart(want)
        if ok:
            try:
                settings.set("camera_autostart", want)
            except Exception:  # noqa: BLE001
                pass
            self._log.log(message, "success")
            self.set_status(message, "success", 4000)
        else:
            self._autostart_var.set(startup.is_autostart_enabled())
            self._log.log(f"设置开机自启失败：{message}", "error")
            common.show_error(self, "设置开机自启失败", message)
        self._refresh_autostart_hint()

    def _refresh_autostart_hint(self) -> None:
        try:
            registered = startup.is_autostart_enabled()
            if not startup.is_supported():
                text = "当前系统不支持注册表开机自启。"
            elif registered:
                text = f"已注册开机自启：{startup.get_registered_command()}"
            else:
                text = "未注册开机自启；开启后程序会在登录 Windows 时以后台模式启动，并自动恢复一键相机监听。"
            self._autostart_hint.configure(text=text)
        except tk.TclError:
            pass
