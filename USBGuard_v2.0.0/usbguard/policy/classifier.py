"""Classifies USB devices and composite child interfaces into capabilities."""

from __future__ import annotations

import re

from usbguard.core.models import (
    CAP_AUDIO,
    CAP_HID,
    CAP_HUB,
    CAP_NETWORK,
    CAP_OTHER,
    CAP_STORAGE,
    CAP_VIDEO,
    USBDevice,
    USBInterface,
)

_MI_RE = re.compile(r"&MI_([0-9A-Fa-f]{2})", re.IGNORECASE)


def extract_interface_index(device_path: str) -> str:
    m = _MI_RE.search(device_path or "")
    return f"MI_{m.group(1).upper()}" if m else ""


def classify_capability(
    pnp_class: str,
    service: str = "",
    name: str = "",
    device_path: str = "",
) -> str:
    """Map OS PnP class/service/description strings into a normalized capability."""
    cls = (pnp_class or "").strip().lower()
    svc = (service or "").strip().lower()
    desc = (name or "").strip().lower()
    path = (device_path or "").strip().lower()

    if "root_hub" in path or ("hub" in desc and cls in ("usb", "usbhub", "")):
        return CAP_HUB

    if cls in ("hidclass", "keyboard", "mouse") or svc in ("hidusb", "kbdhid", "mouhid"):
        return CAP_HID
    if any(k in desc for k in ("keyboard", "hid", "input device", "mouse", "keypad")):
        return CAP_HID

    if cls in ("diskdrive", "wpd", "volume", "cdrom") or svc in ("usbstor", "uaspstor", "wudfrd"):
        return CAP_STORAGE
    if any(k in desc for k in ("mass storage", "flash drive", "uasp", "thumb drive", "usb disk", "card reader")):
        return CAP_STORAGE

    if cls in ("net", "network") or svc in ("usbrndis6", "rndismp", "rtux64", "cdc_ether", "cdc_ncm"):
        return CAP_NETWORK
    if any(k in desc for k in ("rndis", "ethernet", "network adapter", "wi-fi", "lan")):
        return CAP_NETWORK

    if cls in ("media", "audioendpoint", "sound") or svc in ("usbaudio", "usbaudio2"):
        return CAP_AUDIO
    if any(k in desc for k in ("audio", "microphone", "headset", "speaker")):
        return CAP_AUDIO

    if cls in ("camera", "image", "video") or svc in ("usbvideo",):
        return CAP_VIDEO
    if any(k in desc for k in ("webcam", "camera", "video")):
        return CAP_VIDEO

    if cls == "hub":
        return CAP_HUB
    return CAP_OTHER


def build_interface_record(device: USBDevice, is_baseline: bool = False) -> USBInterface:
    """Create a normalized USBInterface record from a discovered USBDevice."""
    cap = classify_capability(
        pnp_class=device.device_class,
        service=device.service,
        name=device.name,
        device_path=device.device_path,
    )
    mi = extract_interface_index(device.device_path)
    return USBInterface(
        instance_id=device.device_path or device.instance_key,
        parent_instance_key=device.instance_key,
        fingerprint=device.fingerprint,
        vid=device.vid,
        pid=device.pid,
        capability=cap,
        pnp_class=device.device_class,
        service=device.service,
        description=device.name,
        interface_index=mi,
        is_baseline=is_baseline,
        is_blocked=False,
        last_seen=device.last_seen,
    )
