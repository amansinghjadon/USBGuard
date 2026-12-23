"""4-section security & inventory audit report builder matching USBGuard v1.0.0."""

from __future__ import annotations

from usbguard import __app_name__, __version__
from usbguard.core.models import (
    ConnectionEvent,
    REVIEW_LEVEL_INFO,
    REVIEW_LEVEL_LOW,
    REVIEW_LEVEL_REVIEW,
    TrustedDevice,
    USBDevice,
)
from usbguard.core.platform_info import get_host_platform_info
from usbguard.storage.repositories import now_iso

REPORT_SCOPES = ("ALL", "CONNECTED", "REVIEW", "TRUSTED", "HISTORY")


def filter_devices_for_scope(devices: list[USBDevice], scope: str) -> list[USBDevice]:
    s = (scope or "ALL").upper()
    if s == "REVIEW":
        return [d for d in devices if d.review_level in (REVIEW_LEVEL_REVIEW, REVIEW_LEVEL_LOW)]
    return list(devices)


def build_report_text(
    devices: list[USBDevice],
    trusted: list[TrustedDevice],
    events: list[ConnectionEvent],
    total_event_count: int,
    scope: str = "ALL",
) -> str:
    """Generate monospace preview matching the verified Reports screen layout."""
    scope_u = (scope or "ALL").upper()
    host = get_host_platform_info()
    review_count = sum(1 for d in devices if d.review_level == REVIEW_LEVEL_REVIEW)
    low_count = sum(1 for d in devices if d.review_level == REVIEW_LEVEL_LOW)
    info_count = sum(1 for d in devices if d.review_level == REVIEW_LEVEL_INFO)

    lines: list[str] = [
        f"{__app_name__} v{__version__} - SECURITY & INVENTORY REPORT",
        "=" * 64,
        f"Generated At       : {now_iso()}",
        f"Host OS            : {host.telemetry_label}",
        f"Report Scope       : {scope_u}",
        f"Connected Devices  : {len(devices)}",
        f"Trusted Devices    : {len(trusted)}",
        f"Total Events       : {total_event_count}",
        f"Review Required    : {review_count}",
        f"Low Info Devices   : {low_count}",
        f"Normal (INFO)      : {info_count}",
        "",
    ]

    if scope_u in ("ALL", "CONNECTED"):
        lines.extend(
            [
                "1. CURRENT USB INVENTORY",
                "-" * 64,
            ]
        )
        if not devices:
            lines.append("  No USB devices currently connected.")
        else:
            for d in devices:
                vid = d.vid or "----"
                pid = d.pid or "----"
                lines.append(
                    f"  - {d.name} | VID:{vid} PID:{pid} | Class:{d.device_class} | Level:{d.review_level}"
                )
        lines.append("")

    if scope_u in ("ALL", "REVIEW"):
        lines.extend(
            [
                "2. DEVICES REQUIRING REVIEW / LIMITED INFO",
                "-" * 64,
            ]
        )
        flagged = [d for d in devices if d.review_level in (REVIEW_LEVEL_REVIEW, REVIEW_LEVEL_LOW)]
        if not flagged:
            lines.append("  No devices currently flagged for review or limited info.")
        else:
            for d in flagged:
                lines.append(f"  - [{d.review_level}] {d.name}: {d.review_summary}")
        lines.append("")

    if scope_u in ("ALL", "TRUSTED"):
        lines.extend(
            [
                "3. TRUSTED DEVICES",
                "-" * 64,
            ]
        )
        if not trusted:
            lines.append("  No trusted devices registered.")
        else:
            for t in trusted:
                lines.append(
                    f"  - {t.custom_name} ({t.device_name}) | VID:{t.vid or '----'} PID:{t.pid or '----'} | FP:{t.fingerprint}"
                )
                if t.notes:
                    lines.append(f"      Notes: {t.notes}")
        lines.append("")

    if scope_u in ("ALL", "HISTORY"):
        lines.extend(
            [
                "4. RECENT CONNECTION HISTORY (UP TO 25 ENTRIES)",
                "-" * 64,
            ]
        )
        recent = events[:25]
        if not recent:
            lines.append("  No connection events logged yet.")
        else:
            for e in recent:
                lines.append(
                    f"  - [{e.timestamp}] {e.event_type} | {e.device_name} | "
                    f"VID:{e.vid or '----'} PID:{e.pid or '----'} | {e.review_level}"
                )
        lines.append("")

    lines.extend(
        [
            "SECURITY NOTE",
            "-" * 64,
            "USB Guard is read-only and never modifies or deletes files on USB media.",
            "Descriptor review cannot inspect firmware or prove a device is safe/malicious.",
        ]
    )
    return "\n".join(lines)
