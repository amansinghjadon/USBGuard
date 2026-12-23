"""Windows USB detector using PowerShell / Win32_PnPEntity CIM queries."""

from __future__ import annotations

import json
import re
import subprocess
import sys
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

logger = get_logger("detection.windows")

_VID_RE = re.compile(r"VID_([0-9A-Fa-f]{4})", re.IGNORECASE)
_PID_RE = re.compile(r"PID_([0-9A-Fa-f]{4})", re.IGNORECASE)

_PS_SCRIPT = (
    "$ErrorActionPreference = 'SilentlyContinue'; "
    "Get-CimInstance -ClassName Win32_PnPEntity | "
    "Where-Object { $_.PNPDeviceID -like 'USB\\*' -and $_.Present -ne $false } | "
    "Select-Object Name, Description, Manufacturer, PNPClass, PNPDeviceID, Service, Status | "
    "ConvertTo-Json -Compress -Depth 2"
)


def parse_windows_pnp_payload(raw_json: str, timestamp: str | None = None) -> list[USBDevice]:
    """Parse JSON returned by Win32_PnPEntity CIM query into USBDevice records."""
    text = (raw_json or "").strip()
    if not text:
        return []
    try:
        parsed: Any = json.loads(text)
    except json.JSONDecodeError as exc:
        logger.warning("Failed to parse Windows PnP JSON: %s", exc)
        return []

    rows = parsed if isinstance(parsed, list) else [parsed]
    ts = timestamp or now_iso()
    devices: list[USBDevice] = []
    seen_keys: set[str] = set()

    for row in rows:
        if not isinstance(row, dict):
            continue
        pnp_id = str(row.get("PNPDeviceID") or "").strip()
        if not pnp_id.upper().startswith("USB\\"):
            continue
        # Skip root hubs with no VID/PID only if they represent pure bus controllers;
        # keep hubs that expose real VID/PID descriptors just like v1.0.0.
        vid_match = _VID_RE.search(pnp_id)
        pid_match = _PID_RE.search(pnp_id)
        if not vid_match and not pid_match and "ROOT_HUB" in pnp_id.upper():
            continue

        vid = normalize_hex_id(vid_match.group(1)) if vid_match else ""
        pid = normalize_hex_id(pid_match.group(1)) if pid_match else ""

        parts = pnp_id.split("\\")
        serial_candidate = parts[-1].strip() if len(parts) >= 3 else ""

        name = str(row.get("Name") or row.get("Description") or "USB Device").strip()
        product = str(row.get("Description") or name or "Unavailable").strip()
        manufacturer = str(row.get("Manufacturer") or "Unavailable").strip()
        device_class = str(row.get("PNPClass") or "USB").strip() or "USB"

        fp = compute_fingerprint(
            vid=vid,
            pid=pid,
            serial_number=serial_candidate,
            manufacturer=manufacturer,
            product=product,
            device_class=device_class,
        )
        inst_key = compute_instance_key(
            platform_name="Windows",
            vid=vid,
            pid=pid,
            device_path=pnp_id,
            serial_number=serial_candidate,
            name=name,
        )
        if inst_key in seen_keys:
            continue
        seen_keys.add(inst_key)

        devices.append(
            USBDevice(
                instance_key=inst_key,
                fingerprint=fp,
                name=name,
                manufacturer=manufacturer,
                product=product,
                vid=vid,
                pid=pid,
                serial_number=serial_candidate,
                device_class=device_class,
                device_path=pnp_id,
                bus_info="Unavailable",
                speed="Unavailable",
                platform="Windows",
                first_seen=ts,
                last_seen=ts,
                connected=True,
                service=str(row.get("Service") or "").strip(),
                status=str(row.get("Status") or "OK").strip(),
            )
        )

    return devices


class WindowsUSBDetector(USBDetector):
    """Queries Windows Plug and Play USB entities via PowerShell CIM (read-only)."""

    platform_label = "Windows"

    def __init__(self, timeout_seconds: float = 10.0) -> None:
        self.timeout_seconds = timeout_seconds

    def scan(self) -> list[USBDevice]:
        creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
        cmd = [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-Command",
            _PS_SCRIPT,
        ]
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout_seconds,
                shell=False,
                creationflags=creation_flags,
            )
        except FileNotFoundError:
            logger.error("powershell.exe not found; cannot enumerate Windows USB devices")
            return []
        except subprocess.TimeoutExpired:
            logger.warning("Windows USB CIM scan timed out after %.1fs", self.timeout_seconds)
            return []
        except OSError as exc:
            logger.error("Windows USB scan failed: %s", exc)
            return []

        if proc.returncode != 0:
            stderr = (proc.stderr or "").strip()
            logger.warning("PowerShell CIM query returned %d: %s", proc.returncode, stderr[:300])
            return []

        return parse_windows_pnp_payload(proc.stdout)
