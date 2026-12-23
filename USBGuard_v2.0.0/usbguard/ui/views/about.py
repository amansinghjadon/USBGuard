"""About USB Guard view with accurate Windows 11 detection and dynamic text wrap."""

from __future__ import annotations

import tkinter as tk

from usbguard import __app_name__, __version__
from usbguard.core.platform_info import get_host_platform_info
from usbguard.ui.theme import FONT_FAMILY
from usbguard.ui.views.base import BaseView
from usbguard.ui.widgets import ScrollableFrame, bind_dynamic_wrap, draw_usb_shield_logo


class AboutView(BaseView):
    title = "About USB Guard"
    subtitle = "Architecture & limitations"

    def __init__(self, parent: tk.Misc, app) -> None:
        super().__init__(parent, app)
        p = self.palette
        host = get_host_platform_info()

        scroll = ScrollableFrame(self, bg=p["bg_root"])
        scroll.pack(fill=tk.BOTH, expand=True)
        body = tk.Frame(scroll.inner, bg=p["bg_root"], padx=20, pady=16)
        body.pack(fill=tk.BOTH, expand=True)

        # Header brand row
        brand = tk.Frame(body, bg=p["bg_root"])
        brand.pack(fill=tk.X, pady=(0, 14))
        logo = tk.Canvas(brand, width=56, height=56, bg=p["bg_root"], highlightthickness=0)
        logo.pack(side=tk.LEFT, padx=(0, 14))
        draw_usb_shield_logo(logo, 56, p)
        title_box = tk.Frame(brand, bg=p["bg_root"])
        title_box.pack(side=tk.LEFT, fill=tk.X, expand=True)
        tk.Label(
            title_box,
            text=f"{__app_name__} v{__version__}",
            bg=p["bg_root"],
            fg=p["text_primary"],
            font=(FONT_FAMILY, 18, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X)
        tk.Label(
            title_box,
            text="Cross-Platform USB Device Monitoring & Security Analysis System",
            bg=p["bg_root"],
            fg=p["accent_cyan"],
            font=(FONT_FAMILY, 10),
            anchor=tk.W,
        ).pack(fill=tk.X)

        self._section(
            body,
            "PROJECT OVERVIEW",
            "USB Guard is a B.Tech Computer Science Engineering (2nd Year) cross-platform endpoint "
            "monitoring mini-project. It observes connected USB peripherals, tracks connection and "
            "disconnection events in SQLite, manages user-approved trusted device fingerprints, "
            "exports CSV/PDF reports, and runs a conservative descriptor review engine.",
        )
        self._section(
            body,
            "CROSS-PLATFORM OS INTERFACES",
            "• Windows: PowerShell / Win32_PnPEntity Windows Plug and Play CIM queries (read-only)\n"
            "• macOS: system_profiler (SPUSBDataType / SPUSBHostDataType JSON trees)\n"
            "• Linux: /sys/bus/usb/devices sysfs attributes",
        )
        build_suffix = f", Build {host.build_number}" if host.build_number else ""
        self._section(
            body,
            "ENVIRONMENT TELEMETRY",
            f"• Host Platform: {host.telemetry_label}{build_suffix}\n"
            f"• Python Runtime: {host.python_version}\n"
            f"• GUI Toolkit: Tkinter (ttk dark-styled SOC layout, theme: {app.settings.theme})\n"
            f"• Database Path: {app.settings.db_path}",
        )
        self._section(
            body,
            "IMPORTANT SECURITY LIMITATIONS",
            "USB Guard never mounts, modifies, deletes, or executes files on USB storage devices. "
            "Descriptor checks cannot inspect firmware or prove a device is safe or malicious without "
            "verified evidence. In ENFORCE mode on Windows (requires Administrator), USB Guard uses "
            "user-mode 'pnputil' to disable unapproved devices/interfaces after OS enumeration—true "
            "zero-millisecond pre-enumeration blocking against instant BadUSB payloads requires a "
            "signed Windows kernel filter driver or OS Device Installation Restrictions.",
        )

    def _section(self, parent: tk.Misc, heading: str, text: str) -> None:
        p = self.palette
        card = tk.Frame(
            parent,
            bg=p["bg_card"],
            highlightthickness=1,
            highlightbackground=p["border"],
            padx=16,
            pady=12,
        )
        card.pack(fill=tk.X, expand=True, pady=(0, 10))
        tk.Label(
            card,
            text=heading,
            bg=p["bg_card"],
            fg=p["accent_cyan"],
            font=(FONT_FAMILY, 9, "bold"),
            anchor=tk.W,
        ).pack(fill=tk.X, pady=(0, 6))
        lbl = tk.Label(
            card,
            text=text,
            bg=p["bg_card"],
            fg=p["text_primary"],
            font=(FONT_FAMILY, 9),
            anchor=tk.W,
            justify=tk.LEFT,
        )
        lbl.pack(fill=tk.X)
        bind_dynamic_wrap(lbl, min_wrap=280, padding=40)
