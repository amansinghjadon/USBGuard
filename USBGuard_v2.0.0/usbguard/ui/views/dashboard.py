"""Dashboard view: 8-Port Hardware Map, 4 KPI cards, live registry, distribution, and feed."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from usbguard.core.models import (
    REVIEW_LEVEL_INFO,
    REVIEW_LEVEL_LOW,
    REVIEW_LEVEL_REVIEW,
    USBDevice,
)
from usbguard.ui.theme import FONT_FAMILY, FONT_MONO
from usbguard.ui.views.base import BaseView
from usbguard.ui.widgets import (
    ScrollableFrame,
    USBPortMapWidget,
    create_kpi_card,
    create_table,
    make_button,
)


class DashboardView(BaseView):
    title = "Dashboard"
    subtitle = "Hardware port map & live USB telemetry"

    def __init__(self, parent: tk.Misc, app) -> None:
        super().__init__(parent, app)
        p = self.palette
        self._devices_by_iid: dict[str, USBDevice] = {}
        self._iid_by_instance_key: dict[str, str] = {}

        scroll = ScrollableFrame(self, bg=p["bg_root"])
        scroll.pack(fill=tk.BOTH, expand=True)
        body = tk.Frame(scroll.inner, bg=p["bg_root"], padx=18, pady=14)
        body.pack(fill=tk.BOTH, expand=True)

        # Row 1: 8-Port Hardware Architecture Map
        self.port_map = USBPortMapWidget(
            body,
            palette=p,
            port_count=8,
            on_select=self._select_device_in_table,
            on_inspect=self.app.open_device_details,
        )
        self.port_map.pack(fill=tk.X, pady=(0, 14))

        # Row 2: 4 responsive KPI cards
        kpi_row = tk.Frame(body, bg=p["bg_root"])
        kpi_row.pack(fill=tk.X, pady=(0, 14))
        for i in range(4):
            kpi_row.grid_columnconfigure(i, weight=1, uniform="kpi")

        c1, self.lbl_connected = create_kpi_card(
            kpi_row, "CURRENTLY CONNECTED", p["accent_cyan"], "Active USB peripherals", p
        )
        c2, self.lbl_events = create_kpi_card(
            kpi_row, "TOTAL CONNECTION EVENTS", p["accent_blue"], "Logged in SQLite history", p
        )
        c3, self.lbl_trusted = create_kpi_card(
            kpi_row, "TRUSTED DEVICES", p["accent_green"], "User-verified fingerprints", p
        )
        c4, self.lbl_review = create_kpi_card(
            kpi_row, "DEVICES REQUIRING REVIEW", p["accent_amber"], "Heuristic inspection queue", p
        )
        c1.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        c2.grid(row=0, column=1, sticky="nsew", padx=4)
        c3.grid(row=0, column=2, sticky="nsew", padx=4)
        c4.grid(row=0, column=3, sticky="nsew", padx=(8, 0))

        # Row 3: Connected Hardware Registry Card
        live_card = tk.Frame(
            body,
            bg=p["bg_card"],
            highlightthickness=1,
            highlightbackground=p["border"],
            padx=14,
            pady=12,
        )
        live_card.pack(fill=tk.BOTH, expand=True, pady=(0, 14))

        toolbar = tk.Frame(live_card, bg=p["bg_card"])
        toolbar.pack(fill=tk.X, pady=(0, 10))
        tk.Label(
            toolbar,
            text="CONNECTED HARDWARE REGISTRY",
            bg=p["bg_card"],
            fg=p["text_primary"],
            font=(FONT_FAMILY, 9, "bold"),
        ).pack(side=tk.LEFT, padx=(0, 10))

        ctrl = tk.Frame(toolbar, bg=p["bg_card"])
        ctrl.pack(side=tk.RIGHT)

        tk.Label(ctrl, text="Search:", bg=p["bg_card"], fg=p["text_secondary"], font=(FONT_FAMILY, 8)).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh())
        tk.Entry(
            ctrl,
            textvariable=self.search_var,
            width=16,
            bg=p["bg_input"],
            fg=p["text_primary"],
            insertbackground=p["text_primary"],
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=p["border"],
            font=(FONT_FAMILY, 8),
        ).pack(side=tk.LEFT, padx=(0, 8), ipady=4)

        tk.Label(ctrl, text="Level:", bg=p["bg_card"], fg=p["text_secondary"], font=(FONT_FAMILY, 8)).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        self.level_var = tk.StringVar(value="ALL")
        level_cb = ttk.Combobox(
            ctrl,
            textvariable=self.level_var,
            values=("ALL", "REVIEW", "LOW", "INFO"),
            state="readonly",
            width=8,
            style="Dark.TCombobox",
        )
        level_cb.pack(side=tk.LEFT, padx=(0, 8))
        level_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        make_button(
            ctrl, "Inspect Device", self._inspect_selected,
            p["bg_card_alt"], p["text_primary"], padx=10, pady=5, font_size=8,
        ).pack(side=tk.LEFT, padx=(0, 6))
        make_button(
            ctrl, "Trust / Untrust", self._toggle_trust_selected,
            p["accent_green"], p["btn_light_text"], padx=10, pady=5, font_size=8,
        ).pack(side=tk.LEFT)

        columns = [
            ("port", "Port", 68),
            ("name", "Device Name", 165),
            ("manufacturer", "Manufacturer", 145),
            ("vid", "Vendor ID", 72),
            ("pid", "Product ID", 74),
            ("serial", "Serial Number", 150),
            ("device_class", "Class", 82),
            ("level", "Level", 72),
            ("trusted", "Trusted", 64),
        ]
        table_wrap, self.tree = create_table(
            live_card, columns, p, height=8, on_double_click=self._inspect_selected
        )
        table_wrap.pack(fill=tk.BOTH, expand=True)

        # Row 4: Lower panels (Distribution + Live Security Console)
        bottom = tk.Frame(body, bg=p["bg_root"])
        bottom.pack(fill=tk.X)
        bottom.grid_columnconfigure(0, weight=1, uniform="bot")
        bottom.grid_columnconfigure(1, weight=1, uniform="bot")

        dist_card = tk.Frame(
            bottom,
            bg=p["bg_card"],
            highlightthickness=1,
            highlightbackground=p["border"],
            padx=14,
            pady=12,
        )
        dist_card.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        tk.Label(
            dist_card,
            text="LIVE REVIEW & TRUST DISTRIBUTION",
            bg=p["bg_card"],
            fg=p["text_primary"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(0, 8))
        self.dist_canvas = tk.Canvas(dist_card, height=96, bg=p["bg_card"], highlightthickness=0)
        self.dist_canvas.pack(fill=tk.X)
        self.dist_canvas.bind("<Configure>", lambda _e: self._draw_distribution())

        feed_card = tk.Frame(
            bottom,
            bg=p["bg_card"],
            highlightthickness=1,
            highlightbackground=p["border"],
            padx=14,
            pady=12,
        )
        feed_card.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        tk.Label(
            feed_card,
            text="LIVE SECURITY & CONNECTION CONSOLE",
            bg=p["bg_card"],
            fg=p["text_primary"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(0, 8))
        self.feed_list = tk.Listbox(
            feed_card,
            height=5,
            bg=p["bg_input"],
            fg=p["text_secondary"],
            selectbackground=p["bg_row_sel"],
            selectforeground=p["text_primary"],
            highlightthickness=1,
            highlightbackground=p["border"],
            relief=tk.FLAT,
            font=(FONT_MONO, 8),
        )
        self.feed_list.pack(fill=tk.BOTH, expand=True)

        self._last_dist = {REVIEW_LEVEL_REVIEW: 0, REVIEW_LEVEL_LOW: 0, REVIEW_LEVEL_INFO: 0}

    def _select_device_in_table(self, device: USBDevice) -> None:
        iid = self._iid_by_instance_key.get(device.instance_key)
        if iid:
            self.tree.selection_set(iid)
            self.tree.focus(iid)
            self.tree.see(iid)

    def _selected_device(self) -> USBDevice | None:
        sel = self.tree.selection()
        return self._devices_by_iid.get(sel[0]) if sel else None

    def _inspect_selected(self) -> None:
        dev = self._selected_device()
        if dev is not None:
            self.app.open_device_details(dev)

    def _toggle_trust_selected(self) -> None:
        dev = self._selected_device()
        if dev is not None:
            self.app.toggle_trust(dev)

    def _draw_distribution(self) -> None:
        c = self.dist_canvas
        p = self.palette
        c.delete("all")
        w = max(220, c.winfo_width())
        rows = [
            ("REVIEW (Inspect)", self._last_dist.get(REVIEW_LEVEL_REVIEW, 0), p["accent_amber"]),
            ("LOW (Limited)", self._last_dist.get(REVIEW_LEVEL_LOW, 0), p["accent_blue"]),
            ("INFO (Normal)", self._last_dist.get(REVIEW_LEVEL_INFO, 0), p["accent_green"]),
        ]
        total = max(1, sum(v for _, v, _ in rows))
        label_w = 115
        bar_x = label_w + 8
        bar_max = max(60, w - bar_x - 36)
        for idx, (label, val, color) in enumerate(rows):
            y = 12 + idx * 28
            c.create_text(0, y + 6, text=label, fill=p["text_secondary"], anchor="w", font=(FONT_FAMILY, 8, "bold"))
            c.create_rectangle(bar_x, y, bar_x + bar_max, y + 12, fill=p["bg_input"], outline="")
            fill_w = int((val / total) * bar_max) if val > 0 else 0
            if fill_w > 0:
                c.create_rectangle(bar_x, y, bar_x + fill_w, y + 12, fill=color, outline="")
            c.create_text(bar_x + bar_max + 10, y + 6, text=str(val), fill=p["text_primary"], anchor="w", font=(FONT_MONO, 8, "bold"))

    def refresh(self) -> None:
        connected = self.app.devices.list_connected()
        trusted_fps = self.app.trusted.trusted_fingerprints()
        dist = self.app.devices.review_distribution(connected_only=True)
        self._last_dist = dist

        # Update 8-Port Hardware Map and retrieve consistent port labels
        port_labels = self.port_map.update_devices(connected, trusted_fps)

        self.lbl_connected.configure(text=str(len(connected)))
        self.lbl_events.configure(text=str(self.app.events.count()))
        self.lbl_trusted.configure(text=str(len(trusted_fps)))
        self.lbl_review.configure(text=str(dist.get(REVIEW_LEVEL_REVIEW, 0)))

        q = self.search_var.get().strip().lower()
        lvl_filter = self.level_var.get().upper()

        self.tree.delete(*self.tree.get_children())
        self._devices_by_iid.clear()
        self._iid_by_instance_key.clear()
        idx = 0
        for d in connected:
            if lvl_filter != "ALL" and d.review_level.upper() != lvl_filter:
                continue
            port_label = port_labels.get(d.instance_key, "PORT --")
            hay = f"{port_label} {d.name} {d.manufacturer} {d.vid} {d.pid} {d.serial_number} {d.device_class}".lower()
            if q and q not in hay:
                continue
            is_trusted = d.fingerprint in trusted_fps
            tag = "even" if idx % 2 == 0 else "odd"
            status_tag = "TRUSTED" if is_trusted else d.review_level
            iid = self.tree.insert(
                "",
                tk.END,
                values=(
                    port_label,
                    d.name,
                    d.manufacturer,
                    d.vid or "----",
                    d.pid or "----",
                    d.serial_number or "Unavailable",
                    d.device_class,
                    d.review_level,
                    "Yes" if is_trusted else "No",
                ),
                tags=(tag, status_tag),
            )
            self._devices_by_iid[iid] = d
            self._iid_by_instance_key[d.instance_key] = iid
            idx += 1

        self._draw_distribution()

        # Recent notifications + connection events feed
        self.feed_list.delete(0, tk.END)
        entries: list[str] = []
        for note in self.app.notifier.recent(8):
            entries.append(f"[{note.timestamp[-8:]}] {note.title}: {note.message}")
        for evt in self.app.events.recent(8):
            ts_short = evt.timestamp[11:19] if len(evt.timestamp) >= 19 else evt.timestamp
            entries.append(f"[{ts_short}] {evt.event_type}: {evt.device_name} ({evt.review_level})")
        if not entries:
            self.feed_list.insert(tk.END, "Monitoring active. Connect/disconnect a USB device to log events.")
        else:
            for line in entries[:10]:
                self.feed_list.insert(tk.END, line)