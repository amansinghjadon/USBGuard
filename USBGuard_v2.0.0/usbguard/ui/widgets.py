"""Reusable responsive Tkinter widgets (fixes all clipping & wrap bugs)."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from usbguard.ui.theme import FONT_FAMILY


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
    """Render the cyan USB-shield emblem matching USBGuard v1.0.0 branding."""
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
        fill=palette["bg_card_alt"],
        outline=palette["accent_cyan"],
        width=max(2, int(s * 0.06)),
        smooth=False,
    )
    # Minimal USB trident icon
    stem_x = cx
    canvas.create_line(
        stem_x, s * 0.72, stem_x, s * 0.30,
        fill=palette["accent_green"],
        width=max(2, int(s * 0.055)),
        capstyle=tk.ROUND,
    )
    # Base dot
    r = s * 0.065
    canvas.create_oval(stem_x - r, s * 0.72 - r, stem_x + r, s * 0.72 + r,
                       fill=palette["accent_green"], outline="")
    # Top triangle
    canvas.create_polygon(
        stem_x, s * 0.24,
        stem_x - s * 0.075, s * 0.36,
        stem_x + s * 0.075, s * 0.36,
        fill=palette["accent_cyan"], outline="",
    )
    # Left branch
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
    # Right branch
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
    weight = "bold" if bold else "normal"
    return tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=bg,
        activeforeground=fg,
        disabledforeground="#49607A",
        relief=tk.FLAT,
        bd=0,
        cursor="hand2",
        padx=padx,
        pady=pady,
        font=(FONT_FAMILY, font_size, weight),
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
        # Ensures inner frame always fills the full canvas width (fixes empty right-half bug)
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
        tree.column(cid, width=width, minwidth=max(60, int(width * 0.5)), anchor=tk.W, stretch=True)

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
    tree.tag_configure("LOW", foreground=palette["accent_cyan"])
    tree.tag_configure("INFO", foreground=palette["accent_green"])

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
    card = tk.Frame(parent, bg=palette["bg_card"], highlightthickness=1, highlightbackground=palette["border"])
    tk.Frame(card, bg=accent, height=3).pack(fill=tk.X, side=tk.TOP)
    body = tk.Frame(card, bg=palette["bg_card"], padx=14, pady=10)
    body.pack(fill=tk.BOTH, expand=True)

    title_lbl = tk.Label(
        body,
        text=title,
        bg=palette["bg_card"],
        fg=palette["text_secondary"],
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
        font=(FONT_FAMILY, 22, "bold"),
        anchor=tk.W,
    )
    val_lbl.pack(fill=tk.X, pady=(6, 4), anchor=tk.W)

    sub_lbl = tk.Label(
        body,
        text=subtitle,
        bg=palette["bg_card"],
        fg=accent,
        font=(FONT_FAMILY, 8),
        anchor=tk.W,
        justify=tk.LEFT,
    )
    sub_lbl.pack(fill=tk.X, anchor=tk.W)
    bind_dynamic_wrap(sub_lbl, min_wrap=100, padding=20)

    return card, val_lbl
