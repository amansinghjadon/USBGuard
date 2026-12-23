"""Trusted Devices registry view with Quick Approve untrusted devices list."""

from __future__ import annotations

import tkinter as tk

from usbguard.core.models import TrustedDevice, USBDevice
from usbguard.ui.dialogs.trust_device import TrustDeviceDialog
from usbguard.ui.theme import FONT_FAMILY, FONT_MONO
from usbguard.ui.views.base import BaseView
from usbguard.ui.widgets import create_table, make_button


class TrustedDevicesView(BaseView):
    title = "Trusted Devices"
    subtitle = "User-verified hardware registry"

    def __init__(self, parent: tk.Misc, app) -> None:
        super().__init__(parent, app)
        p = self.palette
        self._trusted_by_iid: dict[str, TrustedDevice] = {}
        self._untrusted_items: list[USBDevice] = []

        body = tk.Frame(self, bg=p["bg_root"], padx=18, pady=14)
        body.pack(fill=tk.BOTH, expand=True)

        # Top registry card
        top = tk.Frame(
            body, bg=p["bg_card"], highlightthickness=1, highlightbackground=p["border"],
            padx=14, pady=12,
        )
        top.pack(fill=tk.BOTH, expand=True, pady=(0, 12))

        header = tk.Frame(top, bg=p["bg_card"])
        header.pack(fill=tk.X, pady=(0, 8))
        left = tk.Frame(header, bg=p["bg_card"])
        left.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Label(
            left,
            text="TRUSTED USB DEVICES REGISTRY",
            bg=p["bg_card"],
            fg=p["text_primary"],
            font=(FONT_FAMILY, 11, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X)
        tk.Label(
            left,
            text="Devices are never trusted automatically; only explicitly approved fingerprints appear here.",
            bg=p["bg_card"],
            fg=p["text_secondary"],
            font=(FONT_FAMILY, 8),
            anchor=tk.W,
        ).pack(fill=tk.X)

        btns = tk.Frame(header, bg=p["bg_card"])
        btns.pack(side=tk.RIGHT)
        make_button(
            btns, "Rename / Edit Notes", self._edit_selected,
            p["accent_cyan"], p["btn_dark_text"], padx=10, pady=6, font_size=8,
        ).pack(side=tk.LEFT, padx=(0, 6))
        make_button(
            btns, "Remove Trusted Device", self._remove_selected,
            p["accent_red"], p["btn_light_text"], padx=10, pady=6, font_size=8,
        ).pack(side=tk.LEFT)

        columns = [
            ("custom_name", "Custom Name", 155),
            ("device_name", "Hardware Name", 155),
            ("manufacturer", "Manufacturer", 145),
            ("vid", "VID", 64),
            ("pid", "PID", 64),
            ("device_class", "Device Class", 88),
            ("fingerprint", "Fingerprint", 170),
            ("notes", "Notes", 140),
        ]
        wrap, self.tree = create_table(top, columns, p, height=9, on_double_click=self._edit_selected)
        wrap.pack(fill=tk.BOTH, expand=True)

        # Bottom quick-approve card
        bottom = tk.Frame(
            body, bg=p["bg_card"], highlightthickness=1, highlightbackground=p["border"],
            padx=14, pady=12,
        )
        bottom.pack(fill=tk.X)

        tk.Label(
            bottom,
            text="CONNECTED UNTRUSTED DEVICES (QUICK APPROVE)",
            bg=p["bg_card"],
            fg=p["accent_cyan"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(0, 6))

        row = tk.Frame(bottom, bg=p["bg_card"])
        row.pack(fill=tk.X)
        self.quick_list = tk.Listbox(
            row,
            height=5,
            bg=p["bg_input"],
            fg=p["text_primary"],
            selectbackground=p["bg_row_sel"],
            highlightthickness=1,
            highlightbackground=p["border"],
            relief=tk.FLAT,
            font=(FONT_MONO, 8),
        )
        self.quick_list.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))
        make_button(
            row, "Approve & Trust Selected", self._quick_approve,
            p["accent_green"], p["btn_dark_text"], padx=14, pady=8, font_size=9,
        ).pack(side=tk.RIGHT, anchor=tk.S)

    def _selected_trusted(self) -> TrustedDevice | None:
        sel = self.tree.selection()
        return self._trusted_by_iid.get(sel[0]) if sel else None

    def _edit_selected(self) -> None:
        rec = self._selected_trusted()
        if rec is None:
            return

        def _save(label: str, notes: str) -> None:
            self.app.trust_service.update_notes(rec.fingerprint, label, notes)
            self.app.refresh_all_views()

        TrustDeviceDialog(
            self,
            fingerprint=rec.fingerprint,
            default_label=rec.custom_name,
            default_notes=rec.notes,
            palette=self.palette,
            on_save=_save,
            title_text="Edit Trusted Device",
            save_label="Save Changes",
        )

    def _remove_selected(self) -> None:
        rec = self._selected_trusted()
        if rec is not None:
            self.app.trust_service.untrust_fingerprint(
                rec.fingerprint, store_serials=self.app.settings.store_serial_numbers
            )
            self.app.refresh_all_views()

    def _quick_approve(self) -> None:
        sel = self.quick_list.curselection()
        if not sel:
            return
        idx = sel[0]
        if 0 <= idx < len(self._untrusted_items):
            self.app.toggle_trust(self._untrusted_items[idx])

    def refresh(self) -> None:
        trusted_rows = self.app.trusted.list_all()
        trusted_fps = {t.fingerprint for t in trusted_rows}

        self.tree.delete(*self.tree.get_children())
        self._trusted_by_iid.clear()
        for idx, t in enumerate(trusted_rows):
            tag = "even" if idx % 2 == 0 else "odd"
            iid = self.tree.insert(
                "",
                tk.END,
                values=(
                    t.custom_name,
                    t.device_name,
                    t.manufacturer,
                    t.vid or "----",
                    t.pid or "----",
                    t.device_class,
                    t.fingerprint,
                    t.notes,
                ),
                tags=(tag, "INFO"),
            )
            self._trusted_by_iid[iid] = t

        self.quick_list.delete(0, tk.END)
        self._untrusted_items = [
            d for d in self.app.devices.list_connected() if d.fingerprint not in trusted_fps
        ]
        if not self._untrusted_items:
            self.quick_list.insert(tk.END, "All currently connected devices are trusted.")
        else:
            for d in self._untrusted_items:
                self.quick_list.insert(
                    tk.END,
                    f"{d.name} | VID:{d.vid or '----'} PID:{d.pid or '----'} | FP:{d.fingerprint}",
                )
