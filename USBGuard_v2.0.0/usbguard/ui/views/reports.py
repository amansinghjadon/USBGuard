"""Reports view: scope selector, monospace preview, CSV and pure-Python PDF exports."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from usbguard.core.models import NotificationItem, REVIEW_LEVEL_INFO
from usbguard.reporting.csv_exporter import export_report_csv
from usbguard.reporting.pdf_exporter import export_report_pdf
from usbguard.reporting.report_builder import REPORT_SCOPES, build_report_text
from usbguard.ui.theme import FONT_FAMILY, FONT_MONO
from usbguard.ui.views.base import BaseView
from usbguard.ui.widgets import make_button


class ReportsView(BaseView):
    title = "Reports"
    subtitle = "CSV & PDF security reports"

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

        tk.Label(
            card,
            text="SECURITY & AUDIT REPORT GENERATOR",
            bg=p["bg_card"],
            fg=p["text_primary"],
            font=(FONT_FAMILY, 11, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(0, 10))

        toolbar = tk.Frame(
            card, bg=p["bg_card_alt"], highlightthickness=1, highlightbackground=p["border"],
            padx=12, pady=8,
        )
        toolbar.pack(fill=tk.X, pady=(0, 10))

        tk.Label(
            toolbar, text="Report Scope:", bg=p["bg_card_alt"], fg=p["text_primary"],
            font=(FONT_FAMILY, 9, "bold"),
        ).pack(side=tk.LEFT, padx=(0, 6))

        self.scope_var = tk.StringVar(value="ALL")
        scope_cb = ttk.Combobox(
            toolbar, textvariable=self.scope_var, values=REPORT_SCOPES,
            state="readonly", width=13, style="Dark.TCombobox",
        )
        scope_cb.pack(side=tk.LEFT, padx=(0, 8))
        scope_cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh())

        make_button(
            toolbar, "Refresh Preview", self.refresh,
            p["border"], p["text_primary"], padx=10, pady=5, font_size=8,
        ).pack(side=tk.LEFT)

        make_button(
            toolbar, "Export PDF Report", self._export_pdf,
            p["accent_cyan"], p["btn_dark_text"], padx=12, pady=5, font_size=8,
        ).pack(side=tk.RIGHT)
        make_button(
            toolbar, "Export CSV Report", self._export_csv,
            p["accent_green"], p["btn_dark_text"], padx=12, pady=5, font_size=8,
        ).pack(side=tk.RIGHT, padx=(0, 6))

        preview_wrap = tk.Frame(card, bg=p["border"], bd=1)
        preview_wrap.pack(fill=tk.BOTH, expand=True)
        self.preview = tk.Text(
            preview_wrap,
            bg=p["bg_input"],
            fg=p["text_primary"],
            insertbackground=p["text_primary"],
            relief=tk.FLAT,
            wrap=tk.NONE,
            font=(FONT_MONO, 9),
            padx=12,
            pady=10,
        )
        v_scroll = ttk.Scrollbar(
            preview_wrap, orient=tk.VERTICAL, command=self.preview.yview,
            style="Dark.Vertical.TScrollbar",
        )
        h_scroll = ttk.Scrollbar(
            preview_wrap, orient=tk.HORIZONTAL, command=self.preview.xview,
            style="Dark.Horizontal.TScrollbar",
        )
        self.preview.configure(yscrollcommand=v_scroll.set, xscrollcommand=h_scroll.set)
        self.preview.grid(row=0, column=0, sticky="nsew")
        v_scroll.grid(row=0, column=1, sticky="ns")
        h_scroll.grid(row=1, column=0, sticky="ew")
        preview_wrap.grid_rowconfigure(0, weight=1)
        preview_wrap.grid_columnconfigure(0, weight=1)

    def _current_report_data(self):
        devices = self.app.devices.list_connected()
        trusted = self.app.trusted.list_all()
        events = self.app.events.list_filtered(limit=500)
        total_events = self.app.events.count()
        scope = self.scope_var.get().upper()
        text = build_report_text(devices, trusted, events, total_events, scope=scope)
        return devices, trusted, events, scope, text

    def _default_filename(self, ext: str) -> str:
        scope = self.scope_var.get().lower()
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"usb_guard_report_{scope}_{stamp}.{ext}"

    def _export_csv(self) -> None:
        settings = self.app.settings
        export_dir = Path(settings.export_dir)
        export_dir.mkdir(parents=True, exist_ok=True)
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Save CSV Security Report",
            initialdir=str(export_dir),
            initialfile=self._default_filename("csv"),
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if not path:
            return
        devices, trusted, events, scope, _ = self._current_report_data()
        try:
            saved = export_report_csv(
                path,
                devices=devices,
                trusted=trusted,
                events=events,
                scope=scope,
                delimiter=settings.csv_delimiter,
                include_headers=settings.csv_include_headers,
                store_serial_numbers=settings.store_serial_numbers,
            )
            if settings.notify_on_export:
                self.app.notifier.push(
                    NotificationItem(
                        timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        category="export",
                        title="CSV Report Exported",
                        message=f"Saved to {saved.name}",
                        level=REVIEW_LEVEL_INFO,
                    )
                )
            messagebox.showinfo("Export Complete", f"CSV report saved to:\n{saved}", parent=self)
        except Exception as exc:
            messagebox.showerror("Export Failed", f"Could not write CSV report:\n{exc}", parent=self)

    def _export_pdf(self) -> None:
        settings = self.app.settings
        export_dir = Path(settings.export_dir)
        export_dir.mkdir(parents=True, exist_ok=True)
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Save PDF Security Report",
            initialdir=str(export_dir),
            initialfile=self._default_filename("pdf"),
            defaultextension=".pdf",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")],
        )
        if not path:
            return
        _, _, _, _, text = self._current_report_data()
        try:
            saved = export_report_pdf(path, report_text=text)
            if settings.notify_on_export:
                self.app.notifier.push(
                    NotificationItem(
                        timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        category="export",
                        title="PDF Report Exported",
                        message=f"Saved to {saved.name}",
                        level=REVIEW_LEVEL_INFO,
                    )
                )
            messagebox.showinfo("Export Complete", f"PDF report saved to:\n{saved}", parent=self)
        except Exception as exc:
            messagebox.showerror("Export Failed", f"Could not write PDF report:\n{exc}", parent=self)

    def refresh(self) -> None:
        _, _, _, _, text = self._current_report_data()
        self.preview.configure(state=tk.NORMAL)
        self.preview.delete("1.0", tk.END)
        self.preview.insert("1.0", text)
        self.preview.configure(state=tk.DISABLED)
