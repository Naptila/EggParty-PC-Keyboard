from __future__ import annotations

import os
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from core import (
    ACTIONS,
    ACTIONS_BY_ID,
    DEFAULT_KEY_NAMES,
    Action,
    get_overrides,
    default_output_path,
    key_name,
    load_settings,
    parse_key,
    save_settings,
)

COLORS = {
    "window": "#f4f6f8",
    "surface": "#ffffff",
    "surface_alt": "#fafbfc",
    "ink": "#1e293b",
    "muted": "#64748b",
    "line": "#e2e8f0",
    "accent": "#0ea5e9",
    "accent_active": "#0284c7",
    "accent_soft": "#f0f9ff",
    "warning": "#f59e0b",
    "warning_soft": "#fef3c7",
    "danger": "#ef4444",
}

KEYSYM_NAMES = {
    "space": "SPACE",
    "Return": "ENTER",
    "KP_Enter": "ENTER",
    "Escape": "ESC",
    "Tab": "TAB",
    "BackSpace": "BACKSPACE",
    "Delete": "DELETE",
    "Insert": "INSERT",
    "Home": "HOME",
    "End": "END",
    "Prior": "PAGEUP",
    "Next": "PAGEDOWN",
    "Left": "LEFT",
    "Right": "RIGHT",
    "Up": "UP",
    "Down": "DOWN",
    "Shift_L": "SHIFT",
    "Shift_R": "SHIFT",
    "Control_L": "CTRL",
    "Control_R": "CTRL",
    "Alt_L": "ALT",
    "Alt_R": "ALT",
    "Caps_Lock": "CAPSLOCK",
    "Pause": "PAUSE",
    "Print": "PRINTSCREEN",
    "Num_Lock": "NUMLOCK",
    "Scroll_Lock": "SCROLLLOCK",
    "semicolon": "SEMICOLON",
    "equal": "EQUALS",
    "comma": "COMMA",
    "minus": "MINUS",
    "period": "PERIOD",
    "slash": "SLASH",
    "grave": "BACKTICK",
    "bracketleft": "LBRACKET",
    "backslash": "BACKSLASH",
    "bracketright": "RBRACKET",
    "apostrophe": "QUOTE",
}

def event_key_name(event: tk.Event) -> str | None:
    keysym = str(event.keysym)
    if keysym in KEYSYM_NAMES:
        return KEYSYM_NAMES[keysym]
    if len(keysym) == 1 and keysym.upper() in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
        return keysym.upper()
    if keysym.startswith("F") and keysym[1:].isdecimal():
        number = int(keysym[1:])
        if 1 <= number <= 24:
            return keysym.upper()
    if keysym.startswith("KP_") and keysym[3:].isdecimal():
        return f"NUMPAD{keysym[3:]}"
    return None

class CaptureDialog(tk.Toplevel):
    def __init__(self, app: "KeymapApp", action: Action) -> None:
        super().__init__(app)
        self.app = app
        self.action = action
        self.title(f"录入按键 - {action.label}")
        self.configure(bg=COLORS["window"])
        self.resizable(False, False)
        self.transient(app)
        self.protocol("WM_DELETE_WINDOW", self.destroy)

        width, height = 560, 360
        app.update_idletasks()
        x = app.winfo_rootx() + max(0, (app.winfo_width() - width) // 2)
        y = app.winfo_rooty() + max(0, (app.winfo_height() - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

        container = tk.Frame(self, bg=COLORS["window"], padx=30, pady=24)
        container.pack(fill="both", expand=True)

        tk.Label(
            container,
            text=action.label,
            bg=COLORS["window"],
            fg=COLORS["ink"],
            font=app.font_title,
        ).pack(anchor="w")
        tk.Label(
            container,
            text=f"正在为动作 [ {action.action_id} ] 映射新按键...",
            bg=COLORS["window"],
            fg=COLORS["muted"],
            font=app.font_small,
        ).pack(anchor="w", pady=(2, 16))

        key_surface = tk.Frame(
            container,
            bg=COLORS["surface"],
            highlightbackground=COLORS["accent"],
            highlightthickness=1,
            height=90,
        )
        key_surface.pack(fill="x")
        key_surface.pack_propagate(False)

        self.status_lbl = tk.Label(
            key_surface,
            text="请按下键盘任意键...",
            bg=COLORS["surface"],
            fg=COLORS["accent"],
            font=app.font_capture,
        )
        self.status_lbl.pack(expand=True)

        tk.Label(
            container,
            text="或者是鼠标按键：",
            bg=COLORS["window"],
            fg=COLORS["muted"],
            font=app.font_small_bold,
        ).pack(anchor="w", pady=(20, 8))

        mouse_row = tk.Frame(container, bg=COLORS["window"])
        mouse_row.pack(fill="x")

        mouse_buttons = (
            ("左键 M1", "MOUSE1"),
            ("右键 M2", "MOUSE2"),
            ("中键 M3", "MOUSE3"),
            ("侧键1 M4", "MOUSE4"),
            ("侧键2 M5", "MOUSE5"),
        )
        for index, (label, name) in enumerate(mouse_buttons):
            button = ttk.Button(
                mouse_row,
                text=label,
                style="Mouse.TButton",
                command=lambda selected=name: self.assign(selected),
            )
            button.grid(row=0, column=index, padx=(0 if index == 0 else 6, 0), sticky="ew")
            mouse_row.grid_columnconfigure(index, weight=1)

        footer = tk.Frame(container, bg=COLORS["window"])
        footer.pack(fill="x", pady=(24, 0))
        ttk.Button(
            footer,
            text="恢复游戏默认",
            style="Quiet.TButton",
            command=self.restore_default,
        ).pack(side="left")
        ttk.Button(footer, text="取消", style="Quiet.TButton", command=self.destroy).pack(side="right")

        self.bind("<KeyPress>", self.on_key, add=True)

        self.wait_visibility()
        self.grab_set()
        self.after(100, self.focus_force)

    def on_key(self, event: tk.Event) -> str:
        name = event_key_name(event)
        if name is None:
            self.bell()
            return "break"
        self.assign(name)
        return "break"

    def assign(self, name: str) -> None:
        self.app.set_binding(self.action, name)
        self.destroy()

    def restore_default(self) -> None:
        self.app.restore_default(self.action)
        self.destroy()

class KeymapApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.input_path: Path | None = None
        self.settings = None
        self.overrides: dict[int, int] = {}
        self.original: dict[int, int] = {}
        self.rows: dict[int, dict[str, object]] = {}

        self.title("蛋仔派对 PC端自定义按键助手")
        self.configure(bg=COLORS["window"])
        self.geometry("980x740")
        self.minsize(800, 640)
        self.protocol("WM_DELETE_WINDOW", self.close_window)

        font_family = "Segoe UI" if os.name == "nt" else "Helvetica"
        zh_font = "Microsoft YaHei UI" if os.name == "nt" else "Noto Sans CJK SC"

        self.font_body = (zh_font, 10)
        self.font_small = (zh_font, 9)
        self.font_small_bold = (zh_font, 9, "bold")
        self.font_title = (zh_font, 16, "bold")
        self.font_heading = (zh_font, 11, "bold")
        self.font_capture = (zh_font, 18, "bold")

        self.source_var = tk.StringVar(value="")
        self.output_var = tk.StringVar(value="")
        self.status_var = tk.StringVar(value="请选择配置文件以开始")

        self.configure_styles()
        self.build_layout()
        self.show_file_picker()

    def configure_styles(self) -> None:
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        style.configure("TEntry", fieldbackground=COLORS["surface"], bordercolor=COLORS["line"],
                        lightcolor=COLORS["line"])

        style.configure(
            "Primary.TButton",
            background=COLORS["accent"],
            foreground="#ffffff",
            bordercolor=COLORS["accent"],
            lightcolor=COLORS["accent"],
            darkcolor=COLORS["accent"],
            padding=(16, 9),
            font=self.font_small_bold,
        )
        style.map(
            "Primary.TButton",
            background=[("active", COLORS["accent_active"]), ("pressed", COLORS["accent_active"])],
        )

        style.configure(
            "Quiet.TButton",
            background=COLORS["surface"],
            foreground=COLORS["ink"],
            bordercolor=COLORS["line"],
            padding=(12, 7),
            font=self.font_small,
        )
        style.map("Quiet.TButton", background=[("active", COLORS["surface_alt"])],
                  bordercolor=[("active", COLORS["accent"])])

        style.configure(
            "Capture.TButton",
            background=COLORS["accent_soft"],
            foreground=COLORS["accent_active"],
            bordercolor=COLORS["accent_soft"],
            padding=(12, 6),
            font=self.font_small_bold,
        )
        style.map("Capture.TButton", background=[("active", "#d0ecfc")])

        style.configure(
            "Mouse.TButton",
            background=COLORS["surface"],
            foreground=COLORS["ink"],
            bordercolor=COLORS["line"],
            padding=(4, 9),
            font=self.font_small_bold,
        )
        style.map("Mouse.TButton", background=[("active", COLORS["accent_soft"])])

    def build_layout(self) -> None:
        header = tk.Frame(self, bg=COLORS["ink"], padx=28, pady=18)
        header.pack(fill="x")
        tk.Label(
            header,
            text="🥚 EggParty Keymap Editor",
            bg=COLORS["ink"],
            fg="#ffffff",
            font=self.font_title,
        ).pack(side="left")

        tk.Label(
            header,
            textvariable=self.status_var,
            bg=COLORS["ink"],
            fg="#94a3b8",
            font=self.font_small,
        ).pack(side="right", pady=(4, 0))

        file_band = tk.Frame(self, bg=COLORS["surface"], padx=28, pady=16, highlightbackground=COLORS["line"],
                             highlightthickness=1)
        file_band.pack(fill="x")
        file_band.grid_columnconfigure(1, weight=1)

        tk.Label(file_band, text="读取", bg=COLORS["surface"], fg=COLORS["muted"], font=self.font_small_bold).grid(
            row=0, column=0, sticky="w", padx=(0, 12), pady=4
        )
        source_entry = ttk.Entry(file_band, textvariable=self.source_var, font=self.font_small)
        source_entry.grid(row=0, column=1, sticky="ew", pady=4)
        ttk.Button(file_band, text="浏览...", style="Quiet.TButton", command=self.choose_file).grid(
            row=0, column=2, padx=(8, 0), pady=4
        )
        self.reload_button = ttk.Button(file_band, text="重新读取", style="Quiet.TButton", command=self.reload_file)
        self.reload_button.grid(
            row=0, column=3, padx=(8, 0), pady=4
        )

        tk.Label(file_band, text="保存", bg=COLORS["surface"], fg=COLORS["muted"], font=self.font_small_bold).grid(
            row=1, column=0, sticky="w", padx=(0, 12), pady=4
        )
        ttk.Entry(file_band, textvariable=self.output_var, font=self.font_small).grid(
            row=1, column=1, sticky="ew", pady=4
        )
        self.restore_all_button = ttk.Button(
            file_band,
            text="全部恢复默认",
            style="Quiet.TButton",
            command=self.restore_all,
        )
        self.restore_all_button.grid(
            row=1, column=2, padx=(8, 0), pady=4
        )
        self.save_button = ttk.Button(file_band, text="导出并应用", style="Primary.TButton", command=self.save_file)
        self.save_button.grid(
            row=1, column=3, padx=(8, 0), pady=4
        )

        self.empty_state = tk.Frame(self, bg=COLORS["window"], padx=26, pady=40)
        empty_panel = tk.Frame(
            self.empty_state,
            bg=COLORS["surface"],
            highlightbackground=COLORS["line"],
            highlightthickness=1,
            padx=50,
            pady=60,
        )
        empty_panel.pack(expand=True)

        tk.Label(
            empty_panel,
            text="DB",
            width=5,
            height=2,
            bg=COLORS["accent_soft"],
            fg=COLORS["accent"],
            font=self.font_title,
        ).pack(pady=(0, 16))

        tk.Label(
            empty_panel,
            text="请先加载游戏按键数据库",
            bg=COLORS["surface"],
            fg=COLORS["ink"],
            font=self.font_heading,
        ).pack(pady=(0, 6))

        tk.Label(
            empty_panel,
            text="请选择 game_setting_file_new.db 文件导入修改",
            bg=COLORS["surface"],
            fg=COLORS["muted"],
            font=self.font_small,
        ).pack(pady=(0, 24))

        ttk.Button(
            empty_panel,
            text="立即浏览选择文件",
            style="Primary.TButton",
            command=self.choose_file,
        ).pack()

        table_wrap = tk.Frame(self, bg=COLORS["window"], padx=28, pady=16)
        self.table_wrap = table_wrap

        table_header = tk.Frame(table_wrap, bg=COLORS["window"], padx=14, pady=0)
        table_header.pack(fill="x", pady=(0, 8))
        columns = (("游戏动作描述", 22), ("默认绑定", 14), ("当前映射按键", 18), ("绑定状态", 16))
        for index, (text, width) in enumerate(columns):
            tk.Label(
                table_header,
                text=text,
                width=width,
                anchor="w",
                bg=COLORS["window"],
                fg=COLORS["muted"],
                font=self.font_small_bold,
            ).grid(row=0, column=index, sticky="w")
        table_header.grid_columnconfigure(4, weight=1)

        canvas_frame = tk.Frame(table_wrap, bg=COLORS["surface"], highlightbackground=COLORS["line"],
                                highlightthickness=1)
        canvas_frame.pack(fill="both", expand=True)

        canvas = tk.Canvas(canvas_frame, bg=COLORS["surface"], highlightthickness=0)
        scrollbar = ttk.Scrollbar(canvas_frame, orient="vertical", command=canvas.yview)
        rows_frame = tk.Frame(canvas, bg=COLORS["surface"])
        rows_window = canvas.create_window((0, 0), window=rows_frame, anchor="nw")

        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        rows_frame.bind("<Configure>", lambda _event: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda event: canvas.itemconfigure(rows_window, width=event.width))

        def _on_mousewheel(event):
            if os.name == "nt":
                canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            else:
                canvas.yview_scroll(-1 if event.num == 4 else 1, "units")

        canvas.bind_all("<MouseWheel>", _on_mousewheel)
        if os.name != "nt":
            canvas.bind_all("<Button-4>", _on_mousewheel)
            canvas.bind_all("<Button-5>", _on_mousewheel)

        for index, action in enumerate(ACTIONS):
            self.build_action_row(rows_frame, action, index)

        footer = tk.Frame(self, bg=COLORS["window"], padx=28)
        self.editor_footer = footer
        tk.Label(
            footer,
            text="💡 支持直接捕捉键盘按键，或点击录入绑定鼠标 M1~M5 键。",
            bg=COLORS["window"],
            fg=COLORS["muted"],
            font=self.font_small,
        ).pack(side="left")

    def show_file_picker(self) -> None:
        self.table_wrap.pack_forget()
        self.editor_footer.pack_forget()
        self.empty_state.pack(fill="both", expand=True)
        self.reload_button.state(["disabled"])
        self.restore_all_button.state(["disabled"])
        self.save_button.state(["disabled"])
        self.status_var.set("请加载游戏配置文件 (*.db)")

    def show_editor(self) -> None:
        self.empty_state.pack_forget()
        self.table_wrap.pack(fill="both", expand=True)
        self.editor_footer.pack(fill="x", pady=(0, 14))
        self.reload_button.state(["!disabled"])
        self.restore_all_button.state(["!disabled"])
        self.save_button.state(["!disabled"])

    def build_action_row(self, parent: tk.Widget, action: Action, index: int) -> None:
        bg = COLORS["surface"] if index % 2 == 0 else COLORS["surface_alt"]
        row = tk.Frame(parent, bg=bg, padx=14, pady=8)
        row.pack(fill="x")

        current_var = tk.StringVar()
        status_var = tk.StringVar()
        tk.Label(
            row,
            text=action.label,
            width=22,
            anchor="w",
            bg=bg,
            fg=COLORS["ink"],
            font=self.font_body,
        ).grid(row=0, column=0, sticky="w")
        tk.Label(
            row,
            text=DEFAULT_KEY_NAMES[action.action_id],
            width=14,
            anchor="w",
            bg=bg,
            fg=COLORS["muted"],
            font=self.font_body,
        ).grid(row=0, column=1, sticky="w")
        tk.Label(
            row,
            textvariable=current_var,
            width=18,
            anchor="w",
            bg=bg,
            fg=COLORS["ink"],
            font=self.font_small_bold,
        ).grid(row=0, column=2, sticky="w")
        status_label = tk.Label(
            row,
            textvariable=status_var,
            width=16,
            anchor="w",
            bg=bg,
            fg=COLORS["muted"],
            font=self.font_small,
        )
        status_label.grid(row=0, column=3, sticky="w")
        row.grid_columnconfigure(4, weight=1)

        ttk.Button(
            row,
            text="录入按键",
            style="Capture.TButton",
            command=lambda selected=action: self.capture(selected),
        ).grid(row=0, column=5, padx=(8, 0))
        ttk.Button(
            row,
            text="重置",
            style="Quiet.TButton",
            command=lambda selected=action: self.restore_default(selected),
        ).grid(row=0, column=6, padx=(6, 0))

        self.rows[action.action_id] = {
            "current": current_var,
            "status": status_var,
            "status_label": status_label,
        }

    def choose_file(self) -> None:
        initial_dir = self.input_path.parent if self.input_path is not None else Path.cwd()
        selected = filedialog.askopenfilename(
            parent=self,
            title="选择游戏设置文件 (game_setting_file_new.db)",
            initialdir=str(initial_dir),
            filetypes=(("Database settings", "*.db *.bin"), ("All files", "*.*")),
        )
        if selected:
            self.source_var.set(selected)
            self.load_file(Path(selected), update_output=True)

    def reload_file(self) -> None:
        value = self.source_var.get().strip()
        if not value:
            self.choose_file()
            return
        self.load_file(Path(value).expanduser(), update_output=False)

    def load_file(self, path: Path, update_output: bool) -> None:
        had_settings = self.settings is not None
        try:
            settings = load_settings(path)
        except (OSError, ValueError) as exc:
            messagebox.showerror("读取失败", str(exc), parent=self)
            if not had_settings:
                self.show_file_picker()
            self.status_var.set("读取失败")
            return
        self.input_path = path
        self.settings = settings
        self.overrides = get_overrides(settings)
        self.original = dict(self.overrides)
        self.source_var.set(str(path))
        if update_output:
            self.output_var.set(str(default_output_path(path)))
        self.show_editor()
        self.refresh_rows()
        self.status_var.set(f"已读取 {len(settings.values)} 项设置")

    def capture(self, action: Action) -> None:
        CaptureDialog(self, action)

    def set_binding(self, action: Action, name: str) -> None:
        self.overrides[action.action_id] = parse_key(name)
        self.refresh_rows()

    def restore_default(self, action: Action) -> None:
        self.overrides.pop(action.action_id, None)
        self.refresh_rows()

    def restore_all(self) -> None:
        if not messagebox.askyesno("恢复默认", "确定清除所有动作的自定义绑定吗？", parent=self):
            return
        for action in ACTIONS:
            self.overrides.pop(action.action_id, None)
        self.refresh_rows()

    def effective_stored(self, action: Action) -> int:
        return self.overrides.get(action.action_id, parse_key(DEFAULT_KEY_NAMES[action.action_id]))

    def refresh_rows(self) -> None:
        effective: dict[int, list[int]] = {}
        for action in ACTIONS:
            effective.setdefault(self.effective_stored(action), []).append(action.action_id)

        for action in ACTIONS:
            row = self.rows[action.action_id]
            override = self.overrides.get(action.action_id)
            current = key_name(override) if override is not None else DEFAULT_KEY_NAMES[action.action_id]
            row["current"].set(current)
            conflicts = [
                ACTIONS_BY_ID[action_id].label
                for action_id in effective[self.effective_stored(action)]
                if action_id != action.action_id
            ]
            if conflicts:
                row["status"].set(f"⚠️ 冲突: {', '.join(conflicts)}")
                row["status_label"].configure(fg=COLORS["warning"])
            elif override is not None:
                row["status"].set("已自定义")
                row["status_label"].configure(fg=COLORS["accent"])
            else:
                row["status"].set("游戏默认")
                row["status_label"].configure(fg=COLORS["muted"])

        changed = self.overrides != self.original
        suffix = " (有未保存更改)" if changed else ""
        if self.settings is not None:
            self.status_var.set(f"已成功加载 {len(self.settings.values)} 项设置{suffix}")

    def save_file(self) -> None:
        if self.settings is None or self.input_path is None:
            messagebox.showerror("保存失败", "尚未读取有效配置。", parent=self)
            return
        output = Path(self.output_var.get()).expanduser()
        if output.exists() and not messagebox.askyesno("覆盖文件", f"{output}\n该文件已存在，是否覆盖？", parent=self):
            return
        try:
            save_settings(self.input_path, output, self.settings, force=output.exists())
        except (OSError, ValueError, RuntimeError) as exc:
            messagebox.showerror("保存失败", str(exc), parent=self)
            return
        self.original = dict(self.overrides)
        self.refresh_rows()
        self.status_var.set(f"已保存至 {output}")
        messagebox.showinfo("保存完成", f"按键配置已成功导出并写入到：\n{output}", parent=self)

    def close_window(self) -> None:
        if self.overrides != self.original:
            close = messagebox.askyesno("未保存修改", "存在未保存的按键修改，确定直接退出吗？", parent=self)
            if not close:
                return
        self.destroy()

def main() -> int:
    app = KeymapApp()
    app.mainloop()
    return 0

if __name__ == "__main__":
    sys.exit(main())