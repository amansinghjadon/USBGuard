"""Windows session-lock detector & read-only AutoRun/AutoPlay policy checker."""

from __future__ import annotations

import platform
from dataclasses import dataclass


@dataclass(frozen=True)
class AutoRunStatus:
    hardened: bool | None   # True=disabled/hardened, False=enabled/review, None=non-Windows/unknown
    summary: str
    raw_value: str = ""


class SessionLockMonitor:
    """Checks whether the active Windows desktop session is locked (Win+L).

    Includes a manual simulation override so users can safely test Lockdown Mode
    inside a VM without locking their active console session.
    """

    def __init__(self) -> None:
        self._simulated_locked: bool = False

    @property
    def is_simulated(self) -> bool:
        return self._simulated_locked

    def set_simulated_lock(self, locked: bool) -> None:
        self._simulated_locked = bool(locked)

    def is_screen_locked(self) -> bool:
        if self._simulated_locked:
            return True
        if platform.system() != "Windows":
            return False
        return _detect_windows_lock()


def _detect_windows_lock() -> bool:
    """Query Windows input desktop availability via ctypes (read-only)."""
    try:
        import ctypes
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        DESKTOP_SWITCHDESKTOP = 0x0100
        hdesk = user32.OpenInputDesktop(0, False, DESKTOP_SWITCHDESKTOP)
        if not hdesk:
            # When locked (Win+L), OpenInputDesktop for switch access returns NULL.
            return True
        try:
            switched = bool(user32.SwitchDesktop(hdesk))
            return not switched
        finally:
            user32.CloseDesktop(hdesk)
    except Exception:
        return False


def check_windows_autorun_status() -> AutoRunStatus:
    """Read-only inspection of Windows NoDriveTypeAutoRun registry setting."""
    if platform.system() != "Windows":
        return AutoRunStatus(None, "N/A (Windows registry check only)")
    try:
        import winreg  # type: ignore[import-not-found]
        subkey = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer"
        for hive, label in ((winreg.HKEY_LOCAL_MACHINE, "HKLM"), (winreg.HKEY_CURRENT_USER, "HKCU")):
            try:
                with winreg.OpenKey(hive, subkey, 0, winreg.KEY_READ) as key:
                    val, _ = winreg.QueryValueEx(key, "NoDriveTypeAutoRun")
                    ival = int(val)
                    # 0xFF (255) disables AutoRun for all drive types; 0x95 disables removable/network/unknown
                    if ival in (0xFF, 0xB5, 0x95):
                        return AutoRunStatus(True, f"Hardened ({label} = 0x{ival:02X})", hex(ival))
                    return AutoRunStatus(
                        False,
                        f"Review: AutoRun partially enabled ({label} = 0x{ival:02X}; recommend 0xFF)",
                        hex(ival),
                    )
            except FileNotFoundError:
                continue
        return AutoRunStatus(
            False,
            "Not explicitly disabled via NoDriveTypeAutoRun policy (Windows default applies).",
        )
    except Exception as exc:
        return AutoRunStatus(None, f"Unable to read AutoRun policy: {exc}")
