"""Device History view (SQLite audit trail; defaults Level filter to ALL)."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from usbguard.core.models import EVENT_TYPES
from usbguard.ui.theme import FONT_FAMILY
from usbguard.ui.views.base import BaseView
from usbguard.ui.widgets import create_table, make_button


class DeviceHistoryView(BaseView):
    title = "Device History"
    subtitle = "SQLite connection audit trail"

    def __init__(self, parent: tk.Misc, app) -> None:
        super().__init__(parent, app)
        p = self.palette

        card = tk.Frame(
            self,
            bg=p["bg_card"],
            highlightthickness=1,
            highlightbackground=p["border"],
            padx=16,
            pady=14,
        )
        card.pack(fill=tk.BOTH, expand=True, padx=18, pady=14)

        header = tk.Frame(card, bg=p["bg_card"])
        header.pack(fill=tk.X, pady=(0, 10))
        tk.Label(
            header,
            text="USB DEVICE CONNECTION HISTORY",
            bg=p["bg_card"],
            fg=p["text_primary"],
            font=(FONT_FAMILY, 11, "bold"),
        ).pack(side=tk.LEFT)
        self.count_lbl = tk.Label(
            header,
            text="0 event(s)",
            bg=p["bg_card"],
            fg=p["text_secondary"],
            font=(FONT_FAMILY, 9),
        )
        self.count_lbl.pack(side=tk.RIGHT)

        toolbar = tk.Frame(card, bg=p["bg_card"])
        toolbar.pack(fill=tk.X, pady=(0, 10))

        tk.Label(toolbar, text="Search:", bg=p["bg_card"], fg=p["text_secondary"], font=(FONT_FAMILY, 9)).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh())
        tk.Entry(
            toolbar,
            textvariable=self.search_var,
            width=16,
            bg=p["bg_input"],
            fg=p["text_primary"],
            insertbackground=p["text_primary"],
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=p["border"],
        ).pack(side=tk.LEFT, padx=(0, 8), ipady=3)

        tk.Label(toolbar, text="Event:", bg=p["bg_card"], fg=p["text_secondary"], font=(FONT_FAMILY, 9)).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        self.event_var = tk.StringVar(value="ALL")
        ev_cb = ttk.Combobox(
            toolbar,
            textvariable=self.event_var,
            values=("ALL", *EVENT_TYPES),
            state="readonly",
            width=14,
            style="Dark.TCombobox",
        )
        ev_cb.pack(side=tk.LEFT, padx=(0, 8))
        ev_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        # Fixed default: ALL (v1.0.0 screenshot had LOW selected which hid REVIEW events)
        tk.Label(toolbar, text="Level:", bg=p["bg_card"], fg=p["text_secondary"], font=(FONT_FAMILY, 9)).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        self.level_var = tk.StringVar(value="ALL")
        lvl_cb = ttk.Combobox(
            toolbar,
            textvariable=self.level_var,
            values=("ALL", "REVIEW", "LOW", "INFO"),
            state="readonly",
            width=9,
            style="Dark.TCombobox",
        )
        lvl_cb.pack(side=tk.LEFT, padx=(0, 8))
        lvl_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        tk.Label(toolbar, text="From (YYYY-MM-DD):", bg=p["bg_card"], fg=p["text_secondary"], font=(FONT_FAMILY, 8)).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        self.from_var = tk.StringVar()
        tk.Entry(
            toolbar,
            textvariable=self.from_var,
            width=11,
            bg=p["bg_input"],
            fg=p["text_primary"],
            insertbackground=p["text_primary"],
            relief=tk.FLAT,
            highlightthickness=1,
            highlightbackground=p["border"],
        ).pack(side=tk.LEFT, padx=(0, 6), ipady=3)

        make_button(
            toolbar, "Apply", self.refresh, p["accent_cyan"], p["btn_dark_text"], padx=10, pady=4, font_size=8
        ).pack(side=tk.LEFT, padx=(0, 4))
        make_button(
            toolbar, "Reset", self._reset_filters, p["border"], p["text_primary"], padx=8, pady=4, font_size=8
        ).pack(side=tk.LEFT)

        columns = [
            ("id", "ID", 52),
            ("timestamp", "Timestamp", 160),
            ("event_type", "Event Type", 130),
            ("device_name", "Device Name", 170),
            ("vid_pid", "VID : PID", 92),
            ("level", "Level", 72),
            ("reason", "Reason / Summary", 240),
        ]
        wrap, self.tree = create_table(card, columns, p, height=15)
        wrap.pack(fill=tk.BOTH, expand=True)

    def _reset_filters(self) -> None:
        self.search_var.set("")
        self.event_var.set("ALL")
        self.level_var.set("ALL")
        self.from_var.set("")
        self.refresh()

    def refresh(self) -> None:
        events = self.app.events.list_filtered(
            search=self.search_var.get(),
            event_type=self.event_var.get(),
            level=self.level_var.get(),
            date_from=self.from_var.get(),
            limit=500,
        )
        self.tree.delete(*self.tree.get_children())
        for idx, e in enumerate(events):
            tag = "even" if idx % 2 == 0 else "odd"
            self.tree.insert(
                "",
                tk.END,
                values=(
                    e.id or "",
                    e.timestamp,
                    e.event_type,
                    e.device_name,
                    f"{e.vid or '----'} : {e.pid or '----'}",
                    e.review_level,
                    e.review_reason,
                ),
                tags=(tag, e.review_level),
            )
        self.count_lbl.configure(text=f"{len(events)} event(s)")
