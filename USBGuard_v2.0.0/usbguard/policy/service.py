"""High-level coordinator integrating USB scan results with PolicyEngine & Enforcer."""

from __future__ import annotations

from collections import Counter

from usbguard.core.config import AppSettings
from usbguard.core.models import (
    ACTION_ALLOW,
    ACTION_BLOCK,
    ACTION_WOULD_BLOCK,
    ConnectionEvent,
    EVENT_BLOCKED,
    EVENT_CAPABILITY_BLOCKED,
    EVENT_LOCKDOWN_BLOCK,
    EVENT_WOULD_BLOCK,
    NotificationItem,
    REVIEW_LEVEL_INFO,
    REVIEW_LEVEL_REVIEW,
    USBDevice,
)
from usbguard.policy.classifier import build_interface_record
from usbguard.policy.engine import PolicyEngine
from usbguard.policy.enforcer import DeviceEnforcer
from usbguard.policy.session_lock import SessionLockMonitor
from usbguard.storage.policy_repo import PolicyRepository
from usbguard.storage.repositories import EventRepository, TrustedDeviceRepository, now_iso


class PolicyService:
    """Applies BadUSB, Storage, Capability, and Screen-Lock policies on each scan."""

    def __init__(
        self,
        policy_repo: PolicyRepository,
        trusted_repo: TrustedDeviceRepository,
        events_repo: EventRepository,
        engine: PolicyEngine | None = None,
        enforcer: DeviceEnforcer | None = None,
        lock_monitor: SessionLockMonitor | None = None,
    ) -> None:
        self.policy_repo = policy_repo
        self.trusted_repo = trusted_repo
        self.events_repo = events_repo
        self.engine = engine or PolicyEngine()
        self.enforcer = enforcer or DeviceEnforcer(policy_repo)
        self.lock_monitor = lock_monitor or SessionLockMonitor()

    def process_scan(
        self,
        devices: list[USBDevice],
        new_instance_keys: set[str],
        is_initial_baseline: bool,
        settings: AppSettings,
        display_timestamp: str,
    ) -> tuple[list[ConnectionEvent], list[NotificationItem]]:
        """Sync interfaces, evaluate policies, enforce/audit actions, return events/notices."""
        trusted_fps = self.trusted_repo.trusted_fingerprints()
        rules = self.policy_repo.list_rules(enabled_only=True)
        existing_baseline = self.policy_repo.baseline_instance_ids()
        screen_locked = self.lock_monitor.is_screen_locked()

        # Detect composite devices (multiple interfaces sharing a physical VID:PID/fingerprint)
        fp_counts = Counter(d.fingerprint for d in devices if d.fingerprint)
        events: list[ConnectionEvent] = []
        notices: list[NotificationItem] = []

        for dev in devices:
            iface_key = dev.device_path or dev.instance_key
            is_baseline = is_initial_baseline or (iface_key in existing_baseline)
            iface = build_interface_record(dev, is_baseline=is_baseline)
            prev_iface = self.policy_repo.get_interface(iface.instance_id)
            if prev_iface is not None:
                iface.is_blocked = prev_iface.is_blocked
            self.policy_repo.upsert_interface(iface)

            is_new = (not is_initial_baseline) and (dev.instance_key in new_instance_keys)
            is_trusted = dev.fingerprint in trusted_fps
            has_siblings = fp_counts.get(dev.fingerprint, 0) > 1

            # Evaluate newly arrived devices, locked arrivals, or devices explicitly ruled against
            should_evaluate = is_new or screen_locked or (prev_iface is None and not is_initial_baseline)
            if not should_evaluate:
                # Also honor explicit BLOCK rules added by the user while running
                has_explicit_block = any(
                    r.action == ACTION_BLOCK
                    and (
                        (r.target_type == "DEVICE" and r.fingerprint == dev.fingerprint)
                        or (r.target_type == "CAPABILITY" and r.capability == iface.capability)
                        or (
                            r.target_type == "DEVICE_CAPABILITY"
                            and r.fingerprint == dev.fingerprint
                            and r.capability == iface.capability
                        )
                    )
                    for r in rules
                )
                if not has_explicit_block or iface.is_blocked:
                    continue

            decision = self.engine.evaluate(
                iface=iface,
                is_trusted=is_trusted,
                is_new_arrival=is_new,
                screen_locked=screen_locked,
                settings=settings,
                rules=rules,
                has_sibling_interfaces=has_siblings,
            )
            if decision.action == ACTION_ALLOW:
                continue

            # Avoid spamming identical WOULD_BLOCK entries every 3 seconds
            if decision.action == ACTION_WOULD_BLOCK and not is_new:
                continue

            audit = self.enforcer.apply_decision(decision, mode=settings.enforcement_mode)
            evt_type = EVENT_LOCKDOWN_BLOCK if decision.is_lockdown else (
                EVENT_CAPABILITY_BLOCKED
                if decision.rule_source == "RULE_DEVICE_CAPABILITY"
                else (EVENT_BLOCKED if decision.action == ACTION_BLOCK else EVENT_WOULD_BLOCK)
            )
            evt = ConnectionEvent(
                event_type=evt_type,
                timestamp=now_iso(),
                fingerprint=dev.fingerprint,
                instance_key=dev.instance_key,
                device_name=dev.name,
                manufacturer=dev.manufacturer,
                product=dev.product,
                vid=dev.vid,
                pid=dev.pid,
                serial_number=dev.serial_number,
                device_class=dev.device_class,
                device_path=dev.device_path,
                review_level=REVIEW_LEVEL_REVIEW,
                review_reason=decision.reason,
            )
            evt.id = self.events_repo.record(
                evt,
                store_serials=settings.store_serial_numbers,
                extra_details={
                    "policy_action": audit.action,
                    "mode": audit.mode,
                    "rule_source": decision.rule_source,
                    "capability": decision.capability,
                    "executed": audit.executed,
                    "success": audit.success,
                    "detail": audit.detail,
                    "screen_locked": screen_locked,
                },
            )
            events.append(evt)
            title = (
                "Lockdown Block" if decision.is_lockdown
                else ("Device Blocked" if decision.action == ACTION_BLOCK else "Policy Alert (Audit)")
            )
            notices.append(
                NotificationItem(
                    timestamp=display_timestamp,
                    category="policy",
                    title=title,
                    message=f"[{decision.capability}] {dev.name}: {decision.reason}",
                    level=REVIEW_LEVEL_REVIEW if audit.success else REVIEW_LEVEL_INFO,
                )
            )

        return events, notices
