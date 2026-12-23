"""Factory returning the appropriate USBDetector for the current OS."""

from __future__ import annotations

import platform

from usbguard.detection.base import USBDetector
from usbguard.detection.linux_detector import LinuxUSBDetector
from usbguard.detection.macos_detector import MacOSUSBDetector
from usbguard.detection.windows_detector import WindowsUSBDetector


def create_detector() -> USBDetector:
    system = platform.system()
    if system == "Windows":
        return WindowsUSBDetector()
    if system == "Darwin":
        return MacOSUSBDetector()
    return LinuxUSBDetector()
