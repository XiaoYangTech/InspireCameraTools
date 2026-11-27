import io

BASE = r'D:\开发\SeewoCamera\InspireCameraTools'

# ============ A. 窗口默认接近满工作区，避免内容被裁切/需要滚动 ============
p = BASE + r'\app\app_window.py'
s = io.open(p, encoding='utf-8').read()
old = '''        width = min(int(round(1200 * scale)), int(work_w * 0.96))
        height = min(int(round(800 * scale)), int(work_h * 0.96))
        min_width = min(int(round(1000 * scale)), int(work_w * 0.80))
        min_height = min(int(round(680 * scale)), int(work_h * 0.80))
        self.minsize(min_width, min_height)

        geometry = str(settings.get("window_geometry") or "")
        saved = None
        if _GEOMETRY_RE.match(geometry):
            match = re.match(r"^(\\d+)x(\\d+)", geometry)
            if match:
                saved_w, saved_h = int(match.group(1)), int(match.group(2))
                # 记忆尺寸太小（例如切换过 DPI）时忽略，用当前 DPI 的默认尺寸
                if saved_w >= min_width and saved_h >= min_height:
                    saved = geometry
        if saved:
            self.geometry(saved)
        else:
            self.geometry(f"{width}x{height}")
            self.after(50, self._center_window)'''
new = '''        # 默认使用接近满工作区的尺寸：页面内容一次性显示完，不需要滚动条。
        min_width = min(int(round(1000 * scale)), int(work_w * 0.80))
        min_height = min(int(round(680 * scale)), int(work_h * 0.80))
        width = max(min_width, int(round(work_w * 0.96)))
        height = max(min_height, int(round(work_h * 0.96)))
        self.minsize(min_width, min_height)

        geometry = str(settings.get("window_geometry") or "")
        saved = None
        if _GEOMETRY_RE.match(geometry):
            match = re.match(r"^(\\d+)x(\\d+)", geometry)
            if match:
                saved_w, saved_h = int(match.group(1)), int(match.group(2))
                # 只有比默认尺寸更大的记忆窗口才恢复；旧的小窗口会导致内容被裁切
                if saved_w >= width * 0.98 and saved_h >= height * 0.98:
                    saved = geometry
        if saved:
            self.geometry(saved)
        else:
            self.geometry(f"{width}x{height}")
            self.after(50, self._center_window)'''
assert old in s, "window block not found"
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('A window sizing patched')

# ============ B. LogText 默认不显示滚动条（仍支持滚轮/自动滚动） ============
p = BASE + r'\app\common.py'
s = io.open(p, encoding='utf-8').read()
old = '''    def __init__(self, master: tk.Misc, height: int = 8, max_lines: int = 2000, **kwargs) -> None:'''
new = '''    def __init__(
        self, master: tk.Misc, height: int = 8, max_lines: int = 2000, show_scrollbar: bool = False, **kwargs
    ) -> None:'''
assert old in s
s = s.replace(old, new, 1)
old = '''        scrollbar = tb.Scrollbar(self, orient="vertical", command=self.text.yview, bootstyle="secondary-round")
        self.text.configure(yscrollcommand=scrollbar.set)
        self.text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")'''
new = '''        if show_scrollbar:
            scrollbar = tb.Scrollbar(self, orient="vertical", command=self.text.yview, bootstyle="secondary-round")
            self.text.configure(yscrollcommand=scrollbar.set)
            scrollbar.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)'''
assert old in s
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('B LogText scrollbar hidden')

# ============ C. 主页去掉 ScrollFrame ============
p = BASE + r'\app\home.py'
s = io.open(p, encoding='utf-8').read()
old = '''        pad = theme.px(26)
        # 可滚动容器：正常 DPI 下自动撑满窗口；高 DPI 下内容超出时可滚动，避免裁切
        self._scroll = common.ScrollFrame(self, bg=theme.PAGE_BG, fill_height=True)
        self._scroll.pack(fill="both", expand=True)
        self._root = tk.Frame(self._scroll.inner, bg=theme.PAGE_BG)
        self._root.pack(fill="both", expand=True, padx=pad, pady=theme.px(20))'''
new = '''        pad = theme.px(26)
        # 一屏显示：不再使用滚动容器
        self._root = tk.Frame(self, bg=theme.PAGE_BG)
        self._root.pack(fill="both", expand=True, padx=pad, pady=theme.px(18))'''
assert old in s
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('C home scroll removed')

# ============ F. HID 页去掉左侧 ScrollFrame ============
p = BASE + r'\app\hid_page.py'
s = io.open(p, encoding='utf-8').read()
old = '''        # 左侧设备/灯控卡片：高 DPI 下窗口较矮时可滚动，避免控件被裁切
        left_scroll = common.ScrollFrame(self.body, bg=theme.PAGE_BG, fill_height=True)
        left_scroll.grid(row=0, column=0, sticky="nsew", padx=(0, theme.px(14)))
        left = left_scroll.inner'''
new = '''        # 左侧设备/灯控卡片（一屏显示，不滚动）
        left = tk.Frame(self.body, bg=theme.PAGE_BG)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, theme.px(14)))'''
assert old in s
s = s.replace(old, new, 1)
io.open(p, 'w', encoding='utf-8').write(s)
print('F hid scroll removed')
