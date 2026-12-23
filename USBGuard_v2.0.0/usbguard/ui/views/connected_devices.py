"""Connected Devices inventory view."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from usbguard.core.models import USBDevice
from usbguard.ui.theme import FONT_FAMILY
from usbguard.ui.views.base import BaseView
from usbguard.ui.widgets import create_table, make_button


class ConnectedDevicesView(BaseView):
    title = "Connected Devices"
    subtitle = "Live USB inventory & descriptors"

    def __init__(self, parent: tk.Misc, app) -> None:
        super().__init__(parent, app)
        p = self.palette
        self._devices_by_iid: dict[str, USBDevice] = {}

        card = tk.Frame(
            self,
            bg=p["bg_card"],
            highlightthickness=1,
            highlightbackground=p["border"],
            padx=16,
            pady=14,
        )
        card.pack(fill=tk.BOTH, expand=True, padx=18, pady=14)

        tk.Label(
            card,
            text="CONNECTED & MONITORED USB INVENTORY",
            bg=p["bg_card"],
            fg=p["text_primary"],
            font=(FONT_FAMILY, 11, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X)

        self.count_lbl = tk.Label(
            card,
            text="0 connected device(s) displayed",
            bg=p["bg_card"],
            fg=p["text_secondary"],
            font=(FONT_FAMILY, 9),
            anchor=tk.W,
        )
        self.count_lbl.pack(fill=tk.X, pady=(2, 10))

        toolbar = tk.Frame(card, bg=p["bg_card"])
        toolbar.pack(fill=tk.X, pady=(0, 10))

        tk.Label(toolbar, text="Filter:", bg=p["bg_card"], fg=p["text_secondary"], font=(FONT_FAMILY, 9)).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh())
        tk.Entry(
            toolbar,
            textvariable=self.search_var,
            width=22,
            bg=p["bg_input"],
            fg=p["text_primary"],
            insertbackground=p["text_primary"],
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=p["border"],
        ).pack(side=tk.LEFT, padx=(0, 8), ipady=4)

        self.level_var = tk.StringVar(value="ALL")
        cb_lvl = ttk.Combobox(
            toolbar, textvariable=self.level_var, values=("ALL", "REVIEW", "LOW", "INFO"),
            state="readonly", width=9, style="Dark.TCombobox",
        )
        cb_lvl.pack(side=tk.LEFT, padx=(0, 8))
        cb_lvl.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        self.trust_var = tk.StringVar(value="ALL")
        cb_trust = ttk.Combobox(
            toolbar, textvariable=self.trust_var, values=("ALL", "TRUSTED", "UNTRUSTED"),
            state="readonly", width=11, style="Dark.TCombobox",
        )
        cb_trust.pack(side=tk.LEFT, padx=(0, 8))
        cb_trust.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        make_button(
            toolbar, "View Full Details", self._view_details,
            p["accent_cyan"], p["btn_dark_text"], padx=10, pady=6, font_size=8,
        ).pack(side=tk.RIGHT)
        make_button(
            toolbar, "Trust / Untrust Selected", self._toggle_trust,
            p["accent_green"], p["btn_dark_text"], padx=10, pady=6, font_size=8,
        ).pack(side=tk.RIGHT, padx=(0, 6))

        columns = [
            ("name", "Device Name", 180),
            ("manufacturer", "Manufacturer", 160),
            ("vid", "VID", 68),
            ("pid", "PID", 68),
            ("serial", "Serial Number", 170),
            ("device_class", "Device Class", 95),
            ("level", "Level", 75),
            ("trusted", "Trusted", 70),
        ]
        wrap, self.tree = create_table(card, columns, p, height=14, on_double_click=self._view_details)
        wrap.pack(fill=tk.BOTH, expand=True)

    def _selected_device(self) -> USBDevice | None:
        sel = self.tree.selection()
        return self._devices_by_iid.get(sel[0]) if sel else None

    def _toggle_trust(self) -> None:
        dev = self._selected_device()
        if dev is not None:
            self.app.toggle_trust(dev)

    def _view_details(self) -> None:
        dev = self._selected_device()
        if dev is not None:
            self.app.open_device_details(dev)

    def refresh(self) -> None:
        connected = self.app.devices.list_connected()
        trusted_fps = self.app.trusted.trusted_fingerprints()
        q = self.search_var.get().strip().lower()
        lvl = self.level_var.get().upper()
        tr = self.trust_var.get().upper()

        self.tree.delete(*self.tree.get_children())
        self._devices_by_iid.clear()
        shown = 0
        for d in connected:
            is_trusted = d.fingerprint in trusted_fps
            if lvl != "ALL" and d.review_level.upper() != lvl:
                continue
            if tr == "TRUSTED" and not is_trusted:
                continue
            if tr == "UNTRUSTED" and is_trusted:
                continue
            hay = f"{d.name} {d.manufacturer} {d.vid} {d.pid} {d.serial_number} {d.device_class} {d.device_path}".lower()
            if q and q not in hay:
                continue
            tag = "even" if shown % 2 == 0 else "odd"
            iid = self.tree.insert(
                "",
                tk.END,
                values=(
                    d.name,
                    d.manufacturer,
                    d.vid or "----",
                    d.pid or "----",
                    d.serial_number or "Unavailable",
                    d.device_class,
                    d.review_level,
                    "Yes" if is_trusted else "No",
                ),
                tags=(tag, d.review_level),
            )
            self._devices_by_iid[iid] = d
            shown += 1

        self.count_lbl.configure(text=f"{shown} connected device(s) displayed")
