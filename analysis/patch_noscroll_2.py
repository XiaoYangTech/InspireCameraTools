import io, re

BASE = r'D:\开发\SeewoCamera\InspireCameraTools'

# ================= D. 设置页：两列布局，一屏显示 =================
p = BASE + r'\app\settings_page.py'
s = io.open(p, encoding='utf-8').read()

old = '''    def build_body(self) -> None:
        self.add_header_button("打开日志目录", self.open_logs_dir, bootstyle="secondary-outline")
        scroll = common.ScrollFrame(self.body, bg=theme.PAGE_BG)
        scroll.pack(fill="both", expand=True)
        content = scroll.inner
        self._install_dirs = sysinfo.find_easicamera_dirs()
        self._build_install_card(content)
        self._build_dirs_card(content)
        self._build_system_card(content)
        self._build_about_card(content)
        self._build_cloud_card(content)
        self._build_disclaimer_card(content)
        tk.Frame(content, bg=theme.PAGE_BG, height=theme.px(8)).pack()'''
new = '''    def build_body(self) -> None:
        self.add_header_button("打开日志目录", self.open_logs_dir, bootstyle="secondary-outline")
        self._install_dirs = sysinfo.find_easicamera_dirs()
        # 两列布局：所有卡片一屏显示，不使用滚动条
        columns = tk.Frame(self.body, bg=theme.PAGE_BG)
        columns.pack(fill="both", expand=True)
        columns.grid_columnconfigure(0, weight=1, uniform="settings-cols")
        columns.grid_columnconfigure(1, weight=1, uniform="settings-cols")
        columns.grid_rowconfigure(0, weight=1)
        left = tk.Frame(columns, bg=theme.PAGE_BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, theme.px(7)))
        right = tk.Frame(columns, bg=theme.PAGE_BG)
        right.grid(row=0, column=1, sticky="nsew", padx=(theme.px(7), 0))
        self._build_install_card(left)
        self._build_dirs_card(left)
        self._build_about_card(left)
        self._build_system_card(right)
        self._build_cloud_card(right)
        self._build_disclaimer_card(right)'''
assert old in s
s = s.replace(old, new, 1)

# 卡片内边距收紧 + 路径换行宽度适配半宽
s = s.replace('''            title="EasiCamera 安装目录",''', '''            padding=theme.px(12),
            title="EasiCamera 安装目录",''')
s = s.replace('''        card = common.Card(parent, title="数据与日志目录", subtitle="排查问题时可将日志文件附给开发者", icon="download")''',
              '''        card = common.Card(
            parent,
            title="数据与日志目录",
            subtitle="排查问题时可将日志文件附给开发者",
            icon="download",
            padding=theme.px(12),
        )''')
s = s.replace('''        card = common.Card(parent, title="外观与系统信息", subtitle="主题与缩放遵循高 DPI 适配设置", icon="settings")''',
              '''        card = common.Card(
            parent,
            title="外观与系统信息",
            subtitle="主题与缩放遵循高 DPI 适配设置",
            icon="settings",
            padding=theme.px(12),
        )''')
s = s.replace('''        card = common.Card(parent, title="关于", icon="settings")''',
              '''        card = common.Card(parent, title="关于", icon="settings", padding=theme.px(12))''')
s = s.replace('''            icon="download",
        )
        card.pack(fill="x", pady=(0, theme.px(12)))
        grid = tk.Frame(card.body, bg=theme.WHITE)
        grid.pack(fill="x")
        for col in range(2):
            grid.grid_columnconfigure(col, weight=1, uniform="cloud")''','''            icon="download",
            padding=theme.px(12),
        )
        card.pack(fill="x", pady=(0, theme.px(10)))
        grid = tk.Frame(card.body, bg=theme.WHITE)
        grid.pack(fill="x")
        for col in range(2):
            grid.grid_columnconfigure(col, weight=1, uniform="cloud")''')
s = s.replace('wraplength=theme.px(760)', 'wraplength=theme.px(520)')
s = s.replace('wraplength=theme.px(900)', 'wraplength=theme.px(600)')
s = s.replace('wraplength=theme.px(930)', 'wraplength=theme.px(600)')

# 免责声明：改为摘要 + 查看按钮（不再占一大段）
old = '''    def _build_disclaimer_card(self, parent: tk.Misc) -> None:
        card = common.Card(parent, title="免责声明", icon="autoupdate")
        card.pack(fill="x")
        tk.Label(
            card.body,
            text=DISCLAIMER,
            bg=theme.WHITE,
            fg=theme.MUTED,
            font=theme.font(10),
            anchor="w",
            justify="left",
            wraplength=theme.px(600),
        ).pack(fill="x")'''
new = '''    def _build_disclaimer_card(self, parent: tk.Misc) -> None:
        card = common.Card(parent, title="免责声明", icon="autoupdate", padding=theme.px(12))
        card.pack(fill="x")
        tk.Label(
            card.body,
            text="本工具为个人学习/研究用途，与希沃官方无关；补丁存在风险，使用前请备份并自行承担后果。",
            bg=theme.WHITE,
            fg=theme.MUTED,
            font=theme.font(10),
            anchor="w",
            justify="left",
            wraplength=theme.px(520),
        ).pack(fill="x")
        tb.Button(
            card.body,
            text="查看完整免责声明",
            bootstyle="secondary-outline",
            command=self._show_disclaimer,
            cursor="hand2",
        ).pack(anchor="w", pady=(theme.px(8), 0))

    def _show_disclaimer(self) -> None:
        common.show_info(self, "免责声明", DISCLAIMER)'''
assert old in s
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('D settings two-column layout patched')

# ================= E. 补丁页：功能列表两列紧凑（无滚动条） =================
p = BASE + r'\app\patch_page.py'
s = io.open(p, encoding='utf-8').read()

old = '''        self._list_scroll = common.ScrollFrame(self._features_card.body, bg=theme.WHITE)
        self._list_scroll.pack(fill="both", expand=True)
        self._list_body = self._list_scroll.inner
        feature_defs = self._load_feature_defs()
        for index, feature in enumerate(feature_defs):
            self._create_feature_row(index, feature)'''
new = '''        # 两列紧凑列表：所有功能一屏显示（不再滚动）
        self._list_body = tk.Frame(self._features_card.body, bg=theme.WHITE)
        self._list_body.pack(fill="both", expand=True)
        for col in range(2):
            self._list_body.grid_columnconfigure(col, weight=1, uniform="feature-col")
        feature_defs = self._load_feature_defs()
        for index, feature in enumerate(feature_defs):
            self._create_feature_row(index, feature)
        self._feature_hint = tk.Label(
            self._features_card.body,
            text="鼠标悬停可查看功能说明；灰色项表示当前版本不可用或已打补丁",
            bg=theme.WHITE,
            fg=theme.MUTED,
            font=theme.font(10),
            anchor="w",
            justify="left",
            wraplength=theme.px(760),
        )
        self._feature_hint.pack(fill="x", side="bottom", pady=(theme.px(8), 0))'''
assert old in s
s = s.replace(old, new, 1)

old = '''    def _create_feature_row(self, index: int, feature: Any) -> None:
        row = tk.Frame(self._list_body, bg=theme.WHITE)
        row.pack(fill="x", pady=(0, theme.px(2)))
        var = tk.BooleanVar(value=False)
        check = tb.Checkbutton(
            row,
            variable=var,
            bootstyle="round-toggle",
            command=self._update_count,
            state="disabled",
            cursor="hand2",
        )
        check.pack(side="left", anchor="n", padx=(0, theme.px(10)), pady=(theme.px(4), 0))
        # 状态徽标先靠右 pack，保证窗口变窄/高 DPI 时不会被标题文字挤掉
        badge = common.Badge(row, text="待检测", kind="secondary")
        badge.pack(side="right", anchor="n", padx=(theme.px(8), 0), pady=(theme.px(6), 0))
        text_box = tk.Frame(row, bg=theme.WHITE)
        text_box.pack(side="left", fill="x", expand=True)
        name_label = tk.Label(
            text_box,
            text=feature.name,
            bg=theme.WHITE,
            fg=theme.TEXT,
            font=theme.font(11, "bold"),
            anchor="w",
            justify="left",
            wraplength=theme.px(300),
        )
        name_label.pack(anchor="w")
        desc_label = tk.Label(
            text_box,
            text=feature.description,
            bg=theme.WHITE,
            fg=theme.MUTED,
            font=theme.font(10),
            anchor="w",
            justify="left",
            wraplength=theme.px(310),
        )
        desc_label.pack(anchor="w", pady=(1, 0))
        risk = _risk_text(getattr(feature, "risk", None))
        risk_label = tk.Label(
            text_box,
            text=f"⚠ 风险提示：{risk}" if risk else "",
            bg=theme.WHITE,
            fg=theme.WARNING,
            font=theme.font(9),
            anchor="w",
            justify="left",
            wraplength=theme.px(310),
        )
        if risk:
            risk_label.pack(anchor="w", pady=(2, 0))
        if index < 7:
            tk.Frame(self._list_body, bg=theme.BORDER, height=1).pack(fill="x", pady=(theme.px(3), theme.px(4)))
        self._rows[feature.id] = {
            "frame": row,
            "var": var,
            "check": check,
            "name": name_label,
            "desc": desc_label,
            "risk": risk_label,
            "badge": badge,
            "feature": feature,
            "reason": "",
        }'''
new = '''    def _create_feature_row(self, index: int, feature: Any) -> None:
        cell = tk.Frame(self._list_body, bg=theme.WHITE)
        cell.grid(
            row=index // 2,
            column=index % 2,
            sticky="ew",
            padx=(0, theme.px(6)),
            pady=theme.px(2),
        )
        var = tk.BooleanVar(value=False)
        check = tb.Checkbutton(
            cell,
            variable=var,
            bootstyle="round-toggle",
            command=self._update_count,
            state="disabled",
            cursor="hand2",
        )
        check.pack(side="left", anchor="n", padx=(0, theme.px(8)), pady=(theme.px(2), 0))
        badge = common.Badge(cell, text="待检测", kind="secondary")
        badge.pack(side="right", anchor="n", padx=(theme.px(4), 0), pady=(theme.px(2), 0))
        name_label = tk.Label(
            cell,
            text=feature.name,
            bg=theme.WHITE,
            fg=theme.TEXT,
            font=theme.font(10, "bold"),
            anchor="w",
            justify="left",
            wraplength=theme.px(280),
        )
        name_label.pack(side="left", fill="x", expand=True, anchor="w", pady=(theme.px(2), 0))
        risk = _risk_text(getattr(feature, "risk", None))
        hint_text = feature.description + (f"（⚠ 风险：{risk}）" if risk else "")

        def _show_hint(_event=None, text=hint_text):
            try:
                self._feature_hint.configure(text=text)
            except (tk.TclError, AttributeError):
                pass

        for widget in (cell, name_label, check):
            widget.bind("<Enter>", _show_hint)
        self._rows[feature.id] = {
            "frame": cell,
            "var": var,
            "check": check,
            "name": name_label,
            "desc": None,
            "risk": None,
            "badge": badge,
            "feature": feature,
            "reason": "",
        }'''
assert old in s
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('E patch features two-column patched')
