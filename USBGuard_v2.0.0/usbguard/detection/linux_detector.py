"""Linux USB detector reading /sys/bus/usb/devices sysfs attributes."""

from __future__ import annotations

from pathlib import Path

from usbguard.core.fingerprinting import (
    compute_fingerprint,
    compute_instance_key,
    normalize_hex_id,
)
from usbguard.core.models import USBDevice
from usbguard.detection.base import USBDetector
from usbguard.storage.repositories import now_iso

_USB_CLASS_MAP = {
    "00": "Defined at Interface",
    "01": "Audio",
    "02": "CDC/Communications",
    "03": "HIDClass",
    "07": "Printer",
    "08": "Mass Storage",
    "09": "Hub",
    "0e": "Video",
    "e0": "Wireless",
    "ef": "Miscellaneous",
    "ff": "Vendor Specific",
}


def _read_attr(folder: Path, name: str) -> str:
    target = folder / name
    try:
        return target.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


class LinuxUSBDetector(USBDetector):
    platform_label = "Linux"

    def __init__(self, sysfs_root: Path | str = "/sys/bus/usb/devices") -> None:
        self.sysfs_root = Path(sysfs_root)

    def scan(self) -> list[USBDevice]:
        if not self.sysfs_root.exists():
            return []
        ts = now_iso()
        devices: list[USBDevice] = []
        seen_keys: set[str] = set()

        for entry in sorted(self.sysfs_root.iterdir()):
            if ":" in entry.name:
                continue  # skip individual interface entries
            vid = normalize_hex_id(_read_attr(entry, "idVendor"))
            pid = normalize_hex_id(_read_attr(entry, "idProduct"))
            if not vid and not pid:
                continue
            product = _read_attr(entry, "product") or "USB Device"
            manufacturer = _read_attr(entry, "manufacturer") or "Unavailable"
            serial = _read_attr(entry, "serial")
            cls_code = _read_attr(entry, "bDeviceClass").lower()
            device_class = _USB_CLASS_MAP.get(cls_code, f"USB ({cls_code})" if cls_code else "USB")
            speed_raw = _read_attr(entry, "speed")
            speed = f"{speed_raw} Mbps" if speed_raw else "Unavailable"
            busnum = _read_attr(entry, "busnum")
            devnum = _read_attr(entry, "devnum")
            bus_info = f"Bus {busnum} Dev {devnum}" if busnum and devnum else "Unavailable"
            device_path = str(entry)

            fp = compute_fingerprint(vid, pid, serial, manufacturer, product, device_class)
            inst_key = compute_instance_key("Linux", vid, pid, device_path, serial, product)
            if inst_key in seen_keys:
                continue
            seen_keys.add(inst_key)

            devices.append(
                USBDevice(
                    instance_key=inst_key,
                    fingerprint=fp,
                    name=product,
                    manufacturer=manufacturer,
                    product=product,
                    vid=vid,
                    pid=pid,
                    serial_number=serial,
                    device_class=device_class,
                    device_path=device_path,
                    bus_info=bus_info,
                    speed=speed,
                    platform="Linux",
                    first_seen=ts,
                    last_seen=ts,
                    connected=True,
                )
            )
        return devices
