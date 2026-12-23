"""Explicit user-controlled trust management workflow."""

from __future__ import annotations

from usbguard.analysis.heuristics import HeuristicAnalyzer
from usbguard.core.models import (
    ConnectionEvent,
    EVENT_TRUSTED,
    EVENT_UNTRUSTED,
    TrustedDevice,
    USBDevice,
)
from usbguard.storage.repositories import (
    DeviceRepository,
    EventRepository,
    TrustedDeviceRepository,
    now_iso,
)


class TrustService:
    """Manages explicit approval/removal of trusted device fingerprints."""

    def __init__(
        self,
        devices: DeviceRepository,
        trusted: TrustedDeviceRepository,
        events: EventRepository,
        analyzer: HeuristicAnalyzer,
    ) -> None:
        self.devices = devices
        self.trusted = trusted
        self.events = events
        self.analyzer = analyzer

    def trust_device(
        self,
        device: USBDevice,
        custom_name: str,
        notes: str = "",
        store_serials: bool = True,
    ) -> TrustedDevice:
        ts = now_iso()
        record = TrustedDevice(
            fingerprint=device.fingerprint,
            custom_name=custom_name.strip() or device.name,
            device_name=device.name,
            manufacturer=device.manufacturer,
            product=device.product,
            vid=device.vid,
            pid=device.pid,
            serial_number=device.serial_number,
            device_class=device.device_class,
            added_at=ts,
            notes=notes.strip(),
        )
        self.trusted.upsert(record, store_serials=store_serials)
        self._reanalyze_matching(device.fingerprint, store_serials=store_serials)

        refreshed = self.devices.get_by_instance_key(device.instance_key) or device
        self.events.record(
            ConnectionEvent(
                event_type=EVENT_TRUSTED,
                timestamp=ts,
                fingerprint=device.fingerprint,
                instance_key=device.instance_key,
                device_name=record.custom_name,
                manufacturer=device.manufacturer,
                product=device.product,
                vid=device.vid,
                pid=device.pid,
                serial_number=device.serial_number,
                device_class=device.device_class,
                device_path=device.device_path,
                review_level=refreshed.review_level,
                review_reason=f"Explicitly trusted by user ({record.custom_name}).",
            ),
            store_serials=store_serials,
            extra_details={"notes": record.notes},
        )
        return record

    def untrust_fingerprint(
        self,
        fingerprint: str,
        store_serials: bool = True,
    ) -> bool:
        existing = self.trusted.get(fingerprint)
        removed = self.trusted.remove(fingerprint)
        if not removed:
            return False

        matching = self.devices.get_by_fingerprint(fingerprint)
        self._reanalyze_matching(fingerprint, store_serials=store_serials)

        ref = matching[0] if matching else None
        self.events.record(
            ConnectionEvent(
                event_type=EVENT_UNTRUSTED,
                timestamp=now_iso(),
                fingerprint=fingerprint,
                instance_key=ref.instance_key if ref else "",
                device_name=(existing.custom_name if existing else (ref.name if ref else fingerprint)),
                manufacturer=ref.manufacturer if ref else (existing.manufacturer if existing else "Unavailable"),
                product=ref.product if ref else (existing.product if existing else "Unavailable"),
                vid=ref.vid if ref else (existing.vid if existing else ""),
                pid=ref.pid if ref else (existing.pid if existing else ""),
                serial_number=ref.serial_number if ref else (existing.serial_number if existing else ""),
                device_class=ref.device_class if ref else (existing.device_class if existing else "Unknown"),
                device_path=ref.device_path if ref else "",
                review_level="REVIEW",
                review_reason="Removed from user's Trusted Devices list.",
            ),
            store_serials=store_serials,
        )
        return True

    def update_notes(self, fingerprint: str, custom_name: str, notes: str) -> None:
        self.trusted.update_label_and_notes(fingerprint, custom_name, notes)

    def _reanalyze_matching(self, fingerprint: str, store_serials: bool) -> None:
        is_trusted = self.trusted.is_trusted(fingerprint)
        for dev in self.devices.get_by_fingerprint(fingerprint):
            analysis = self.analyzer.analyze(dev, is_trusted=is_trusted)
            dev.review_level = analysis.level
            dev.review_summary = analysis.summary
            self.devices.upsert(dev, store_serials=store_serials)
