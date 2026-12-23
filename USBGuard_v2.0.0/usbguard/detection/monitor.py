"""Background USB monitoring engine with delta event logging and thread-safe queue."""

from __future__ import annotations

import queue
import threading
from dataclasses import dataclass, field
from datetime import datetime
from typing import Callable

from usbguard.analysis.heuristics import HeuristicAnalyzer
from usbguard.core.config import AppSettings
from usbguard.core.logging_setup import get_logger
from usbguard.core.models import (
    ConnectionEvent,
    EVENT_CONNECTED,
    EVENT_DISCONNECTED,
    EVENT_IDENTIFIER_CHANGED,
    NotificationItem,
    REVIEW_LEVEL_INFO,
    REVIEW_LEVEL_REVIEW,
    USBDevice,
)
from usbguard.detection.base import USBDetector
from usbguard.storage.repositories import (
    DeviceRepository,
    EventRepository,
    TrustedDeviceRepository,
    now_iso,
)

logger = get_logger("monitor")


@dataclass
class ScanSnapshot:
    """Immutable scan snapshot pushed to the Tkinter main thread."""

    timestamp: str
    connected_devices: list[USBDevice] = field(default_factory=list)
    events_recorded: list[ConnectionEvent] = field(default_factory=list)
    notifications: list[NotificationItem] = field(default_factory=list)
    monitoring_active: bool = False
    error: str = ""


class MonitorEngine:
    """Runs read-only USB polling on a background daemon thread."""

    def __init__(
        self,
        detector: USBDetector,
        devices: DeviceRepository,
        trusted: TrustedDeviceRepository,
        events: EventRepository,
        analyzer: HeuristicAnalyzer,
        settings_provider: Callable[[], AppSettings],
        ui_queue: queue.Queue[ScanSnapshot],
        policy_service=None,
    ) -> None:
        self.detector = detector
        self.devices = devices
        self.trusted = trusted
        self.events = events
        self.analyzer = analyzer
        self.settings_provider = settings_provider
        self.ui_queue = ui_queue
        self.policy_service = policy_service

        self._stop_event = threading.Event()
        self._scan_now_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._state_lock = threading.Lock()
        self._scan_lock = threading.Lock()
        self._running = False
        self._baseline_done = False
        self._last_connected_keys: set[str] = set()
        self.last_scan_display: str = "Never"

    @property
    def is_running(self) -> bool:
        with self._state_lock:
            return self._running

    def start(self) -> bool:
        with self._state_lock:
            if self._running:
                return False
            self._stop_event.clear()
            self._scan_now_event.clear()
            self._running = True
            self._thread = threading.Thread(
                target=self._run_loop, name="USBGuardMonitor", daemon=True
            )
            self._thread.start()
        settings = self.settings_provider()
        logger.info("Background monitoring loop started (interval=%ss)", settings.scan_interval)
        if settings.notify_on_monitor_state:
            self._enqueue_notice(
                "monitor",
                "Monitoring Started",
                f"Background USB monitoring active (every {settings.scan_interval}s).",
                REVIEW_LEVEL_INFO,
            )
        return True

    def stop(self, timeout: float = 4.0) -> bool:
        with self._state_lock:
            if not self._running:
                return False
            self._stop_event.set()
            thread = self._thread
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=timeout)
        with self._state_lock:
            self._running = False
            self._thread = None
        logger.info("Background monitoring loop exited cleanly")
        settings = self.settings_provider()
        if settings.notify_on_monitor_state:
            self._enqueue_notice(
                "monitor",
                "Monitoring Stopped",
                "Background USB monitoring paused by user.",
                REVIEW_LEVEL_INFO,
            )
        return True

    def request_immediate_scan(self) -> None:
        if self.is_running:
            self._scan_now_event.set()
        else:
            threading.Thread(
                target=self.perform_scan_cycle,
                name="USBGuardOneShotScan",
                daemon=True,
            ).start()

    def _run_loop(self) -> None:
        while not self._stop_event.is_set():
            self.perform_scan_cycle()
            interval = max(1, int(self.settings_provider().scan_interval))
            # Wake promptly on stop or manual refresh request
            woke = self._scan_now_event.wait(timeout=interval)
            if woke:
                self._scan_now_event.clear()
            if self._stop_event.is_set():
                break

    def perform_scan_cycle(self) -> ScanSnapshot:
        """Execute one thread-safe scan, diff, analyze, persist, and notify pass."""
        with self._scan_lock:
            settings = self.settings_provider()
            ts_iso = now_iso()
            ts_display = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self.last_scan_display = ts_display
            recorded_events: list[ConnectionEvent] = []
            notices: list[NotificationItem] = []

            try:
                detected = self.detector.scan()
            except Exception as exc:
                logger.exception("USB scan cycle failed")
                snap = ScanSnapshot(
                    timestamp=ts_display,
                    connected_devices=self.devices.list_connected(),
                    monitoring_active=self.is_running,
                    error=str(exc),
                )
                self.ui_queue.put(snap)
                return snap

            trusted_fps = self.trusted.trusted_fingerprints()
            existing_connected_db = {d.instance_key for d in self.devices.list_connected()}
            if not self._baseline_done:
                # Seed baseline from what is already marked connected in SQLite so we
                # do not flood connection_events on startup while still logging real deltas.
                self._last_connected_keys = set(existing_connected_db)

            current_keys: set[str] = set()
            new_keys: set[str] = set()
            processed_devices: list[USBDevice] = []

            for dev in detected:
                current_keys.add(dev.instance_key)
                if dev.instance_key not in self._last_connected_keys:
                    new_keys.add(dev.instance_key)
                prev = self.devices.get_by_instance_key(dev.instance_key)
                is_trusted = dev.fingerprint in trusted_fps
                analysis = self.analyzer.analyze(dev, is_trusted=is_trusted, previous_record=prev)

                dev.first_seen = prev.first_seen if (prev and prev.first_seen) else ts_iso
                dev.last_seen = ts_iso
                dev.connected = True
                dev.review_level = analysis.level
                dev.review_summary = analysis.summary
                self.devices.upsert(dev, store_serials=settings.store_serial_numbers)
                processed_devices.append(dev)

                id_changed = prev is not None and (
                    (prev.fingerprint and dev.fingerprint and prev.fingerprint != dev.fingerprint)
                    or (prev.vid and prev.pid and (prev.vid != dev.vid or prev.pid != dev.pid))
                )
                if id_changed:
                    evt = ConnectionEvent(
                        event_type=EVENT_IDENTIFIER_CHANGED,
                        timestamp=ts_iso,
                        fingerprint=dev.fingerprint,
                        instance_key=dev.instance_key,
                        device_name=dev.name,
                        manufacturer=dev.manufacturer,
                        product=dev.product,
                        vid=dev.vid,
                        pid=dev.pid,
                        serial_number=dev.serial_number,
                        device_class=dev.device_class,
                        device_path=dev.device_path,
                        review_level=analysis.level,
                        review_reason=analysis.summary,
                    )
                    evt.id = self.events.record(
                        evt,
                        store_serials=settings.store_serial_numbers,
                        extra_details={
                            "reasons": analysis.reasons,
                            "previous_fingerprint": prev.fingerprint if prev else "",
                        },
                    )
                    recorded_events.append(evt)
                    if settings.notify_on_review:
                        notices.append(
                            NotificationItem(
                                timestamp=ts_display,
                                category="review",
                                title="Identifier Change Detected",
                                message=f"{dev.name} ({dev.vid_pid_display}): {analysis.summary}",
                                level=REVIEW_LEVEL_REVIEW,
                            )
                        )
                elif dev.instance_key not in self._last_connected_keys:
                    if self._baseline_done or (prev is not None and not prev.connected):
                        evt = ConnectionEvent(
                            event_type=EVENT_CONNECTED,
                            timestamp=ts_iso,
                            fingerprint=dev.fingerprint,
                            instance_key=dev.instance_key,
                            device_name=dev.name,
                            manufacturer=dev.manufacturer,
                            product=dev.product,
                            vid=dev.vid,
                            pid=dev.pid,
                            serial_number=dev.serial_number,
                            device_class=dev.device_class,
                            device_path=dev.device_path,
                            review_level=analysis.level,
                            review_reason=analysis.summary,
                        )
                        evt.id = self.events.record(
                            evt,
                            store_serials=settings.store_serial_numbers,
                            extra_details={
                                "reasons": analysis.reasons,
                                "serial_classification": analysis.serial_classification,
                            },
                        )
                        recorded_events.append(evt)
                        if settings.notify_on_connect:
                            notices.append(
                                NotificationItem(
                                    timestamp=ts_display,
                                    category="connect",
                                    title="USB Device Connected",
                                    message=f"{dev.name} ({dev.vid_pid_display}) — {analysis.level}",
                                    level=analysis.level,
                                )
                            )
                        if settings.notify_on_review and analysis.level == REVIEW_LEVEL_REVIEW:
                            notices.append(
                                NotificationItem(
                                    timestamp=ts_display,
                                    category="review",
                                    title="Manual Review Recommended",
                                    message=f"{dev.name}: {analysis.summary}",
                                    level=REVIEW_LEVEL_REVIEW,
                                )
                            )

            if self.policy_service is not None:
                p_events, p_notices = self.policy_service.process_scan(
                    devices=processed_devices,
                    new_instance_keys=new_keys,
                    is_initial_baseline=not self._baseline_done,
                    settings=settings,
                    display_timestamp=ts_display,
                )
                recorded_events.extend(p_events)
                notices.extend(p_notices)

            disconnected_keys = (self._last_connected_keys | existing_connected_db) - current_keys
            for key in disconnected_keys:
                prev_dev = self.devices.get_by_instance_key(key)
                self.devices.mark_disconnected(key, timestamp=ts_iso)
                if prev_dev is not None and (self._baseline_done or prev_dev.connected):
                    evt = ConnectionEvent(
                        event_type=EVENT_DISCONNECTED,
                        timestamp=ts_iso,
                        fingerprint=prev_dev.fingerprint,
                        instance_key=prev_dev.instance_key,
                        device_name=prev_dev.name,
                        manufacturer=prev_dev.manufacturer,
                        product=prev_dev.product,
                        vid=prev_dev.vid,
                        pid=prev_dev.pid,
                        serial_number=prev_dev.serial_number,
                        device_class=prev_dev.device_class,
                        device_path=prev_dev.device_path,
                        review_level=prev_dev.review_level,
                        review_reason="Device disconnected from host.",
                    )
                    evt.id = self.events.record(
                        evt,
                        store_serials=settings.store_serial_numbers,
                        extra_details={"last_known_level": prev_dev.review_level},
                    )
                    recorded_events.append(evt)
                    if settings.notify_on_disconnect:
                        notices.append(
                            NotificationItem(
                                timestamp=ts_display,
                                category="disconnect",
                                title="USB Device Disconnected",
                                message=f"{prev_dev.name} ({prev_dev.vid_pid_display})",
                                level=prev_dev.review_level,
                            )
                        )

            self._last_connected_keys = current_keys
            self._baseline_done = True

            snap = ScanSnapshot(
                timestamp=ts_display,
                connected_devices=processed_devices,
                events_recorded=recorded_events,
                notifications=notices,
                monitoring_active=self.is_running,
            )
            self.ui_queue.put(snap)
            return snap

    def _enqueue_notice(self, category: str, title: str, message: str, level: str) -> None:
        self.ui_queue.put(
            ScanSnapshot(
                timestamp=self.last_scan_display,
                connected_devices=self.devices.list_connected(),
                notifications=[
                    NotificationItem(
                        timestamp=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        category=category,
                        title=title,
                        message=message,
                        level=level,
                    )
                ],
                monitoring_active=self.is_running,
            )
        )
