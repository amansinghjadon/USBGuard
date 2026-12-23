"""Shared base class for USBGuard views."""

from __future__ import annotations

import tkinter as tk
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from usbguard.ui.app import USBGuardApp


class BaseView(tk.Frame):
    title: str = ""
    subtitle: str = ""

    def __init__(self, parent: tk.Misc, app: "USBGuardApp") -> None:
        super().__init__(parent, bg=app.palette["bg_root"])
        self.app = app
        self.palette = app.palette

    def refresh(self) -> None:
        """Refresh view contents from repositories / live state."""
