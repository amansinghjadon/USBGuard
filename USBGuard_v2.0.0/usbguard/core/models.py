"""Core data models for USBGuard."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


REVIEW_LEVEL_INFO = "INFO"
REVIEW_LEVEL_LOW = "LOW"
REVIEW_LEVEL_REVIEW = "REVIEW"
REVIEW_LEVELS = (REVIEW_LEVEL_INFO, REVIEW_LEVEL_LOW, REVIEW_LEVEL_REVIEW)

EVENT_CONNECTED = "CONNECTED"
EVENT_DISCONNECTED = "DISCONNECTED"
EVENT_IDENTIFIER_CHANGED = "IDENTIFIER_CHANGED"
EVENT_TRUSTED = "TRUSTED"
EVENT_UNTRUSTED = "UNTRUSTED"
EVENT_BLOCKED = "BLOCKED"
EVENT_WOULD_BLOCK = "WOULD_BLOCK"
EVENT_CAPABILITY_BLOCKED = "CAPABILITY_BLOCKED"
EVENT_LOCKDOWN_BLOCK = "LOCKDOWN_BLOCK"
EVENT_UNBLOCKED = "UNBLOCKED"
EVENT_LOCK_STATE = "LOCK_STATE"
EVENT_TYPES = (
    EVENT_CONNECTED,
    EVENT_DISCONNECTED,
    EVENT_IDENTIFIER_CHANGED,
    EVENT_TRUSTED,
    EVENT_UNTRUSTED,
    EVENT_BLOCKED,
    EVENT_WOULD_BLOCK,
    EVENT_CAPABILITY_BLOCKED,
    EVENT_LOCKDOWN_BLOCK,
    EVENT_UNBLOCKED,
    EVENT_LOCK_STATE,
)

MODE_AUDIT = "AUDIT_ONLY"
MODE_ENFORCE = "ENFORCE"
ENFORCEMENT_MODES = (MODE_AUDIT, MODE_ENFORCE)

CAP_HID = "HID"
CAP_STORAGE = "STORAGE"
CAP_NETWORK = "NETWORK"
CAP_AUDIO = "AUDIO"
CAP_VIDEO = "VIDEO"
CAP_HUB = "HUB"
CAP_OTHER = "OTHER"
CAPABILITIES = (CAP_HID, CAP_STORAGE, CAP_NETWORK, CAP_AUDIO, CAP_VIDEO, CAP_HUB, CAP_OTHER)

ACTION_ALLOW = "ALLOW"
ACTION_BLOCK = "BLOCK"
ACTION_AUDIT = "AUDIT"
ACTION_WOULD_BLOCK = "WOULD_BLOCK"
POLICY_ACTIONS = (ACTION_ALLOW, ACTION_BLOCK, ACTION_AUDIT)


@dataclass
class USBDevice:
    """Normalized USB device record compatible with the v1.0.0 `devices` table."""

    instance_key: str
    fingerprint: str
    name: str
    manufacturer: str = "Unavailable"
    product: str = "Unavailable"
    vid: str = ""
    pid: str = ""
    serial_number: str = ""
    device_class: str = "Unknown"
    device_path: str = ""
    bus_info: str = "Unavailable"
    speed: str = "Unavailable"
    platform: str = "Unknown"
    first_seen: str = ""
    last_seen: str = ""
    connected: bool = True
    review_level: str = REVIEW_LEVEL_REVIEW
    review_summary: str = ""
    service: str = ""
    status: str = "OK"

    @property
    def vid_pid_display(self) -> str:
        v = self.vid.upper() if self.vid else "----"
        p = self.pid.upper() if self.pid else "----"
        return f"{v} : {p}"

    @property
    def bus_speed_display(self) -> str:
        b = self.bus_info or "Unavailable"
        s = self.speed or "Unavailable"
        return f"{b} | {s}"


@dataclass
class USBInterface:
    """Individual interface/capability on a physical or composite USB device."""

    instance_id: str
    parent_instance_key: str
    fingerprint: str
    vid: str
    pid: str
    capability: str
    pnp_class: str = "Unknown"
    service: str = ""
    description: str = ""
    interface_index: str = ""
    is_baseline: bool = False
    is_blocked: bool = False
    last_seen: str = ""


@dataclass
class PolicyRule:
    """Allow/Block rule scoped to a device fingerprint, capability, or composite pair."""

    target_type: str  # "DEVICE", "CAPABILITY", "DEVICE_CAPABILITY"
    action: str       # "ALLOW", "BLOCK"
    fingerprint: str = ""
    capability: str = ""
    reason: str = ""
    enabled: bool = True
    created_at: str = ""
    id: int | None = None


@dataclass
class PolicyDecision:
    """Explainable decision returned by PolicyEngine for one device interface."""

    action: str          # "ALLOW", "BLOCK", "WOULD_BLOCK"
    reason: str
    rule_source: str     # e.g. "LOCKDOWN", "BASELINE_HID_SAFEGUARD", "RULE_DEVICE_CAPABILITY", "DEFAULT_NEW_HID"
    capability: str
    instance_id: str
    fingerprint: str
    device_name: str
    is_lockdown: bool = False


@dataclass
class EnforcementAction:
    """Audit log entry stored in `enforcement_actions`."""

    timestamp: str
    mode: str
    action: str
    instance_id: str
    fingerprint: str
    device_name: str
    capability: str
    rule_source: str
    reason: str
    executed: bool
    success: bool
    detail: str = ""
    id: int | None = None


@dataclass
class AnalysisResult:
    """Conservative heuristic review outcome for a USB device."""

    level: str
    summary: str
    reasons: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    serial_classification: str = "Unavailable"
    is_trusted: bool = False


@dataclass
class TrustedDevice:
    """User-approved trusted USB fingerprint record (`trusted_devices` table)."""

    fingerprint: str
    custom_name: str
    device_name: str
    manufacturer: str = "Unavailable"
    product: str = "Unavailable"
    vid: str = ""
    pid: str = ""
    serial_number: str = ""
    device_class: str = "Unknown"
    added_at: str = ""
    notes: str = ""


@dataclass
class ConnectionEvent:
    """Audit event record (`connection_events` table)."""

    event_type: str
    timestamp: str
    fingerprint: str
    instance_key: str
    device_name: str
    manufacturer: str = "Unavailable"
    product: str = "Unavailable"
    vid: str = ""
    pid: str = ""
    serial_number: str = ""
    device_class: str = "Unknown"
    device_path: str = ""
    review_level: str = REVIEW_LEVEL_REVIEW
    review_reason: str = ""
    details_json: str = "{}"
    id: int | None = None


@dataclass
class NotificationItem:
    """In-app notification entry."""

    timestamp: str
    category: str
    title: str
    message: str
    level: str = REVIEW_LEVEL_INFO
    metadata: dict[str, Any] = field(default_factory=dict)
