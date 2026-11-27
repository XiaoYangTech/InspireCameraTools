import io

p = r'D:\开发\SeewoCamera\InspireCameraTools\app\download_page.py'
s = io.open(p, encoding='utf-8').read()

# --- 状态字段 ---
s = s.replace('''        self._row_map: dict[str, downloader.SoftVersion] = {}
        self._row_status: dict[str, str] = {}''','''        self._row_map: dict[str, downloader.SoftVersion] = {}
        self._row_status: dict[str, str] = {}
        self._chip_buttons: dict[str, tk.Widget] = {}
        self._selected_version_data: downloader.SoftVersion | None = None
        self._selected_key: str = ""''')

# --- 列表卡片：Treeview -> 版本号 chip 网格 ---
old_start = '''        table_frame = tk.Frame(card.body, bg=theme.WHITE)
        table_frame.pack(fill="both", expand=True)
        self._tree = tb.Treeview('''
old_end = '''        self._tree.bind("<<TreeviewSelect>>", self._on_select)
        self._tree.bind("<Double-1>", lambda _e: self.start_download())'''
start = s.index(old_start)
end = s.index(old_end) + len(old_end)
new_block = '''        self._list_body = card.body
        self._chip_frame = tk.Frame(card.body, bg=theme.WHITE)
        self._chip_frame.pack(fill="both", expand=True)
        for col in range(6):
            self._chip_frame.grid_columnconfigure(col, weight=1, uniform="ver-chip")'''
s = s[:start] + new_block + s[end:]

# --- 错误提示条基准控件 ---
s = s.replace('before=self._tree.master', 'before=self._chip_frame.master')

# --- 刷新/筛选/选择/状态 ---
start = s.index('    def _refresh_table(self) -> None:')
end = s.index('    # ------------------------------------------------------------------\n    # 下载')
new_methods = '''    def _refresh_table(self) -> None:
        self._search_job = None
        keyword = self._search_var.get().strip().lower()
        self._filtered = [
            version
            for version in self._versions
            if not keyword or keyword in version.version.lower() or keyword in version.name.lower()
        ]
        for child in self._chip_frame.winfo_children():
            child.destroy()
        self._row_map.clear()
        self._row_status.clear()
        self._chip_buttons.clear()
        self._selected_version_data = None
        self._selected_key = ""
        for index, version in enumerate(self._filtered):
            key = version.version or f"v{index}"
            self._row_map[key] = version
            self._row_status[key] = "未下载"
            button = tk.Button(
                self._chip_frame,
                text=key,
                relief="flat",
                bd=0,
                bg=theme.LIGHT,
                fg=theme.TEXT,
                activebackground=theme.INFO_BG,
                activeforeground=theme.TEXT,
                font=theme.font(10),
                cursor="hand2",
                padx=theme.px(6),
                pady=theme.px(3),
                command=lambda k=key: self._on_chip_select(k),
            )
            button.grid(row=index // 6, column=index % 6, sticky="ew", padx=theme.px(3), pady=theme.px(3))
            self._chip_buttons[key] = button
            button.bind("<Double-1>", lambda _e, k=key: (self._on_chip_select(k), self.start_download()))
        total = len(self._versions)
        if total:
            self._count_label.configure(text=f"显示 {len(self._filtered)} / {total} 个 Windows 版本")
        else:
            self._count_label.configure(text="暂无版本数据")
        self._on_select()

    def _on_chip_select(self, key: str) -> None:
        if key not in self._row_map:
            return
        self._selected_key = key
        self._selected_version_data = self._row_map.get(key)
        for chip_key, button in self._chip_buttons.items():
            try:
                if chip_key == key:
                    button.configure(bg=theme.PRIMARY, fg=theme.WHITE)
                else:
                    button.configure(bg=theme.LIGHT, fg=theme.TEXT)
            except tk.TclError:
                pass
        self._on_select()

    def _set_row_status(self, key: str, status: str, tag: str = "") -> None:
        if key not in self._row_map:
            return
        self._row_status[key] = status
        colors = {
            "done": (theme.SUCCESS_BG, theme.SUCCESS),
            "downloading": (theme.INFO_BG, theme.PRIMARY_DARK),
            "failed": (theme.DANGER_BG, theme.DANGER),
        }
        button = self._chip_buttons.get(key)
        if button is not None and tag in colors:
            bg, fg = colors[tag]
            try:
                button.configure(bg=bg, fg=fg)
            except tk.TclError:
                pass
        if key == self._selected_key:
            self._on_select()

    def _on_select(self) -> None:
        version = self._selected_version_data
        if version is None:
            self._selected_label.configure(text="未选择版本")
        else:
            status = self._row_status.get(self._selected_key, "未下载")
            self._selected_label.configure(
                text=f"已选择：{version.version}（{version.size_text} · {version.publish_text} · {status}）"
            )
        self._update_download_button()

    def _selected_version(self) -> downloader.SoftVersion | None:
        return self._selected_version_data

    def _update_download_button(self) -> None:
        enabled = self._selected_version_data is not None and not self._downloading and not self._loading
        try:
            self._download_button.configure(state="normal" if enabled else "disabled")
        except tk.TclError:
            pass

'''
s = s[:start] + new_methods + s[end:]

# --- 下载进度里的 _selected_iid ---
old = '''    def _selected_iid(self) -> str:
        selection = self._tree.selection()
        return selection[0] if selection else ""'''
new = '''    def _selected_iid(self) -> str:
        return self._selected_key'''
assert old in s
s = s.replace(old, new, 1)

# 下载开始时记录当前选中 key（原逻辑用 iid）
s = s.replace('iid = self._selected_iid()', 'iid = self._selected_iid()')

io.open(p, 'w', encoding='utf-8').write(s)
print('download chip grid patched')
