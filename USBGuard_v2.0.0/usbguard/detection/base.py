"""Abstract USB detector interface."""

from __future__ import annotations

from abc import ABC, abstractmethod

from usbguard.core.models import USBDevice


class USBDetector(ABC):
    """Platform-specific USB peripheral discovery backend."""

    platform_label: str = "Unknown"

    @abstractmethod
    def scan(self) -> list[USBDevice]:
        """Return all currently connected USB devices (read-only)."""
