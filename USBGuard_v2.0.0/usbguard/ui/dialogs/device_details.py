"""Full-width responsive USB Device Details & Heuristic Analysis modal."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

from usbguard.analysis.heuristics import HeuristicAnalyzer, SECURITY_DISCLAIMER
from usbguard.core.models import (
    REVIEW_LEVEL_INFO,
    REVIEW_LEVEL_LOW,
    USBDevice,
)
from usbguard.ui.theme import FONT_FAMILY, FONT_MONO
from usbguard.ui.widgets import ScrollableFrame, bind_dynamic_wrap, make_button


class DeviceDetailsDialog(tk.Toplevel):
    """Displays all 14+ descriptors and heuristic evidence across full modal width."""

    def __init__(
        self,
        parent: tk.Misc,
        device: USBDevice,
        is_trusted: bool,
        analyzer: HeuristicAnalyzer,
        palette: dict[str, str],
        on_toggle_trust: Callable[[USBDevice], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.device = device
        self.palette = palette
        self.title(f"USB Device Details — {device.name}")
        self.configure(bg=palette["bg_root"])
        self.geometry("760x620")
        self.minsize(600, 480)
        self.transient(parent.winfo_toplevel())

        analysis = analyzer.analyze(device, is_trusted=is_trusted)

        badge_bg = palette["accent_amber_bg"]
        badge_fg = palette["accent_amber"]
        if analysis.level == REVIEW_LEVEL_INFO:
            badge_bg = palette["accent_green_bg"]
            badge_fg = palette["accent_green"]
        elif analysis.level == REVIEW_LEVEL_LOW:
            badge_bg = palette["accent_cyan_dark"]
            badge_fg = palette["accent_cyan"]

        # Header
        header = tk.Frame(self, bg=palette["bg_header"], padx=20, pady=14)
        header.pack(fill=tk.X)
        top_row = tk.Frame(header, bg=palette["bg_header"])
        top_row.pack(fill=tk.X)
        tk.Label(
            top_row,
            text=device.name,
            bg=palette["bg_header"],
            fg=palette["text_primary"],
            font=(FONT_FAMILY, 15, "bold"),
            anchor=tk.W,
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Label(
            top_row,
            text=f"  {analysis.level}  ",
            bg=badge_bg,
            fg=badge_fg,
            font=(FONT_FAMILY, 9, "bold"),
            padx=8,
            pady=4,
        ).pack(side=tk.RIGHT)

        tk.Label(
            header,
            text=f"Fingerprint: {device.fingerprint}   |   Instance Key: {device.instance_key}",
            bg=palette["bg_header"],
            fg=palette["text_secondary"],
            font=(FONT_MONO, 8),
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(6, 0))

        # Scrollable full-width content (fixes the v1.0.0 empty right-half bug)
        scroll = ScrollableFrame(self, bg=palette["bg_root"])
        scroll.pack(fill=tk.BOTH, expand=True, padx=14, pady=10)
        inner = scroll.inner

        # Card 1: Descriptors & Telemetry
        desc_card = tk.Frame(
            inner,
            bg=palette["bg_card"],
            highlightthickness=1,
            highlightbackground=palette["border"],
            padx=16,
            pady=14,
        )
        desc_card.pack(fill=tk.X, expand=True, pady=(0, 12))
        tk.Label(
            desc_card,
            text="USB DEVICE DESCRIPTORS & TELEMETRY",
            bg=palette["bg_card"],
            fg=palette["accent_cyan"],
            font=(FONT_FAMILY, 10, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(0, 10))

        grid = tk.Frame(desc_card, bg=palette["bg_card"])
        grid.pack(fill=tk.X, expand=True)
        grid.grid_columnconfigure(0, weight=0, minsize=185)
        grid.grid_columnconfigure(1, weight=1)

        fields = [
            ("Device Name", device.name),
            ("Manufacturer", device.manufacturer or "Unavailable"),
            ("Product Description", device.product or "Unavailable"),
            ("Vendor ID (VID)", device.vid or "Unavailable"),
            ("Product ID (PID)", device.pid or "Unavailable"),
            ("Serial Number", device.serial_number or "Unavailable"),
            ("Serial Classification", analysis.serial_classification),
            ("Device Class", device.device_class or "Unknown"),
            ("Device Path / Instance ID", device.device_path or "Unavailable"),
            ("Bus / Speed", device.bus_speed_display),
            ("Platform", device.platform or "Unknown"),
            ("Connection Status", "Connected" if device.connected else "Disconnected"),
            ("First Observed", device.first_seen or "Unavailable"),
            ("Last Observed", device.last_seen or "Unavailable"),
            ("Trusted Status", "Trusted" if is_trusted else "Not Trusted"),
        ]
        for idx, (label, val) in enumerate(fields):
            tk.Label(
                grid,
                text=f"{label}:",
                bg=palette["bg_card"],
                fg=palette["text_secondary"],
                font=(FONT_FAMILY, 9),
                anchor=tk.NW,
            ).grid(row=idx, column=0, sticky="nw", pady=3, padx=(0, 12))

            val_color = palette["text_muted"] if val == "Unavailable" else palette["text_primary"]
            if label == "Trusted Status":
                val_color = palette["accent_green"] if is_trusted else palette["accent_amber"]
            val_lbl = tk.Label(
                grid,
                text=val,
                bg=palette["bg_card"],
                fg=val_color,
                font=(FONT_MONO if "Path" in label or "ID" in label else FONT_FAMILY, 9),
                anchor=tk.W,
                justify=tk.LEFT,
            )
            val_lbl.grid(row=idx, column=1, sticky="ew", pady=3)
            bind_dynamic_wrap(val_lbl, min_wrap=260, padding=250)

        # Card 2: Heuristic Security Analysis
        sec_card = tk.Frame(
            inner,
            bg=palette["bg_card"],
            highlightthickness=1,
            highlightbackground=palette["border"],
            padx=16,
            pady=14,
        )
        sec_card.pack(fill=tk.X, expand=True, pady=(0, 12))
        tk.Label(
            sec_card,
            text="HEURISTIC SECURITY ANALYSIS",
            bg=palette["bg_card"],
            fg=palette["accent_amber"],
            font=(FONT_FAMILY, 10, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(0, 8))

        tk.Label(
            sec_card,
            text="Review Indicators & Reasons:",
            bg=palette["bg_card"],
            fg=palette["text_primary"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(2, 4))
        for reason in analysis.reasons:
            lbl = tk.Label(
                sec_card,
                text=f"• {reason}",
                bg=palette["bg_card"],
                fg=palette["text_primary"],
                font=(FONT_FAMILY, 9),
                anchor=tk.W,
                justify=tk.LEFT,
            )
            lbl.pack(fill=tk.X, pady=1)
            bind_dynamic_wrap(lbl, min_wrap=300, padding=48)

        tk.Label(
            sec_card,
            text="Recommended Manual Verification Steps:",
            bg=palette["bg_card"],
            fg=palette["text_primary"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(10, 4))
        for rec in analysis.recommendations:
            lbl = tk.Label(
                sec_card,
                text=f"→ {rec}",
                bg=palette["bg_card"],
                fg=palette["text_secondary"],
                font=(FONT_FAMILY, 9),
                anchor=tk.W,
                justify=tk.LEFT,
            )
            lbl.pack(fill=tk.X, pady=1)
            bind_dynamic_wrap(lbl, min_wrap=300, padding=48)

        note_box = tk.Frame(
            sec_card,
            bg=palette["bg_card_alt"],
            highlightthickness=1,
            highlightbackground=palette["border"],
            padx=12,
            pady=8,
        )
        note_box.pack(fill=tk.X, pady=(12, 0))
        note_lbl = tk.Label(
            note_box,
            text=SECURITY_DISCLAIMER,
            bg=palette["bg_card_alt"],
            fg=palette["text_muted"],
            font=(FONT_FAMILY, 8),
            anchor=tk.W,
            justify=tk.LEFT,
        )
        note_lbl.pack(fill=tk.X)
        bind_dynamic_wrap(note_lbl, min_wrap=300, padding=64)

        # Footer buttons
        footer = tk.Frame(self, bg=palette["bg_header"], padx=20, pady=10)
        footer.pack(fill=tk.X)
        if on_toggle_trust is not None:
            btn_text = "Remove from Trusted" if is_trusted else "Trust This Device"
            btn_bg = palette["accent_red"] if is_trusted else palette["accent_green"]
            btn_fg = palette["btn_light_text"] if is_trusted else palette["btn_dark_text"]

            def _toggle() -> None:
                on_toggle_trust(device)
                self.destroy()

            make_button(footer, btn_text, _toggle, btn_bg, btn_fg).pack(side=tk.LEFT)

        make_button(
            footer, "Close", self.destroy, palette["border"], palette["text_primary"], padx=18
        ).pack(side=tk.RIGHT)
