"""CSV report exporter respecting delimiter, header, and serial-privacy settings."""

from __future__ import annotations

import csv
from pathlib import Path

from usbguard.core.models import ConnectionEvent, TrustedDevice, USBDevice


def export_report_csv(
    output_path: Path | str,
    devices: list[USBDevice],
    trusted: list[TrustedDevice],
    events: list[ConnectionEvent],
    scope: str = "ALL",
    delimiter: str = ",",
    include_headers: bool = True,
    store_serial_numbers: bool = True,
) -> Path:
    """Export USBGuard inventory/trust/history records to a CSV file."""
    target = Path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    scope_u = (scope or "ALL").upper()

    headers = [
        "Section",
        "Timestamp",
        "EventOrStatus",
        "Name",
        "Manufacturer",
        "VID",
        "PID",
        "SerialNumber",
        "DeviceClass",
        "Fingerprint",
        "ReviewLevel",
        "SummaryOrNotes",
    ]

    with target.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, delimiter=delimiter)
        if include_headers:
            writer.writerow(headers)

        if scope_u in ("ALL", "CONNECTED", "REVIEW"):
            for d in devices:
                if scope_u == "REVIEW" and d.review_level not in ("REVIEW", "LOW"):
                    continue
                writer.writerow(
                    [
                        "INVENTORY",
                        d.last_seen,
                        "CONNECTED" if d.connected else "DISCONNECTED",
                        d.name,
                        d.manufacturer,
                        d.vid,
                        d.pid,
                        d.serial_number if store_serial_numbers else "",
                        d.device_class,
                        d.fingerprint,
                        d.review_level,
                        d.review_summary,
                    ]
                )

        if scope_u in ("ALL", "TRUSTED"):
            for t in trusted:
                writer.writerow(
                    [
                        "TRUSTED",
                        t.added_at,
                        "APPROVED",
                        t.custom_name,
                        t.manufacturer,
                        t.vid,
                        t.pid,
                        t.serial_number if store_serial_numbers else "",
                        t.device_class,
                        t.fingerprint,
                        "TRUSTED",
                        t.notes or t.device_name,
                    ]
                )

        if scope_u in ("ALL", "HISTORY"):
            for e in events:
                writer.writerow(
                    [
                        "HISTORY",
                        e.timestamp,
                        e.event_type,
                        e.device_name,
                        e.manufacturer,
                        e.vid,
                        e.pid,
                        e.serial_number if store_serial_numbers else "",
                        e.device_class,
                        e.fingerprint,
                        e.review_level,
                        e.review_reason,
                    ]
                )

    return target
