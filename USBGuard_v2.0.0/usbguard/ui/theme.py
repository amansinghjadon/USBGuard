"""Industrial Graphite & Emerald themes + modern ttk styling for USBGuard."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

_GRAPHITE_EMERALD: dict[str, str] = {
    "bg_root": "#0E1114",
    "bg_sidebar": "#12161A",
    "bg_header": "#12161A",
    "bg_card": "#161B20",
    "bg_card_alt": "#1B2128",
    "bg_input": "#0C0F12",
    "bg_nav_active": "#182924",
    "bg_row_even": "#151A1F",
    "bg_row_odd": "#181E24",
    "bg_row_sel": "#1C342D",
    "border": "#262E36",
    "text_primary": "#EDF2F7",
    "text_secondary": "#9AA5B1",
    "text_muted": "#687482",
    "accent_cyan": "#10B981",       # Emerald primary accent across views
    "accent_cyan_dark": "#14332A",
    "accent_blue": "#38BDF8",
    "accent_green": "#10B981",
    "accent_green_bg": "#122E25",
    "accent_amber": "#E5A024",
    "accent_amber_bg": "#302512",
    "accent_red": "#DC4C4C",
    "accent_red_bg": "#33181A",
    "btn_dark_text": "#0A110E",
    "btn_light_text": "#F8FAFC",
}

THEMES: dict[str, dict[str, str]] = {
    "graphite_emerald": _GRAPHITE_EMERALD,
    # Existing saved settings using 'cyber_navy' automatically get the upgraded palette
    "cyber_navy": _GRAPHITE_EMERALD,
    "slate_dark": {
        "bg_root": "#121417",
        "bg_sidebar": "#171A1E",
        "bg_header": "#171A1E",
        "bg_card": "#1C2026",
        "bg_card_alt": "#22272E",
        "bg_input": "#0F1114",
        "bg_nav_active": "#1E2B38",
        "bg_row_even": "#1A1E24",
        "bg_row_odd": "#1E232A",
        "bg_row_sel": "#233A4D",
        "border": "#2C333D",
        "text_primary": "#EAEEF3",
        "text_secondary": "#9BA5B2",
        "text_muted": "#6B7685",
        "accent_cyan": "#38BDF8",
        "accent_cyan_dark": "#163042",
        "accent_blue": "#60A5FA",
        "accent_green": "#22C55E",
        "accent_green_bg": "#142E20",
        "accent_amber": "#EAB308",
        "accent_amber_bg": "#332810",
        "accent_red": "#E05252",
        "accent_red_bg": "#36191B",
        "btn_dark_text": "#0B0E11",
        "btn_light_text": "#F8FAFC",
    },
}

FONT_FAMILY = "Segoe UI"
FONT_MONO = "Consolas"


def get_palette(theme_name: str = "graphite_emerald") -> dict[str, str]:
    return THEMES.get(theme_name, THEMES["graphite_emerald"])


def apply_ttk_theme(root: tk.Misc, theme_name: str = "graphite_emerald") -> dict[str, str]:
    """Configure crisp matte dark ttk styles across tables, scrollbars, and inputs."""
    p = get_palette(theme_name)
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    # Remove dated 3D sunken border around Treeview tables
    style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])

    style.configure(
        "Treeview",
        background=p["bg_row_even"],
        foreground=p["text_primary"],
        fieldbackground=p["bg_row_even"],
        borderwidth=0,
        relief="flat",
        rowheight=34,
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
        foreground=p["text_secondary"],
        relief="flat",
        borderwidth=0,
        font=(FONT_FAMILY, 9, "bold"),
        padding=(10, 8),
    )
    style.map(
        "Treeview.Heading",
        background=[("active", p["border"])],
        foreground=[("active", p["text_primary"])],
    )

    style.configure(
        "Dark.TCombobox",
        fieldbackground=p["bg_input"],
        background=p["bg_card_alt"],
        foreground=p["text_primary"],
        arrowcolor=p["text_secondary"],
        bordercolor=p["border"],
        lightcolor=p["border"],
        darkcolor=p["border"],
        padding=5,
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
        troughcolor=p["bg_card"],
        bordercolor=p["bg_card"],
        arrowcolor=p["text_muted"],
        relief="flat",
    )
    style.configure(
        "Dark.Horizontal.TScrollbar",
        background=p["border"],
        troughcolor=p["bg_card"],
        bordercolor=p["bg_card"],
        arrowcolor=p["text_muted"],
        relief="flat",
    )
    return p