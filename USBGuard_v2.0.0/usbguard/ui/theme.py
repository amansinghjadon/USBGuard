"""Preserved `cyber_navy` (and `slate_dark`) themes + ttk styling for USBGuard."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

THEMES: dict[str, dict[str, str]] = {
    "cyber_navy": {
        "bg_root": "#09111F",
        "bg_sidebar": "#0D1729",
        "bg_header": "#0B1526",
        "bg_card": "#101E33",
        "bg_card_alt": "#0C1829",
        "bg_input": "#0A1424",
        "bg_nav_active": "#113A4E",
        "bg_row_even": "#0E1A2D",
        "bg_row_odd": "#122138",
        "bg_row_sel": "#154B63",
        "border": "#1F3552",
        "text_primary": "#E6EEF8",
        "text_secondary": "#94A8C2",
        "text_muted": "#6D83A1",
        "accent_cyan": "#1CC8DC",
        "accent_cyan_dark": "#0F3D4B",
        "accent_blue": "#3898FF",
        "accent_green": "#2EC47E",
        "accent_green_bg": "#11382C",
        "accent_amber": "#F2AA2E",
        "accent_amber_bg": "#3A2B12",
        "accent_red": "#EF5350",
        "accent_red_bg": "#3A1719",
        "btn_dark_text": "#06111B",
        "btn_light_text": "#FFFFFF",
    },
    "slate_dark": {
        "bg_root": "#11161D",
        "bg_sidebar": "#161D26",
        "bg_header": "#141B23",
        "bg_card": "#1B2430",
        "bg_card_alt": "#161E28",
        "bg_input": "#0F151C",
        "bg_nav_active": "#1E3B4A",
        "bg_row_even": "#18202B",
        "bg_row_odd": "#1D2735",
        "bg_row_sel": "#234C61",
        "border": "#2B384A",
        "text_primary": "#E8EDF2",
        "text_secondary": "#9BA9BA",
        "text_muted": "#728196",
        "accent_cyan": "#22B8CF",
        "accent_cyan_dark": "#15363E",
        "accent_blue": "#4DABF7",
        "accent_green": "#37B27A",
        "accent_green_bg": "#143528",
        "accent_amber": "#F59F00",
        "accent_amber_bg": "#38280E",
        "accent_red": "#E8594F",
        "accent_red_bg": "#391819",
        "btn_dark_text": "#0B1117",
        "btn_light_text": "#FFFFFF",
    },
}

FONT_FAMILY = "Segoe UI"
FONT_MONO = "Consolas"


def get_palette(theme_name: str = "cyber_navy") -> dict[str, str]:
    return THEMES.get(theme_name, THEMES["cyber_navy"])


def apply_ttk_theme(root: tk.Misc, theme_name: str = "cyber_navy") -> dict[str, str]:
    """Configure crisp dark ttk styles across tables, scrollbars, and inputs."""
    p = get_palette(theme_name)
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(
        "Treeview",
        background=p["bg_row_even"],
        foreground=p["text_primary"],
        fieldbackground=p["bg_row_even"],
        borderwidth=0,
        rowheight=28,
        font=(FONT_FAMILY, 9),
    )
    style.map(
        "Treeview",
        background=[("selected", p["bg_row_sel"])],
        foreground=[("selected", p["btn_light_text"])],
    )
    style.configure(
        "Treeview.Heading",
        background=p["bg_card_alt"],
        foreground=p["accent_cyan"],
        relief="flat",
        borderwidth=1,
        font=(FONT_FAMILY, 9, "bold"),
        padding=(8, 6),
    )
    style.map(
        "Treeview.Heading",
        background=[("active", p["border"])],
    )

    style.configure(
        "Dark.TCombobox",
        fieldbackground=p["bg_input"],
        background=p["bg_card"],
        foreground=p["text_primary"],
        arrowcolor=p["accent_cyan"],
        bordercolor=p["border"],
        lightcolor=p["border"],
        darkcolor=p["border"],
        padding=4,
    )
    style.map(
        "Dark.TCombobox",
        fieldbackground=[("readonly", p["bg_input"])],
        foreground=[("readonly", p["text_primary"])],
        selectbackground=[("readonly", p["bg_input"])],
        selectforeground=[("readonly", p["text_primary"])],
    )

    style.configure(
        "Dark.Vertical.TScrollbar",
        background=p["border"],
        troughcolor=p["bg_card_alt"],
        bordercolor=p["bg_card_alt"],
        arrowcolor=p["text_secondary"],
    )
    style.configure(
        "Dark.Horizontal.TScrollbar",
        background=p["border"],
        troughcolor=p["bg_card_alt"],
        bordercolor=p["bg_card_alt"],
        arrowcolor=p["text_secondary"],
    )
    return p
