"""Security Analysis view with conservative heuristic engine banner and queue."""

from __future__ import annotations

import tkinter as tk

from usbguard.analysis.heuristics import SECURITY_DISCLAIMER
from usbguard.core.models import (
    REVIEW_LEVEL_INFO,
    REVIEW_LEVEL_LOW,
    REVIEW_LEVEL_REVIEW,
    USBDevice,
)
from usbguard.ui.theme import FONT_FAMILY
from usbguard.ui.views.base import BaseView
from usbguard.ui.widgets import bind_dynamic_wrap, create_table, make_button


class SecurityAnalysisView(BaseView):
    title = "Security Analysis"
    subtitle = "Heuristic review & verification"

    def __init__(self, parent: tk.Misc, app) -> None:
        super().__init__(parent, app)
        p = self.palette
        self._devices_by_iid: dict[str, USBDevice] = {}
        self._last_dist = {REVIEW_LEVEL_REVIEW: 0, REVIEW_LEVEL_LOW: 0, REVIEW_LEVEL_INFO: 0}

        body = tk.Frame(self, bg=p["bg_root"], padx=18, pady=14)
        body.pack(fill=tk.BOTH, expand=True)

        # Banner card
        banner = tk.Frame(
            body,
            bg=p["bg_card"],
            highlightthickness=1,
            highlightbackground=p["accent_cyan"],
            padx=14,
            pady=12,
        )
        banner.pack(fill=tk.X, pady=(0, 12))
        tk.Label(
            banner,
            text="CONSERVATIVE DESCRIPTOR HEURISTIC ENGINE",
            bg=p["bg_card"],
            fg=p["accent_cyan"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(0, 4))
        banner_txt = tk.Label(
            banner,
            text=SECURITY_DISCLAIMER,
            bg=p["bg_card"],
            fg=p["text_primary"],
            font=(FONT_FAMILY, 9),
            anchor=tk.W,
            justify=tk.LEFT,
        )
        banner_txt.pack(fill=tk.X)
        bind_dynamic_wrap(banner_txt, min_wrap=280, padding=36)

        # Middle row: Distribution + Legend
        mid = tk.Frame(body, bg=p["bg_root"])
        mid.pack(fill=tk.X, pady=(0, 12))
        mid.grid_columnconfigure(0, weight=1, uniform="sa")
        mid.grid_columnconfigure(1, weight=1, uniform="sa")

        dist_card = tk.Frame(
            mid, bg=p["bg_card"], highlightthickness=1, highlightbackground=p["border"],
            padx=14, pady=12,
        )
        dist_card.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        tk.Label(
            dist_card,
            text="HEURISTIC REVIEW LEVEL DISTRIBUTION",
            bg=p["bg_card"],
            fg=p["text_primary"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(0, 8))
        self.dist_canvas = tk.Canvas(dist_card, height=92, bg=p["bg_card"], highlightthickness=0)
        self.dist_canvas.pack(fill=tk.X)
        self.dist_canvas.bind("<Configure>", lambda _e: self._draw_bars())

        legend_card = tk.Frame(
            mid, bg=p["bg_card"], highlightthickness=1, highlightbackground=p["border"],
            padx=14, pady=12,
        )
        legend_card.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        tk.Label(
            legend_card,
            text="REVIEW CLASSIFICATION LEVELS",
            bg=p["bg_card"],
            fg=p["text_primary"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(0, 8))

        levels_info = [
            ("INFO", p["accent_green"], "Trusted device with valid VID/PID and complete descriptors."),
            ("LOW", p["accent_cyan"], "Trusted device with limited or unavailable optional descriptors."),
            ("REVIEW", p["accent_amber"], "Untrusted device, missing/invalid VID or PID, or changed identifier."),
        ]
        for code, color, desc in levels_info:
            row = tk.Frame(legend_card, bg=p["bg_card"])
            row.pack(fill=tk.X, pady=3)
            tk.Label(
                row, text=code, width=7, bg=p["bg_card"], fg=color,
                font=(FONT_FAMILY, 8, "bold"), anchor=tk.W,
            ).pack(side=tk.LEFT, anchor=tk.N)
            desc_lbl = tk.Label(
                row, text=desc, bg=p["bg_card"], fg=p["text_secondary"],
                font=(FONT_FAMILY, 8), anchor=tk.W, justify=tk.LEFT,
            )
            desc_lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)
            bind_dynamic_wrap(desc_lbl, min_wrap=160, padding=90)

        # Assessment Queue table
        q_card = tk.Frame(
            body, bg=p["bg_card"], highlightthickness=1, highlightbackground=p["border"],
            padx=14, pady=12,
        )
        q_card.pack(fill=tk.BOTH, expand=True)

        q_head = tk.Frame(q_card, bg=p["bg_card"])
        q_head.pack(fill=tk.X, pady=(0, 8))
        tk.Label(
            q_head,
            text="DEVICE ASSESSMENT QUEUE",
            bg=p["bg_card"],
            fg=p["text_primary"],
            font=(FONT_FAMILY, 10, "bold"),
        ).pack(side=tk.LEFT)
        make_button(
            q_head, "Inspect Full Descriptor View", self._inspect,
            p["accent_cyan"], p["btn_dark_text"], padx=10, pady=5, font_size=8,
        ).pack(side=tk.RIGHT)
        make_button(
            q_head, "Trust / Untrust", self._toggle_trust,
            p["accent_green"], p["btn_dark_text"], padx=10, pady=5, font_size=8,
        ).pack(side=tk.RIGHT, padx=(0, 6))

        columns = [
            ("level", "Level", 72),
            ("name", "Device Name", 180),
            ("vid_pid", "VID : PID", 92),
            ("trusted", "Trusted", 68),
            ("reasons", "Review Indicators & Reasons", 340),
        ]
        wrap, self.tree = create_table(q_card, columns, p, height=9, on_double_click=self._inspect)
        wrap.pack(fill=tk.BOTH, expand=True)

    def _selected(self) -> USBDevice | None:
        sel = self.tree.selection()
        return self._devices_by_iid.get(sel[0]) if sel else None

    def _inspect(self) -> None:
        dev = self._selected()
        if dev is not None:
            self.app.open_device_details(dev)

    def _toggle_trust(self) -> None:
        dev = self._selected()
        if dev is not None:
            self.app.toggle_trust(dev)

    def _draw_bars(self) -> None:
        c = self.dist_canvas
        p = self.palette
        c.delete("all")
        w = max(220, c.winfo_width())
        rows = [
            ("REVIEW (Inspect)", self._last_dist.get(REVIEW_LEVEL_REVIEW, 0), p["accent_amber"]),
            ("LOW (Limited Info)", self._last_dist.get(REVIEW_LEVEL_LOW, 0), p["accent_cyan"]),
            ("INFO (Normal)", self._last_dist.get(REVIEW_LEVEL_INFO, 0), p["accent_green"]),
        ]
        total = max(1, sum(v for _, v, _ in rows))
        label_w = 122
        bar_x = label_w + 8
        bar_max = max(60, w - bar_x - 36)
        for idx, (label, val, color) in enumerate(rows):
            y = 10 + idx * 28
            c.create_text(0, y + 7, text=label, fill=p["text_secondary"], anchor="w", font=(FONT_FAMILY, 8, "bold"))
            c.create_rectangle(bar_x, y, bar_x + bar_max, y + 14, fill=p["bg_input"], outline="")
            fill_w = int((val / total) * bar_max) if val > 0 else 0
            if fill_w > 0:
                c.create_rectangle(bar_x, y, bar_x + fill_w, y + 14, fill=color, outline="")
            c.create_text(bar_x + bar_max + 10, y + 7, text=str(val), fill=p["text_primary"], anchor="w", font=(FONT_FAMILY, 8, "bold"))

    def refresh(self) -> None:
        connected = self.app.devices.list_connected()
        trusted_fps = self.app.trusted.trusted_fingerprints()
        dist = self.app.devices.review_distribution(connected_only=True)
        self._last_dist = dist
        self._draw_bars()

        order = {REVIEW_LEVEL_REVIEW: 0, REVIEW_LEVEL_LOW: 1, REVIEW_LEVEL_INFO: 2}
        sorted_devs = sorted(connected, key=lambda d: (order.get(d.review_level, 9), d.name.lower()))

        self.tree.delete(*self.tree.get_children())
        self._devices_by_iid.clear()
        for idx, d in enumerate(sorted_devs):
            is_trusted = d.fingerprint in trusted_fps
            tag = "even" if idx % 2 == 0 else "odd"
            iid = self.tree.insert(
                "",
                tk.END,
                values=(
                    d.review_level,
                    d.name,
                    d.vid_pid_display,
                    "Yes" if is_trusted else "No",
                    d.review_summary,
                ),
                tags=(tag, d.review_level),
            )
            self._devices_by_iid[iid] = d
