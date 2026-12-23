"""Reusable responsive Tkinter widgets (matte controls + 8-Port Hardware Map)."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Any, Callable

from usbguard.ui.theme import FONT_FAMILY, FONT_MONO

# Map loud accent colors to sleek matte tinted button styles:
# (normal_bg, hover_bg, text_fg, border_color)
_MATTE_BUTTON_TONES: dict[str, tuple[str, str, str, str]] = {
    # Emerald / Green / Cyan
    "#10B981": ("#122E25", "#194034", "#34D399", "#10B981"),
    "#22C55E": ("#122E25", "#194034", "#4ADE80", "#22C55E"),
    "#2EC47E": ("#122E25", "#194034", "#34D399", "#10B981"),
    "#37B27A": ("#122E25", "#194034", "#34D399", "#10B981"),
    "#1CC8DC": ("#122A33", "#1A3B47", "#38BDF8", "#22B8CF"),
    "#22B8CF": ("#122A33", "#1A3B47", "#38BDF8", "#22B8CF"),
    # Blue
    "#38BDF8": ("#122436", "#1A344D", "#60A5FA", "#38BDF8"),
    "#60A5FA": ("#122436", "#1A344D", "#60A5FA", "#38BDF8"),
    "#3898FF": ("#122436", "#1A344D", "#60A5FA", "#38BDF8"),
    "#4DABF7": ("#122436", "#1A344D", "#60A5FA", "#38BDF8"),
    # Amber
    "#E5A024": ("#2C210F", "#3D2E14", "#FBBF24", "#C98A1C"),
    "#EAB308": ("#2C210F", "#3D2E14", "#FBBF24", "#C98A1C"),
    "#F2AA2E": ("#2C210F", "#3D2E14", "#FBBF24", "#C98A1C"),
    "#F59F00": ("#2C210F", "#3D2E14", "#FBBF24", "#C98A1C"),
    # Red
    "#DC4C4C": ("#2F1618", "#421E21", "#F87171", "#C43E3E"),
    "#E05252": ("#2F1618", "#421E21", "#F87171", "#C43E3E"),
    "#EF5350": ("#2F1618", "#421E21", "#F87171", "#C43E3E"),
    "#E8594F": ("#2F1618", "#421E21", "#F87171", "#C43E3E"),
}


def bind_dynamic_wrap(label: tk.Label, min_wrap: int = 160, padding: int = 24) -> None:
    """Keep Label wraplength synchronized with its parent's actual width."""
    parent = label.master

    def _update(event=None) -> None:
        try:
            w = parent.winfo_width() - padding
            if w > 40:
                label.configure(wraplength=max(min_wrap, w))
        except tk.TclError:
            pass

    parent.bind("<Configure>", _update, add="+")
    label.after(50, _update)


def draw_usb_shield_logo(canvas: tk.Canvas, size: int, palette: dict[str, str]) -> None:
    """Render a crisp matte-emerald USB shield emblem."""
    canvas.delete("all")
    s = size
    cx = s / 2
    pts = [
        cx, s * 0.08,
        s * 0.86, s * 0.22,
        s * 0.80, s * 0.62,
        cx, s * 0.92,
        s * 0.20, s * 0.62,
        s * 0.14, s * 0.22,
    ]
    canvas.create_polygon(
        pts,
        fill=palette["bg_card"],
        outline=palette["accent_cyan"],
        width=max(2, int(s * 0.055)),
        smooth=False,
    )
    stem_x = cx
    canvas.create_line(
        stem_x, s * 0.72, stem_x, s * 0.30,
        fill=palette["accent_green"],
        width=max(2, int(s * 0.055)),
        capstyle=tk.ROUND,
    )
    r = s * 0.065
    canvas.create_oval(
        stem_x - r, s * 0.72 - r, stem_x + r, s * 0.72 + r,
        fill=palette["accent_green"], outline="",
    )
    canvas.create_polygon(
        stem_x, s * 0.24,
        stem_x - s * 0.075, s * 0.36,
        stem_x + s * 0.075, s * 0.36,
        fill=palette["accent_cyan"], outline="",
    )
    canvas.create_line(
        stem_x, s * 0.56, stem_x - s * 0.16, s * 0.44,
        fill=palette["accent_cyan"], width=max(1, int(s * 0.045)),
    )
    lr = s * 0.045
    canvas.create_oval(
        stem_x - s * 0.16 - lr, s * 0.42 - lr,
        stem_x - s * 0.16 + lr, s * 0.42 + lr,
        fill=palette["accent_cyan"], outline="",
    )
    canvas.create_line(
        stem_x, s * 0.60, stem_x + s * 0.16, s * 0.46,
        fill=palette["accent_cyan"], width=max(1, int(s * 0.045)),
    )
    sr = s * 0.04
    canvas.create_rectangle(
        stem_x + s * 0.16 - sr, s * 0.44 - sr,
        stem_x + s * 0.16 + sr, s * 0.44 + sr,
        fill=palette["accent_cyan"], outline="",
    )


def make_button(
    parent: tk.Misc,
    text: str,
    command: Callable[[], None],
    bg: str,
    fg: str,
    padx: int = 12,
    pady: int = 6,
    font_size: int = 9,
    bold: bool = True,
) -> tk.Button:
    """Create a sleek matte dark button with subtle hover feedback."""
    weight = "bold" if bold else "normal"
    tone = _MATTE_BUTTON_TONES.get(bg.upper())
    if tone is not None:
        normal_bg, hover_bg, text_fg, border_col = tone
    else:
        normal_bg = bg
        hover_bg = "#252E38"
        text_fg = fg
        border_col = "#323C47"

    btn = tk.Button(
        parent,
        text=text,
        command=command,
        bg=normal_bg,
        fg=text_fg,
        activebackground=hover_bg,
        activeforeground=text_fg,
        disabledforeground="#556270",
        relief=tk.FLAT,
        bd=0,
        highlightthickness=1,
        highlightbackground=border_col,
        highlightcolor=border_col,
        cursor="hand2",
        padx=padx,
        pady=pady,
        font=(FONT_FAMILY, font_size, weight),
    )
    btn._matte_tone = (normal_bg, hover_bg, text_fg, border_col)  # type: ignore[attr-defined]

    def _on_enter(_e=None) -> None:
        if str(btn.cget("state")) != "disabled":
            btn.configure(bg=hover_bg)

    def _on_leave(_e=None) -> None:
        if str(btn.cget("state")) != "disabled":
            btn.configure(bg=normal_bg)

    btn.bind("<Enter>", _on_enter, add="+")
    btn.bind("<Leave>", _on_leave, add="+")
    return btn


def set_button_enabled(btn: tk.Button, enabled: bool, palette: dict[str, str]) -> None:
    """Toggle a matte button between active and cleanly dimmed disabled states."""
    tone = getattr(btn, "_matte_tone", None)
    if enabled:
        if tone is not None:
            normal_bg, hover_bg, text_fg, border_col = tone
            btn.configure(
                state=tk.NORMAL,
                bg=normal_bg,
                fg=text_fg,
                activebackground=hover_bg,
                highlightbackground=border_col,
                cursor="hand2",
            )
        else:
            btn.configure(state=tk.NORMAL, cursor="hand2")
    else:
        btn.configure(
            state=tk.DISABLED,
            bg=palette["bg_card"],
            fg=palette["text_muted"],
            highlightbackground=palette["border"],
            cursor="arrow",
        )


class ScrollableFrame(tk.Frame):
    """Canvas-backed frame that stretches inner content to 100% of available width."""

    def __init__(self, parent: tk.Misc, bg: str) -> None:
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.v_scroll = ttk.Scrollbar(
            self, orient=tk.VERTICAL, command=self.canvas.yview,
            style="Dark.Vertical.TScrollbar",
        )
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.v_scroll.set)

        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.v_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)

    def _on_inner_configure(self, _event=None) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event) -> None:
        self.canvas.itemconfigure(self._win_id, width=event.width)

    def _bind_wheel(self, _event=None) -> None:
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind_all("<Button-4>", self._on_mousewheel_linux)
        self.canvas.bind_all("<Button-5>", self._on_mousewheel_linux)

    def _unbind_wheel(self, _event=None) -> None:
        self.canvas.unbind_all("<MouseWheel>")
        self.canvas.unbind_all("<Button-4>")
        self.canvas.unbind_all("<Button-5>")

    def _on_mousewheel(self, event) -> None:
        if event.delta:
            self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _on_mousewheel_linux(self, event) -> None:
        if event.num == 4:
            self.canvas.yview_scroll(-2, "units")
        elif event.num == 5:
            self.canvas.yview_scroll(2, "units")


def create_table(
    parent: tk.Misc,
    columns: list[tuple[str, str, int]],
    palette: dict[str, str],
    height: int = 8,
    on_double_click: Callable[[], None] | None = None,
) -> tuple[tk.Frame, ttk.Treeview]:
    """Create a dark Treeview with both horizontal and vertical scrollbars."""
    container = tk.Frame(parent, bg=palette["border"], bd=1, relief=tk.FLAT)
    col_ids = [c[0] for c in columns]
    tree = ttk.Treeview(
        container,
        columns=col_ids,
        show="headings",
        height=height,
        selectmode="browse",
    )
    for cid, label, width in columns:
        tree.heading(cid, text=label, anchor=tk.W)
        tree.column(cid, width=width, minwidth=max(56, int(width * 0.5)), anchor=tk.W, stretch=True)

    v_bar = ttk.Scrollbar(
        container, orient=tk.VERTICAL, command=tree.yview,
        style="Dark.Vertical.TScrollbar",
    )
    h_bar = ttk.Scrollbar(
        container, orient=tk.HORIZONTAL, command=tree.xview,
        style="Dark.Horizontal.TScrollbar",
    )
    tree.configure(yscrollcommand=v_bar.set, xscrollcommand=h_bar.set)

    tree.grid(row=0, column=0, sticky="nsew")
    v_bar.grid(row=0, column=1, sticky="ns")
    h_bar.grid(row=1, column=0, sticky="ew")
    container.grid_rowconfigure(0, weight=1)
    container.grid_columnconfigure(0, weight=1)

    tree.tag_configure("even", background=palette["bg_row_even"], foreground=palette["text_primary"])
    tree.tag_configure("odd", background=palette["bg_row_odd"], foreground=palette["text_primary"])
    tree.tag_configure("REVIEW", foreground=palette["accent_amber"])
    tree.tag_configure("LOW", foreground=palette["accent_blue"])
    tree.tag_configure("INFO", foreground=palette["accent_green"])
    tree.tag_configure("TRUSTED", foreground=palette["accent_green"])

    if on_double_click is not None:
        tree.bind("<Double-1>", lambda _e: on_double_click())

    return container, tree


def create_kpi_card(
    parent: tk.Misc,
    title: str,
    accent: str,
    subtitle: str,
    palette: dict[str, str],
) -> tuple[tk.Frame, tk.Label]:
    """Create a clean industrial matte KPI metric card."""
    card = tk.Frame(
        parent,
        bg=palette["bg_card"],
        highlightthickness=1,
        highlightbackground=palette["border"],
    )
    tk.Frame(card, bg=accent, height=2).pack(fill=tk.X, side=tk.TOP)
    body = tk.Frame(card, bg=palette["bg_card"], padx=14, pady=10)
    body.pack(fill=tk.BOTH, expand=True)

    title_lbl = tk.Label(
        body,
        text=title,
        bg=palette["bg_card"],
        fg=palette["text_muted"],
        font=(FONT_FAMILY, 8, "bold"),
        anchor=tk.W,
        justify=tk.LEFT,
    )
    title_lbl.pack(fill=tk.X, anchor=tk.W)
    bind_dynamic_wrap(title_lbl, min_wrap=100, padding=20)

    val_lbl = tk.Label(
        body,
        text="0",
        bg=palette["bg_card"],
        fg=palette["text_primary"],
        font=(FONT_FAMILY, 21, "bold"),
        anchor=tk.W,
    )
    val_lbl.pack(fill=tk.X, pady=(4, 2), anchor=tk.W)

    sub_lbl = tk.Label(
        body,
        text=subtitle,
        bg=palette["bg_card"],
        fg=palette["text_secondary"],
        font=(FONT_FAMILY, 8),
        anchor=tk.W,
        justify=tk.LEFT,
    )
    sub_lbl.pack(fill=tk.X, anchor=tk.W)
    bind_dynamic_wrap(sub_lbl, min_wrap=100, padding=20)

    return card, val_lbl


def _short_device_label(device: Any) -> tuple[str, str]:
    """Produce compact title & subtitle lines for a port slot card."""
    raw_name = (getattr(device, "name", "") or "USB Device").strip()
    raw_class = (getattr(device, "device_class", "") or "").strip()
    raw_mfg = (getattr(device, "manufacturer", "") or "").strip()

    low_name = raw_name.lower()
    low_cls = raw_class.lower()
    if "camera" in low_name or "camera" in low_cls or "image" in low_cls:
        title = "Camera"
    elif "bluetooth" in low_name or "bluetooth" in low_cls:
        title = "Bluetooth"
    elif "storage" in low_name or "mass" in low_cls or "disk" in low_cls:
        title = "Mass Storage"
    elif "hid" in low_cls or "input" in low_name or "keyboard" in low_name or "mouse" in low_name:
        title = "HID Input"
    elif "composite" in low_name:
        title = "Composite"
    elif "audio" in low_name or "audio" in low_cls:
        title = "Audio"
    elif "hub" in low_name:
        title = "USB Hub"
    else:
        title = raw_name[:14] + ("…" if len(raw_name) > 14 else "")

    sub_src = raw_mfg if raw_mfg and not raw_mfg.startswith("(Standard") else raw_name
    sub = sub_src[:17] + ("…" if len(sub_src) > 17 else "")
    return title, sub


class USBPortMapWidget(tk.Frame):
    """Responsive 8-Port Hardware Architecture strip for live USB devices."""

    def __init__(
        self,
        parent: tk.Misc,
        palette: dict[str, str],
        port_count: int = 8,
        on_select: Callable[[Any], None] | None = None,
        on_inspect: Callable[[Any], None] | None = None,
    ) -> None:
        super().__init__(
            parent,
            bg=palette["bg_card"],
            highlightthickness=1,
            highlightbackground=palette["border"],
            padx=14,
            pady=12,
        )
        self.palette = palette
        self.port_count = port_count
        self.on_select = on_select
        self.on_inspect = on_inspect
        self._cols = 0
        self._slot_devices: list[Any] = [None] * port_count
        self._slots: list[dict[str, Any]] = []

        # Header row
        hdr = tk.Frame(self, bg=palette["bg_card"])
        hdr.pack(fill=tk.X, pady=(0, 10))

        tk.Label(
            hdr,
            text=f"USB PORT MAP & STATUS  //  {port_count}-PORT ARCHITECTURE",
            bg=palette["bg_card"],
            fg=palette["text_primary"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor=tk.W,
        ).pack(side=tk.LEFT)

        self.lbl_summary = tk.Label(
            hdr,
            text="0 ACTIVE  •  CLICK PORT TO SELECT",
            bg=palette["bg_card"],
            fg=palette["text_muted"],
            font=(FONT_MONO, 8),
            anchor=tk.E,
        )
        self.lbl_summary.pack(side=tk.RIGHT)

        # Responsive grid host
        self.grid_host = tk.Frame(self, bg=palette["bg_card"])
        self.grid_host.pack(fill=tk.X)

        for idx in range(port_count):
            slot = self._create_slot(idx)
            self._slots.append(slot)

        self.grid_host.bind("<Configure>", self._on_resize, add="+")
        self._apply_grid(4)

    def _create_slot(self, idx: int) -> dict[str, Any]:
        p = self.palette
        card = tk.Frame(
            self.grid_host,
            bg=p["bg_input"],
            highlightthickness=1,
            highlightbackground=p["border"],
            padx=9,
            pady=8,
        )

        top = tk.Frame(card, bg=p["bg_input"])
        top.pack(fill=tk.X)

        lbl_port = tk.Label(
            top,
            text=f"PORT {idx + 1:02d}",
            bg=p["bg_input"],
            fg=p["text_muted"],
            font=(FONT_MONO, 7, "bold"),
            anchor=tk.W,
        )
        lbl_port.pack(side=tk.LEFT)

        lbl_dot = tk.Label(
            top,
            text="●",
            bg=p["bg_input"],
            fg=p["text_muted"],
            font=(FONT_FAMILY, 8),
            anchor=tk.E,
        )
        lbl_dot.pack(side=tk.RIGHT)

        lbl_title = tk.Label(
            card,
            text="Empty Slot",
            bg=p["bg_input"],
            fg=p["text_muted"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor=tk.W,
        )
        lbl_title.pack(fill=tk.X, pady=(4, 1))

        lbl_sub = tk.Label(
            card,
            text="No device",
            bg=p["bg_input"],
            fg=p["text_muted"],
            font=(FONT_FAMILY, 7),
            anchor=tk.W,
        )
        lbl_sub.pack(fill=tk.X, pady=(0, 5))

        lbl_status = tk.Label(
            card,
            text="• EMPTY",
            bg=p["bg_input"],
            fg=p["text_muted"],
            font=(FONT_MONO, 7, "bold"),
            anchor=tk.W,
        )
        lbl_status.pack(fill=tk.X)

        widgets = (card, top, lbl_port, lbl_dot, lbl_title, lbl_sub, lbl_status)
        for w in widgets:
            w.bind("<Button-1>", lambda _e, i=idx: self._handle_click(i))
            w.bind("<Double-1>", lambda _e, i=idx: self._handle_double_click(i))
            w.bind("<Enter>", lambda _e, i=idx: self._set_hover(i, True))
            w.bind("<Leave>", lambda _e, i=idx: self._set_hover(i, False))

        return {
            "card": card,
            "top": top,
            "port": lbl_port,
            "dot": lbl_dot,
            "title": lbl_title,
            "sub": lbl_sub,
            "status": lbl_status,
            "widgets": widgets,
            "base_border": p["border"],
        }

    def _on_resize(self, event) -> None:
        cols = self.port_count if event.width >= 960 else 4
        if cols != self._cols:
            self._apply_grid(cols)

    def _apply_grid(self, cols: int) -> None:
        self._cols = cols
        for c in range(self.port_count):
            self.grid_host.grid_columnconfigure(c, weight=0, uniform="")
        for c in range(cols):
            self.grid_host.grid_columnconfigure(c, weight=1, uniform="port_slot")

        for idx, slot in enumerate(self._slots):
            r = idx // cols
            c = idx % cols
            slot["card"].grid(row=r, column=c, sticky="nsew", padx=4, pady=4)

    def _set_hover(self, idx: int, hovering: bool) -> None:
        if self._slot_devices[idx] is None:
            return
        slot = self._slots[idx]
        p = self.palette
        border = p["accent_cyan"] if hovering else slot["base_border"]
        slot["card"].configure(highlightbackground=border)

    def _handle_click(self, idx: int) -> None:
        dev = self._slot_devices[idx]
        if dev is not None and self.on_select is not None:
            self.on_select(dev)

    def _handle_double_click(self, idx: int) -> None:
        dev = self._slot_devices[idx]
        if dev is not None and self.on_inspect is not None:
            self.on_inspect(dev)

    def update_devices(self, devices: list[Any], trusted_fps: set[str]) -> dict[str, str]:
        """Populate the 8 hardware slots from live connected devices and return port labels."""
        p = self.palette
        port_map: dict[str, str] = {}
        self._slot_devices = [None] * self.port_count

        for idx, dev in enumerate(devices):
            key = getattr(dev, "instance_key", str(idx))
            port_map[key] = f"PORT {idx + 1:02d}"
            if idx < self.port_count:
                self._slot_devices[idx] = dev

        for idx in range(self.port_count):
            slot = self._slots[idx]
            dev = self._slot_devices[idx]

            if dev is None:
                bg = p["bg_input"]
                border = p["border"]
                slot["base_border"] = border
                slot["card"].configure(bg=bg, highlightbackground=border, cursor="arrow")
                for w in slot["widgets"][1:]:
                    w.configure(bg=bg, cursor="arrow")
                slot["port"].configure(fg=p["text_muted"])
                slot["dot"].configure(fg=p["border"])
                slot["title"].configure(text=f"Port {idx + 1:02d}", fg=p["text_muted"])
                slot["sub"].configure(text="Available", fg=p["text_muted"])
                slot["status"].configure(text="• EMPTY", fg=p["text_muted"])
                continue

            is_trusted = getattr(dev, "fingerprint", "") in trusted_fps
            level = (getattr(dev, "review_level", "REVIEW") or "REVIEW").upper()
            title, sub = _short_device_label(dev)

            if is_trusted:
                dot_col = p["accent_green"]
                status_txt = "• TRUSTED"
                border = "#1D4638"
            elif level == "INFO":
                dot_col = p["accent_green"]
                status_txt = "• INFO"
                border = "#1D4638"
            elif level == "LOW":
                dot_col = p["accent_blue"]
                status_txt = "• LOW"
                border = "#1F3B52"
            else:
                dot_col = p["accent_amber"]
                status_txt = "• REVIEW"
                border = "#4A3718"

            bg = p["bg_card_alt"]
            slot["base_border"] = border
            slot["card"].configure(bg=bg, highlightbackground=border, cursor="hand2")
            for w in slot["widgets"][1:]:
                w.configure(bg=bg, cursor="hand2")
            slot["port"].configure(fg=p["text_secondary"])
            slot["dot"].configure(fg=dot_col)
            slot["title"].configure(text=title, fg=p["text_primary"])
            slot["sub"].configure(text=sub, fg=p["text_secondary"])
            slot["status"].configure(text=status_txt, fg=dot_col)

        extra = f"  (+{len(devices) - self.port_count} MORE)" if len(devices) > self.port_count else ""
        self.lbl_summary.configure(
            text=f"{len(devices):02d} ACTIVE ENDPOINTS{extra}  •  DOUBLE-CLICK TO INSPECT"
        )
        return port_map