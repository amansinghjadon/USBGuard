"""macOS USB detector using system_profiler JSON trees (preserved v1.0.0 interface)."""

from __future__ import annotations

import json
import re
import subprocess
from typing import Any

from usbguard.core.fingerprinting import (
    compute_fingerprint,
    compute_instance_key,
    normalize_hex_id,
)
from usbguard.core.logging_setup import get_logger
from usbguard.core.models import USBDevice
from usbguard.detection.base import USBDetector
from usbguard.storage.repositories import now_iso

logger = get_logger("detection.macos")
_HEX_RE = re.compile(r"(0x[0-9A-Fa-f]{4})", re.IGNORECASE)


def _extract_hex(val: Any) -> str:
    text = str(val or "")
    m = _HEX_RE.search(text)
    if m:
        return normalize_hex_id(m.group(1))
    return normalize_hex_id(text)


def parse_macos_profiler_payload(raw_json: str, timestamp: str | None = None) -> list[USBDevice]:
    try:
        parsed = json.loads(raw_json or "{}")
    except json.JSONDecodeError as exc:
        logger.warning("Failed to parse system_profiler JSON: %s", exc)
        return []

    ts = timestamp or now_iso()
    devices: list[USBDevice] = []
    seen_keys: set[str] = set()

    def _walk(items: list[Any], parent_bus: str = "USB") -> None:
        for item in items:
            if not isinstance(item, dict):
                continue
            bus_name = str(item.get("_name") or parent_bus)
            nested = item.get("_items")
            vid = _extract_hex(item.get("vendor_id"))
            pid = _extract_hex(item.get("product_id"))

            if vid or pid or item.get("serial_num"):
                name = str(item.get("_name") or "USB Device").strip()
                manufacturer = str(item.get("manufacturer") or "Unavailable").strip()
                serial = str(item.get("serial_num") or "").strip()
                speed = str(item.get("device_speed") or "Unavailable").strip()
                location_id = str(item.get("location_id") or "").strip()
                device_path = location_id or f"{parent_bus}/{name}"
                bus_info = str(item.get("bus_power") or parent_bus or "Unavailable").strip()

                fp = compute_fingerprint(vid, pid, serial, manufacturer, name, "USB")
                inst_key = compute_instance_key("macOS", vid, pid, device_path, serial, name)
                if inst_key not in seen_keys:
                    seen_keys.add(inst_key)
                    devices.append(
                        USBDevice(
                            instance_key=inst_key,
                            fingerprint=fp,
                            name=name,
                            manufacturer=manufacturer,
                            product=name,
                            vid=vid,
                            pid=pid,
                            serial_number=serial,
                            device_class="USB",
                            device_path=device_path,
                            bus_info=bus_info,
                            speed=speed,
                            platform="macOS",
                            first_seen=ts,
                            last_seen=ts,
                            connected=True,
                        )
                    )

            if isinstance(nested, list):
                _walk(nested, parent_bus=bus_name)

    for key in ("SPUSBDataType", "SPUSBHostDataType"):
        tree = parsed.get(key)
        if isinstance(tree, list):
            _walk(tree)
    return devices


class MacOSUSBDetector(USBDetector):
    platform_label = "macOS"

    def __init__(self, timeout_seconds: float = 10.0) -> None:
        self.timeout_seconds = timeout_seconds

    def scan(self) -> list[USBDevice]:
        cmd = ["system_profiler", "-json", "SPUSBDataType", "SPUSBHostDataType"]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                shell=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            logger.warning("macOS USB scan failed: %s", exc)
            return []
        if proc.returncode != 0:
            return []
        return parse_macos_profiler_payload(proc.stdout)
