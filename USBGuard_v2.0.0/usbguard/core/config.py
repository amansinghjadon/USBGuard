"""Configuration and default paths matching USBGuard v1.0.0 conventions."""

from __future__ import annotations

import json
import os
import platform
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

VALID_THEMES = ("cyber_navy", "slate_dark")
VALID_CSV_DELIMITERS = (",", ";", "\t")
VALID_ENFORCEMENT_MODES = ("AUDIT_ONLY", "ENFORCE")
DEFAULT_SCAN_INTERVAL = 3
MIN_SCAN_INTERVAL = 1
MAX_SCAN_INTERVAL = 3600


def get_default_data_dir() -> Path:
    system = platform.system()
    if system == "Windows":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "USBGuard"
    if system == "Darwin":
        return Path.home() / "Library" / "Application Support" / "USBGuard"
    xdg = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(xdg) / "USBGuard"


def get_default_db_path() -> Path:
    return get_default_data_dir() / "usb_guard.db"


def get_default_log_path() -> Path:
    return get_default_data_dir() / "usb_guard.log"


def get_default_export_dir() -> Path:
    return Path.home() / "Documents" / "USBGuard_Exports"


def get_default_config_path() -> Path:
    return get_default_data_dir() / "settings.json"


@dataclass
class AppSettings:
    """User-configurable settings mirroring the verified Settings screen + v2.0.0 policies."""

    scan_interval: int = DEFAULT_SCAN_INTERVAL
    theme: str = "cyber_navy"
    db_path: str = ""
    export_dir: str = ""
    csv_delimiter: str = ","
    store_serial_numbers: bool = True
    csv_include_headers: bool = True
    auto_start_monitoring: bool = True
    notify_on_connect: bool = True
    notify_on_disconnect: bool = True
    notify_on_review: bool = True
    notify_on_monitor_state: bool = True
    notify_on_export: bool = True
    native_os_notifications: bool = False
    # v2.0.0 Policy & Lockdown settings (default AUDIT_ONLY prevents accidental lockout)
    enforcement_mode: str = "AUDIT_ONLY"
    block_new_hid_by_default: bool = True
    block_new_storage_when_untrusted: bool = True
    block_composite_network: bool = True
    lockdown_on_screen_lock: bool = True
    protect_baseline_hid: bool = True
    check_autorun_status: bool = True

    def __post_init__(self) -> None:
        if not self.db_path:
            self.db_path = str(get_default_db_path())
        if not self.export_dir:
            self.export_dir = str(get_default_export_dir())
        self.validate()

    def validate(self) -> None:
        try:
            interval = int(self.scan_interval)
        except (TypeError, ValueError):
            interval = DEFAULT_SCAN_INTERVAL
        self.scan_interval = max(MIN_SCAN_INTERVAL, min(MAX_SCAN_INTERVAL, interval))

        if self.theme not in VALID_THEMES:
            self.theme = "cyber_navy"
        if self.csv_delimiter not in VALID_CSV_DELIMITERS:
            self.csv_delimiter = ","
        if self.enforcement_mode not in VALID_ENFORCEMENT_MODES:
            self.enforcement_mode = "AUDIT_ONLY"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "AppSettings":
        allowed = {f for f in cls.__dataclass_fields__}
        filtered = {k: v for k, v in data.items() if k in allowed}
        return cls(**filtered)


class ConfigManager:
    """Atomic JSON settings persistence stored under the USBGuard data directory."""

    def __init__(self, config_path: Path | str | None = None) -> None:
        self.config_path = Path(config_path) if config_path else get_default_config_path()

    def load(self) -> AppSettings:
        if not self.config_path.exists():
            return AppSettings()
        try:
            raw = self.config_path.read_text(encoding="utf-8")
            data = json.loads(raw)
            if isinstance(data, dict):
                return AppSettings.from_dict(data)
        except (OSError, json.JSONDecodeError, TypeError):
            pass
        return AppSettings()

    def save(self, settings: AppSettings) -> None:
        settings.validate()
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(settings.to_dict(), indent=2, sort_keys=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self.config_path.parent), prefix=".settings_", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
            os.replace(tmp_name, self.config_path)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    def reset(self) -> AppSettings:
        defaults = AppSettings()
        self.save(defaults)
        return defaults
