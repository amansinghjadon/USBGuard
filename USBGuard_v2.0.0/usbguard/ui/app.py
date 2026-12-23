"""Main USBGuard Tkinter application shell preserving v1.0.0 navigation & workflow."""

from __future__ import annotations

import queue
import tkinter as tk
from tkinter import messagebox

from usbguard import __app_name__, __subtitle__, __version__, __window_title__
from usbguard.analysis.heuristics import HeuristicAnalyzer
from usbguard.analysis.trust import TrustService
from usbguard.core.config import AppSettings, ConfigManager
from usbguard.core.logging_setup import get_logger, setup_logging
from usbguard.core.models import USBDevice
from usbguard.detection.factory import create_detector
from usbguard.detection.monitor import MonitorEngine, ScanSnapshot
from usbguard.notifications.notifier import NotificationManager
from usbguard.policy.service import PolicyService
from usbguard.storage.database import Database
from usbguard.storage.policy_repo import PolicyRepository
from usbguard.storage.repositories import (
    DeviceRepository,
    EventRepository,
    MetadataRepository,
    TrustedDeviceRepository,
)
from usbguard.ui.dialogs.device_details import DeviceDetailsDialog
from usbguard.ui.dialogs.trust_device import TrustDeviceDialog
from usbguard.ui.theme import FONT_FAMILY, apply_ttk_theme
from usbguard.ui.views.about import AboutView
from usbguard.ui.views.base import BaseView
from usbguard.ui.views.connected_devices import ConnectedDevicesView
from usbguard.ui.views.dashboard import DashboardView
from usbguard.ui.views.device_history import DeviceHistoryView
from usbguard.ui.views.policy_control import PolicyControlView
from usbguard.ui.views.reports import ReportsView
from usbguard.ui.views.security_analysis import SecurityAnalysisView
from usbguard.ui.views.settings import SettingsView
from usbguard.ui.views.trusted_devices import TrustedDevicesView
from usbguard.ui.widgets import draw_usb_shield_logo, make_button

logger = get_logger("ui")

_NAV_ITEMS: list[tuple[str, str, type[BaseView]]] = [
    ("dashboard", "Dashboard", DashboardView),
    ("connected", "Connected Devices", ConnectedDevicesView),
    ("history", "Device History", DeviceHistoryView),
    ("trusted", "Trusted Devices", TrustedDevicesView),
    ("analysis", "Security Analysis", SecurityAnalysisView),
    ("policy", "Policy & Control", PolicyControlView),
    ("reports", "Reports", ReportsView),
    ("settings", "Settings", SettingsView),
    ("about", "About USB Guard", AboutView),
]


class USBGuardApp(tk.Tk):
    """Main window coordinating sidebar navigation, live polling queue, and dialogs."""

    def __init__(self, config_manager: ConfigManager | None = None) -> None:
        super().__init__()
        self.config_manager = config_manager or ConfigManager()
        self.settings: AppSettings = self.config_manager.load()
        setup_logging()

        self.db = Database(self.settings.db_path)
        self.metadata = MetadataRepository(self.db)
        self.metadata.set("app_version", __version__)

        self.devices = DeviceRepository(self.db)
        self.trusted = TrustedDeviceRepository(self.db)
        self.events = EventRepository(self.db)
        self.policy_repo = PolicyRepository(self.db)
        self.analyzer = HeuristicAnalyzer()
        self.trust_service = TrustService(self.devices, self.trusted, self.events, self.analyzer)
        self.policy_service = PolicyService(self.policy_repo, self.trusted, self.events)
        self.detector = create_detector()
        self.notifier = NotificationManager(
            native_enabled_provider=lambda: self.settings.native_os_notifications
        )

        self._ui_queue: queue.Queue[ScanSnapshot] = queue.Queue()
        self.monitor = MonitorEngine(
            detector=self.detector,
            devices=self.devices,
            trusted=self.trusted,
            events=self.events,
            analyzer=self.analyzer,
            settings_provider=lambda: self.settings,
            ui_queue=self._ui_queue,
            policy_service=self.policy_service,
        )

        self.palette = apply_ttk_theme(self, self.settings.theme)
        self.title(__window_title__)
        self.configure(bg=self.palette["bg_root"])
        self.geometry("1120x700")
        self.minsize(920, 560)

        self._views: dict[str, BaseView] = {}
        self._nav_buttons: dict[str, tk.Button] = {}
        self._current_view_key = "dashboard"
        self._poll_after_id: str | None = None

        self._build_shell()
        self.show_view("dashboard")
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        if self.settings.auto_start_monitoring:
            self.start_monitoring()
        else:
            self._update_status_controls()

        self._schedule_queue_poll()

    def _build_shell(self) -> None:
        p = self.palette

        # Clear existing widgets when rebuilding after a theme switch
        for child in self.winfo_children():
            child.destroy()

        # Left sidebar (fixed width)
        sidebar = tk.Frame(self, bg=p["bg_sidebar"], width=220)
        sidebar.pack(side=tk.LEFT, fill=tk.Y)
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg=p["bg_sidebar"], padx=16, pady=18)
        brand.pack(fill=tk.X)
        logo = tk.Canvas(brand, width=38, height=38, bg=p["bg_sidebar"], highlightthickness=0)
        logo.pack(side=tk.LEFT, padx=(0, 10))
        draw_usb_shield_logo(logo, 38, p)
        brand_txt = tk.Frame(brand, bg=p["bg_sidebar"])
        brand_txt.pack(side=tk.LEFT, fill=tk.X)
        tk.Label(
            brand_txt, text=__app_name__, bg=p["bg_sidebar"], fg=p["text_primary"],
            font=(FONT_FAMILY, 12, "bold"), anchor=tk.W,
        ).pack(fill=tk.X)
        tk.Label(
            brand_txt, text=__subtitle__, bg=p["bg_sidebar"], fg=p["accent_cyan"],
            font=(FONT_FAMILY, 7, "bold"), anchor=tk.W,
        ).pack(fill=tk.X)

        tk.Frame(sidebar, bg=p["border"], height=1).pack(fill=tk.X, padx=14, pady=(0, 10))

        self._nav_buttons.clear()
        for key, label, _cls in _NAV_ITEMS:
            btn = tk.Button(
                sidebar,
                text=f"   {label}",
                command=lambda k=key: self.show_view(k),
                bg=p["bg_sidebar"],
                fg=p["text_primary"],
                activebackground=p["bg_nav_active"],
                activeforeground=p["accent_cyan"],
                relief=tk.FLAT,
                bd=0,
                anchor=tk.W,
                padx=12,
                pady=10,
                cursor="hand2",
                font=(FONT_FAMILY, 10, "bold"),
            )
            btn.pack(fill=tk.X, padx=8, pady=2)
            self._nav_buttons[key] = btn

        # Sidebar footer matching v1.0.0 ("Detector: Windows")
        footer = tk.Frame(sidebar, bg=p["bg_sidebar"], padx=16, pady=12)
        footer.pack(side=tk.BOTTOM, fill=tk.X)
        tk.Label(
            footer,
            text=f"Detector: {self.detector.platform_label}",
            bg=p["bg_sidebar"],
            fg=p["text_secondary"],
            font=(FONT_FAMILY, 8),
            anchor=tk.W,
        ).pack(fill=tk.X)

        # Right area: Persistent Header + Active View
        main_area = tk.Frame(self, bg=p["bg_root"])
        main_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        header = tk.Frame(main_area, bg=p["bg_header"], padx=18, pady=10)
        header.pack(fill=tk.X)

        title_col = tk.Frame(header, bg=p["bg_header"])
        title_col.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.header_title = tk.Label(
            title_col, text="Dashboard", bg=p["bg_header"], fg=p["text_primary"],
            font=(FONT_FAMILY, 14, "bold"), anchor=tk.W,
        )
        self.header_title.pack(fill=tk.X)
        self.header_sub = tk.Label(
            title_col, text="Overview & live telemetry", bg=p["bg_header"], fg=p["text_secondary"],
            font=(FONT_FAMILY, 8), anchor=tk.W,
        )
        self.header_sub.pack(fill=tk.X)

        controls = tk.Frame(header, bg=p["bg_header"])
        controls.pack(side=tk.RIGHT)

        self.lbl_last_scan = tk.Label(
            controls,
            text=f"Last scan: {self.monitor.last_scan_display}",
            bg=p["bg_header"],
            fg=p["text_secondary"],
            font=(FONT_FAMILY, 8),
        )
        self.lbl_last_scan.pack(side=tk.LEFT, padx=(0, 10))

        self.lbl_status = tk.Label(
            controls,
            text="• MONITORING PAUSED",
            bg=p["accent_amber_bg"],
            fg=p["accent_amber"],
            font=(FONT_FAMILY, 8, "bold"),
            padx=10,
            pady=5,
        )
        self.lbl_status.pack(side=tk.LEFT, padx=(0, 8))

        self.btn_start = make_button(
            controls, "Start Monitoring", self.start_monitoring,
            p["accent_green"], p["btn_dark_text"], padx=10, pady=5, font_size=8,
        )
        self.btn_start.pack(side=tk.LEFT, padx=(0, 6))

        self.btn_stop = make_button(
            controls, "Stop Monitoring", self.stop_monitoring,
            p["accent_amber"], p["btn_dark_text"], padx=10, pady=5, font_size=8,
        )
        self.btn_stop.pack(side=tk.LEFT, padx=(0, 6))

        # Compact label prevents the clipped "...h D" overflow from v1.0.0
        make_button(
            controls, "Refresh", self.manual_refresh,
            p["accent_cyan"], p["btn_dark_text"], padx=10, pady=5, font_size=8,
        ).pack(side=tk.LEFT)

        tk.Frame(main_area, bg=p["border"], height=1).pack(fill=tk.X)

        self.content_host = tk.Frame(main_area, bg=p["bg_root"])
        self.content_host.pack(fill=tk.BOTH, expand=True)

        self._views.clear()
        for key, _label, view_cls in _NAV_ITEMS:
            view = view_cls(self.content_host, self)
            view.place(relx=0, rely=0, relwidth=1, relheight=1)
            self._views[key] = view

    def show_view(self, key: str) -> None:
        if key not in self._views:
            return
        self._current_view_key = key
        p = self.palette
        for k, btn in self._nav_buttons.items():
            if k == key:
                btn.configure(bg=p["bg_nav_active"], fg=p["accent_cyan"])
            else:
                btn.configure(bg=p["bg_sidebar"], fg=p["text_primary"])
        view = self._views[key]
        self.header_title.configure(text=view.title)
        self.header_sub.configure(text=view.subtitle)
        view.tkraise()
        view.refresh()

    def refresh_all_views(self) -> None:
        current = self._views.get(self._current_view_key)
        if current is not None:
            current.refresh()

    def start_monitoring(self) -> None:
        self.monitor.start()
        self._update_status_controls()

    def stop_monitoring(self) -> None:
        self.monitor.stop()
        self._update_status_controls()

    def manual_refresh(self) -> None:
        self.monitor.request_immediate_scan()
        self.refresh_all_views()

    def _update_status_controls(self) -> None:
        p = self.palette
        if self.monitor.is_running:
            self.lbl_status.configure(
                text="• MONITORING ACTIVE", bg=p["accent_green_bg"], fg=p["accent_green"]
            )
            self.btn_start.configure(state=tk.DISABLED)
            self.btn_stop.configure(state=tk.NORMAL)
        else:
            self.lbl_status.configure(
                text="• MONITORING PAUSED", bg=p["accent_amber_bg"], fg=p["accent_amber"]
            )
            self.btn_start.configure(state=tk.NORMAL)
            self.btn_stop.configure(state=tk.DISABLED)

    def _schedule_queue_poll(self) -> None:
        updated = False
        while True:
            try:
                snap = self._ui_queue.get_nowait()
            except queue.Empty:
                break
            updated = True
            if snap.timestamp:
                self.lbl_last_scan.configure(text=f"Last scan: {snap.timestamp}")
            for note in snap.notifications:
                self.notifier.push(note)
        if updated:
            self._update_status_controls()
            self.refresh_all_views()
        self._poll_after_id = self.after(200, self._schedule_queue_poll)

    def open_device_details(self, device: USBDevice) -> None:
        fresh = self.devices.get_by_instance_key(device.instance_key) or device
        is_trusted = self.trusted.is_trusted(fresh.fingerprint)
        DeviceDetailsDialog(
            self,
            device=fresh,
            is_trusted=is_trusted,
            analyzer=self.analyzer,
            palette=self.palette,
            on_toggle_trust=self.toggle_trust,
        )

    def toggle_trust(self, device: USBDevice) -> None:
        if self.trusted.is_trusted(device.fingerprint):
            if messagebox.askyesno(
                "Remove Trusted Device",
                f"Remove '{device.name}' from Trusted Devices?\n\nFingerprint: {device.fingerprint}",
                parent=self,
            ):
                self.trust_service.untrust_fingerprint(
                    device.fingerprint, store_serials=self.settings.store_serial_numbers
                )
                self.refresh_all_views()
            return

        def _save(label: str, notes: str) -> None:
            self.trust_service.trust_device(
                device,
                custom_name=label,
                notes=notes,
                store_serials=self.settings.store_serial_numbers,
            )
            self.refresh_all_views()

        TrustDeviceDialog(
            self,
            fingerprint=device.fingerprint,
            default_label=device.name,
            default_notes="",
            palette=self.palette,
            on_save=_save,
        )

    def apply_settings(self, updated: AppSettings) -> None:
        prev_theme = self.settings.theme
        prev_db = self.settings.db_path
        was_running = self.monitor.is_running

        self.config_manager.save(updated)
        self.settings = updated

        if updated.db_path != prev_db:
            self.monitor.stop()
            self.db.close()
            self.db = Database(updated.db_path)
            self.metadata = MetadataRepository(self.db)
            self.devices = DeviceRepository(self.db)
            self.trusted = TrustedDeviceRepository(self.db)
            self.events = EventRepository(self.db)
            self.policy_repo = PolicyRepository(self.db)
            self.trust_service = TrustService(self.devices, self.trusted, self.events, self.analyzer)
            self.policy_service = PolicyService(self.policy_repo, self.trusted, self.events)
            self.monitor.devices = self.devices
            self.monitor.trusted = self.trusted
            self.monitor.events = self.events
            self.monitor.policy_service = self.policy_service
            if was_running:
                self.monitor.start()

        if updated.theme != prev_theme:
            self.palette = apply_ttk_theme(self, updated.theme)
            self.configure(bg=self.palette["bg_root"])
            self._build_shell()
            self._update_status_controls()
            self.show_view(self._current_view_key)
        else:
            self.refresh_all_views()

    def _on_close(self) -> None:
        try:
            if self._poll_after_id is not None:
                self.after_cancel(self._poll_after_id)
        except tk.TclError:
            pass
        try:
            self.monitor.stop(timeout=2.5)
        except Exception:
            logger.exception("Error while stopping monitor thread")
        try:
            self.db.close()
        except Exception:
            logger.exception("Error while closing SQLite database")
        self.destroy()
