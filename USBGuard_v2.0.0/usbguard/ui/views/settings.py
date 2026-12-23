"""Scrollable Settings view mirroring all verified USBGuard v1.0.0 preferences."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from usbguard.core.config import (
    AppSettings,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    VALID_THEMES,
)
from usbguard.ui.theme import FONT_FAMILY
from usbguard.ui.views.base import BaseView
from usbguard.ui.widgets import ScrollableFrame, make_button


class SettingsView(BaseView):
    title = "Settings"
    subtitle = "Monitoring, privacy & preferences"

    def __init__(self, parent: tk.Misc, app) -> None:
        super().__init__(parent, app)
        p = self.palette

        scroll = ScrollableFrame(self, bg=p["bg_root"])
        scroll.pack(fill=tk.BOTH, expand=True)

        card = tk.Frame(
            scroll.inner,
            bg=p["bg_card"],
            highlightthickness=1,
            highlightbackground=p["border"],
            padx=20,
            pady=16,
        )
        card.pack(fill=tk.X, expand=True, padx=18, pady=14)

        tk.Label(
            card,
            text="SYSTEM & SECURITY SETTINGS",
            bg=p["bg_card"],
            fg=p["text_primary"],
            font=(FONT_FAMILY, 11, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(0, 14))

        form = tk.Frame(card, bg=p["bg_card"])
        form.pack(fill=tk.X)
        form.grid_columnconfigure(0, weight=0, minsize=230)
        form.grid_columnconfigure(1, weight=1)
        form.grid_columnconfigure(2, weight=0)

        s = app.settings
        self.interval_var = tk.StringVar(value=str(s.scan_interval))
        self.theme_var = tk.StringVar(value=s.theme)
        self.db_path_var = tk.StringVar(value=s.db_path)
        self.export_dir_var = tk.StringVar(value=s.export_dir)
        self.delim_var = tk.StringVar(value="\\t" if s.csv_delimiter == "\t" else s.csv_delimiter)

        self._form_label(form, f"Scan Interval (seconds, {MIN_SCAN_INTERVAL}-{MAX_SCAN_INTERVAL}):", 0)
        tk.Entry(
            form, textvariable=self.interval_var, width=10,
            bg=p["bg_input"], fg=p["text_primary"], insertbackground=p["text_primary"],
            relief=tk.FLAT, highlightthickness=1, highlightbackground=p["border"],
        ).grid(row=0, column=1, sticky="w", pady=6, ipady=4)

        self._form_label(form, "Application Theme:", 1)
        ttk.Combobox(
            form, textvariable=self.theme_var, values=VALID_THEMES,
            state="readonly", width=18, style="Dark.TCombobox",
        ).grid(row=1, column=1, sticky="w", pady=6)

        self._form_label(form, "SQLite Database Path:", 2)
        tk.Entry(
            form, textvariable=self.db_path_var,
            bg=p["bg_input"], fg=p["text_primary"], insertbackground=p["text_primary"],
            relief=tk.FLAT, highlightthickness=1, highlightbackground=p["border"],
        ).grid(row=2, column=1, sticky="ew", pady=6, ipady=4, padx=(0, 8))
        make_button(
            form, "Browse...", self._browse_db, p["border"], p["text_primary"], padx=10, pady=4, font_size=8
        ).grid(row=2, column=2, pady=6)

        self._form_label(form, "CSV/PDF Export Directory:", 3)
        tk.Entry(
            form, textvariable=self.export_dir_var,
            bg=p["bg_input"], fg=p["text_primary"], insertbackground=p["text_primary"],
            relief=tk.FLAT, highlightthickness=1, highlightbackground=p["border"],
        ).grid(row=3, column=1, sticky="ew", pady=6, ipady=4, padx=(0, 8))
        make_button(
            form, "Browse...", self._browse_export, p["border"], p["text_primary"], padx=10, pady=4, font_size=8
        ).grid(row=3, column=2, pady=6)

        self._form_label(form, "CSV Delimiter:", 4)
        ttk.Combobox(
            form, textvariable=self.delim_var, values=(",", ";", "\\t"),
            state="readonly", width=8, style="Dark.TCombobox",
        ).grid(row=4, column=1, sticky="w", pady=6)

        # Preferences box
        pref_box = tk.Frame(
            card, bg=p["bg_card_alt"], highlightthickness=1, highlightbackground=p["border"],
            padx=14, pady=12,
        )
        pref_box.pack(fill=tk.X, pady=(16, 14))
        tk.Label(
            pref_box,
            text="PRIVACY, MONITORING & NOTIFICATION PREFERENCES",
            bg=p["bg_card_alt"],
            fg=p["accent_cyan"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(0, 8))

        self.bool_vars: dict[str, tk.BooleanVar] = {}
        options = [
            ("store_serial_numbers", "Store optional USB serial numbers in SQLite and CSV exports"),
            ("csv_include_headers", "Include column headers in exported CSV files"),
            ("auto_start_monitoring", "Automatically start background monitoring when application launches"),
            ("notify_on_connect", "Notify when a new USB device is detected"),
            ("notify_on_disconnect", "Notify when a USB device is disconnected"),
            ("notify_on_review", "Notify when a detected device requires manual review"),
            ("notify_on_monitor_state", "Notify when background monitoring starts or stops"),
            ("notify_on_export", "Notify when a report or history export completes"),
            ("native_os_notifications", "Also send native OS desktop notifications (best-effort)"),
        ]
        for key, label in options:
            var = tk.BooleanVar(value=bool(getattr(s, key)))
            self.bool_vars[key] = var
            cb = tk.Checkbutton(
                pref_box,
                text=label,
                variable=var,
                bg=p["bg_card_alt"],
                fg=p["text_primary"],
                selectcolor=p["bg_input"],
                activebackground=p["bg_card_alt"],
                activeforeground=p["text_primary"],
                highlightthickness=0,
                anchor=tk.W,
                font=(FONT_FAMILY, 9),
            )
            cb.pack(fill=tk.X, pady=3)

        # Save / Reset action row (always reachable via scroll)
        actions = tk.Frame(card, bg=p["bg_card"])
        actions.pack(fill=tk.X)
        make_button(
            actions, "Save Settings", self._save,
            p["accent_green"], p["btn_dark_text"], padx=18, pady=8, font_size=9,
        ).pack(side=tk.LEFT, padx=(0, 10))
        make_button(
            actions, "Reset Defaults", self._reset,
            p["border"], p["text_primary"], padx=14, pady=8, font_size=9,
        ).pack(side=tk.LEFT)

    def _form_label(self, parent: tk.Misc, text: str, row: int) -> None:
        tk.Label(
            parent,
            text=text,
            bg=self.palette["bg_card"],
            fg=self.palette["text_primary"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor=tk.W,
        ).grid(row=row, column=0, sticky="w", pady=6, padx=(0, 10))

    def _browse_db(self) -> None:
        chosen = filedialog.asksaveasfilename(
            parent=self,
            title="Select SQLite Database Path",
            defaultextension=".db",
            filetypes=[("SQLite Database", "*.db *.sqlite *.sqlite3"), ("All files", "*.*")],
        )
        if chosen:
            self.db_path_var.set(chosen)

    def _browse_export(self) -> None:
        chosen = filedialog.askdirectory(parent=self, title="Select Report Export Directory")
        if chosen:
            self.export_dir_var.set(chosen)

    def _save(self) -> None:
        try:
            interval = int(self.interval_var.get().strip())
        except ValueError:
            messagebox.showerror(
                "Invalid Scan Interval",
                f"Enter a whole number between {MIN_SCAN_INTERVAL} and {MAX_SCAN_INTERVAL}.",
                parent=self,
            )
            return

        delim_raw = self.delim_var.get()
        delim = "\t" if delim_raw == "\\t" else delim_raw

        updated = AppSettings(
            scan_interval=interval,
            theme=self.theme_var.get(),
            db_path=self.db_path_var.get().strip(),
            export_dir=self.export_dir_var.get().strip(),
            csv_delimiter=delim,
            **{k: v.get() for k, v in self.bool_vars.items()},
        )
        self.app.apply_settings(updated)
        messagebox.showinfo("Settings Saved", "Settings have been saved and applied.", parent=self)

    def _reset(self) -> None:
        if not messagebox.askyesno("Reset Settings", "Restore all settings to default values?", parent=self):
            return
        defaults = self.app.config_manager.reset()
        self.app.apply_settings(defaults)
        self.refresh()

    def refresh(self) -> None:
        s = self.app.settings
        self.interval_var.set(str(s.scan_interval))
        self.theme_var.set(s.theme)
        self.db_path_var.set(s.db_path)
        self.export_dir_var.set(s.export_dir)
        self.delim_var.set("\\t" if s.csv_delimiter == "\t" else s.csv_delimiter)
        for key, var in self.bool_vars.items():
            var.set(bool(getattr(s, key)))
