"""Trust USB Device / Edit Trusted Notes modal matching USBGuard v1.0.0."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

from usbguard.ui.theme import FONT_FAMILY, FONT_MONO
from usbguard.ui.widgets import make_button


class TrustDeviceDialog(tk.Toplevel):
    def __init__(
        self,
        parent: tk.Misc,
        fingerprint: str,
        default_label: str,
        default_notes: str,
        palette: dict[str, str],
        on_save: Callable[[str, str], None],
        title_text: str = "Trust USB Device",
        save_label: str = "Save Trusted Device",
    ) -> None:
        super().__init__(parent)
        self.title(title_text)
        self.configure(bg=palette["bg_root"])
        self.geometry("440x285")
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()
        self._on_save = on_save

        wrap = tk.Frame(self, bg=palette["bg_root"], padx=22, pady=18)
        wrap.pack(fill=tk.BOTH, expand=True)

        tk.Label(
            wrap,
            text=title_text,
            bg=palette["bg_root"],
            fg=palette["text_primary"],
            font=(FONT_FAMILY, 13, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X)

        tk.Label(
            wrap,
            text=f"Fingerprint: {fingerprint}",
            bg=palette["bg_root"],
            fg=palette["accent_cyan"],
            font=(FONT_MONO, 8),
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(4, 14))

        tk.Label(
            wrap,
            text="Custom Device Label:",
            bg=palette["bg_root"],
            fg=palette["text_primary"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X)

        self.label_var = tk.StringVar(value=default_label)
        label_entry = tk.Entry(
            wrap,
            textvariable=self.label_var,
            bg=palette["bg_input"],
            fg=palette["text_primary"],
            insertbackground=palette["text_primary"],
            highlightthickness=1,
            highlightbackground=palette["border"],
            highlightcolor=palette["accent_cyan"],
            relief=tk.FLAT,
            font=(FONT_FAMILY, 10),
        )
        label_entry.pack(fill=tk.X, pady=(4, 12), ipady=5)
        label_entry.focus_set()
        label_entry.selection_range(0, tk.END)

        tk.Label(
            wrap,
            text="Verification Notes (optional):",
            bg=palette["bg_root"],
            fg=palette["text_primary"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X)

        self.notes_var = tk.StringVar(value=default_notes)
        notes_entry = tk.Entry(
            wrap,
            textvariable=self.notes_var,
            bg=palette["bg_input"],
            fg=palette["text_primary"],
            insertbackground=palette["text_primary"],
            highlightthickness=1,
            highlightbackground=palette["border"],
            highlightcolor=palette["accent_cyan"],
            relief=tk.FLAT,
            font=(FONT_FAMILY, 10),
        )
        notes_entry.pack(fill=tk.X, pady=(4, 16), ipady=5)

        btn_row = tk.Frame(wrap, bg=palette["bg_root"])
        btn_row.pack(fill=tk.X)
        make_button(
            btn_row,
            save_label,
            self._handle_save,
            palette["accent_green"],
            palette["btn_dark_text"],
            padx=16,
            pady=7,
        ).pack(side=tk.LEFT, padx=(0, 8))
        make_button(
            btn_row,
            "Cancel",
            self.destroy,
            palette["bg_card"],
            palette["text_primary"],
            padx=16,
            pady=7,
        ).pack(side=tk.LEFT)

        self.bind("<Return>", lambda _e: self._handle_save())
        self.bind("<Escape>", lambda _e: self.destroy())

    def _handle_save(self) -> None:
        label = self.label_var.get().strip() or "Trusted USB Device"
        notes = self.notes_var.get().strip()
        self._on_save(label, notes)
        self.destroy()
