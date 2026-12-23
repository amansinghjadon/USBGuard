"""Stable device fingerprinting, instance keys, and serial classification."""

from __future__ import annotations

import hashlib
import re

_VALID_HEX_4 = re.compile(r"^[0-9A-Fa-f]{4}$")
_SYNTHETIC_SERIAL_PATTERNS = (
    re.compile(r"&"),                         # Windows PnP composite/generated instance suffix
    re.compile(r"\d{4}:\d{2}:\d{2}\.\d"),     # PCI/QEMU bus path embedded in serial
    re.compile(r"^MSFT\d+", re.IGNORECASE),   # Microsoft virtual hub synthetic serial
    re.compile(r"^[0-9A-Fa-f]+-\d+-\d+"),     # Port/hub topology string
)


def normalize_hex_id(value: str | None) -> str:
    """Normalize a 4-char USB Vendor ID or Product ID (returns '' if missing/invalid)."""
    if not value:
        return ""
    cleaned = value.strip().lower().removeprefix("0x").upper()
    if _VALID_HEX_4.match(cleaned) and cleaned != "0000":
        return cleaned
    return ""


def is_valid_vid_pid(vid: str | None, pid: str | None) -> bool:
    """Return True if both VID and PID are non-zero 4-hex-digit identifiers."""
    return bool(normalize_hex_id(vid) and normalize_hex_id(pid))


def classify_serial_number(serial: str | None) -> str:
    """Distinguish true hardware serials from OS/VM-generated instance strings."""
    s = (serial or "").strip()
    if not s or s.lower() in ("unavailable", "none", "unknown", "n/a"):
        return "Unavailable"
    for pat in _SYNTHETIC_SERIAL_PATTERNS:
        if pat.search(s):
            return "Instance / Port Identifier (non-hardware serial)"
    if len(s) < 4:
        return "Short / Limited Identifier"
    if len(set(s.replace("-", "").replace("0", ""))) == 0:
        return "Placeholder / Zero-filled"
    return "Hardware Serial"


def _sha256_prefix(parts: list[str], length: int = 24) -> str:
    normalized = "|".join((p or "").strip().lower() for p in parts)
    return hashlib.sha256(normalized.encode("utf-8", errors="replace")).hexdigest()[:length]


def compute_fingerprint(
    vid: str,
    pid: str,
    serial_number: str,
    manufacturer: str,
    product: str,
    device_class: str,
) -> str:
    """Compute a stable 24-hex hardware identity fingerprint (matches v1.0.0 format)."""
    serial_kind = classify_serial_number(serial_number)
    identity_serial = serial_number if serial_kind == "Hardware Serial" else ""
    return _sha256_prefix(
        [
            normalize_hex_id(vid) or (vid or "").strip(),
            normalize_hex_id(pid) or (pid or "").strip(),
            identity_serial,
            manufacturer,
            product,
            device_class,
        ],
        length=24,
    )


def compute_instance_key(
    platform_name: str,
    vid: str,
    pid: str,
    device_path: str,
    serial_number: str,
    name: str,
) -> str:
    """Compute a unique 24-hex per-attachment/path key (PK in `devices` table)."""
    return _sha256_prefix(
        [
            platform_name,
            normalize_hex_id(vid) or (vid or "").strip(),
            normalize_hex_id(pid) or (pid or "").strip(),
            device_path or serial_number or name,
        ],
        length=24,
    )
