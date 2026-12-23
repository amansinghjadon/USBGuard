"""Deterministic policy evaluation engine for BadUSB, storage, capability, and lockdown."""

from __future__ import annotations

from usbguard.core.config import AppSettings
from usbguard.core.models import (
    ACTION_ALLOW,
    ACTION_BLOCK,
    ACTION_WOULD_BLOCK,
    CAP_HID,
    CAP_HUB,
    CAP_NETWORK,
    CAP_STORAGE,
    MODE_ENFORCE,
    PolicyDecision,
    PolicyRule,
    USBInterface,
)


class PolicyEngine:
    """Evaluates USB interfaces strictly in safety-first precedence order:

    1. Hubs & root controllers -> ALLOW (never sever parent bus topology blindly)
    2. Baseline HID safeguard -> ALLOW pre-existing keyboards/mice to prevent lockout
    3. Screen-lock lockdown -> BLOCK newly connected non-baseline devices while locked
       (even if previously allowlisted/trusted)
    4. Explicit DEVICE_CAPABILITY rule -> ALLOW or BLOCK specific interface on same physical device
    5. Explicit DEVICE rule -> ALLOW or BLOCK entire device fingerprint
    6. Explicit CAPABILITY rule -> global ALLOW or BLOCK for capability type
    7. Default security posture:
       - Untrusted new HID/input -> BLOCK (BadUSB defense)
       - Untrusted new Mass Storage -> BLOCK (unauthorized data access defense)
       - Untrusted composite Network adapter -> BLOCK (hidden rogue NIC defense)
       - Trusted / benign other -> ALLOW
    """

    def evaluate(
        self,
        iface: USBInterface,
        is_trusted: bool,
        is_new_arrival: bool,
        screen_locked: bool,
        settings: AppSettings,
        rules: list[PolicyRule],
        has_sibling_interfaces: bool = False,
    ) -> PolicyDecision:
        block_action = ACTION_BLOCK if settings.enforcement_mode == MODE_ENFORCE else ACTION_WOULD_BLOCK

        # 1. Never blindly disable USB hubs
        if iface.capability == CAP_HUB:
            return PolicyDecision(
                action=ACTION_ALLOW,
                reason="USB hub topology preserved.",
                rule_source="HUB_PRESERVE",
                capability=iface.capability,
                instance_id=iface.instance_id,
                fingerprint=iface.fingerprint,
                device_name=iface.description,
            )

        # 2. Prevent locking out the user's pre-existing keyboard/mouse
        if settings.protect_baseline_hid and iface.is_baseline and iface.capability == CAP_HID:
            return PolicyDecision(
                action=ACTION_ALLOW,
                reason="Protected baseline HID input device (prevents keyboard/mouse lockout).",
                rule_source="BASELINE_HID_SAFEGUARD",
                capability=iface.capability,
                instance_id=iface.instance_id,
                fingerprint=iface.fingerprint,
                device_name=iface.description,
            )

        # 3. Auto-lockdown when screen is locked (blocks new arrivals even if previously allowed)
        if settings.lockdown_on_screen_lock and screen_locked and is_new_arrival and not iface.is_baseline:
            return PolicyDecision(
                action=block_action,
                reason=(
                    "Screen is locked: newly plugged USB device blocked automatically "
                    "(even if previously allowlisted)."
                ),
                rule_source="LOCKDOWN",
                capability=iface.capability,
                instance_id=iface.instance_id,
                fingerprint=iface.fingerprint,
                device_name=iface.description,
                is_lockdown=True,
            )

        active_rules = [r for r in rules if r.enabled]

        # 4. Per-device capability override (e.g. allow STORAGE, block HID on same device)
        for rule in active_rules:
            if (
                rule.target_type == "DEVICE_CAPABILITY"
                and rule.fingerprint == iface.fingerprint
                and rule.capability.upper() == iface.capability.upper()
            ):
                if rule.action == ACTION_BLOCK:
                    return PolicyDecision(
                        action=block_action,
                        reason=rule.reason or f"Capability {iface.capability} blocked by device policy.",
                        rule_source="RULE_DEVICE_CAPABILITY",
                        capability=iface.capability,
                        instance_id=iface.instance_id,
                        fingerprint=iface.fingerprint,
                        device_name=iface.description,
                    )
                return PolicyDecision(
                    action=ACTION_ALLOW,
                    reason=rule.reason or f"Capability {iface.capability} explicitly allowed for this device.",
                    rule_source="RULE_DEVICE_CAPABILITY",
                    capability=iface.capability,
                    instance_id=iface.instance_id,
                    fingerprint=iface.fingerprint,
                    device_name=iface.description,
                )

        # 5. Per-device allow/block rule
        for rule in active_rules:
            if rule.target_type == "DEVICE" and rule.fingerprint == iface.fingerprint:
                if rule.action == ACTION_BLOCK:
                    return PolicyDecision(
                        action=block_action,
                        reason=rule.reason or "Device fingerprint explicitly blocked.",
                        rule_source="RULE_DEVICE",
                        capability=iface.capability,
                        instance_id=iface.instance_id,
                        fingerprint=iface.fingerprint,
                        device_name=iface.description,
                    )
                return PolicyDecision(
                    action=ACTION_ALLOW,
                    reason=rule.reason or "Device fingerprint explicitly allowed.",
                    rule_source="RULE_DEVICE",
                    capability=iface.capability,
                    instance_id=iface.instance_id,
                    fingerprint=iface.fingerprint,
                    device_name=iface.description,
                )

        # 6. Global capability rule
        for rule in active_rules:
            if rule.target_type == "CAPABILITY" and rule.capability.upper() == iface.capability.upper():
                if rule.action == ACTION_BLOCK:
                    return PolicyDecision(
                        action=block_action,
                        reason=rule.reason or f"All {iface.capability} interfaces blocked by global rule.",
                        rule_source="RULE_CAPABILITY",
                        capability=iface.capability,
                        instance_id=iface.instance_id,
                        fingerprint=iface.fingerprint,
                        device_name=iface.description,
                    )
                return PolicyDecision(
                    action=ACTION_ALLOW,
                    reason=rule.reason or f"{iface.capability} allowed by global rule.",
                    rule_source="RULE_CAPABILITY",
                    capability=iface.capability,
                    instance_id=iface.instance_id,
                    fingerprint=iface.fingerprint,
                    device_name=iface.description,
                )

        # 7. Default protective rules (BadUSB / Storage / Composite Network)
        if settings.block_new_hid_by_default and iface.capability == CAP_HID and not is_trusted and not iface.is_baseline:
            return PolicyDecision(
                action=block_action,
                reason="Untrusted new HID/input device blocked by default (BadUSB keystroke defense).",
                rule_source="DEFAULT_NEW_HID",
                capability=iface.capability,
                instance_id=iface.instance_id,
                fingerprint=iface.fingerprint,
                device_name=iface.description,
            )

        if settings.block_new_storage_when_untrusted and iface.capability == CAP_STORAGE and not is_trusted and not iface.is_baseline:
            return PolicyDecision(
                action=block_action,
                reason="Untrusted USB Mass Storage blocked to prevent unauthorized data access/AutoRun.",
                rule_source="DEFAULT_UNTRUSTED_STORAGE",
                capability=iface.capability,
                instance_id=iface.instance_id,
                fingerprint=iface.fingerprint,
                device_name=iface.description,
            )

        if (
            settings.block_composite_network
            and iface.capability == CAP_NETWORK
            and (has_sibling_interfaces or bool(iface.interface_index))
            and not is_trusted
            and not iface.is_baseline
        ):
            return PolicyDecision(
                action=block_action,
                reason="Unexpected network interface on untrusted composite USB device blocked.",
                rule_source="DEFAULT_COMPOSITE_NETWORK",
                capability=iface.capability,
                instance_id=iface.instance_id,
                fingerprint=iface.fingerprint,
                device_name=iface.description,
            )

        return PolicyDecision(
            action=ACTION_ALLOW,
            reason="Allowed (trusted device or no blocking rule matched).",
            rule_source="DEFAULT_ALLOW",
            capability=iface.capability,
            instance_id=iface.instance_id,
            fingerprint=iface.fingerprint,
            device_name=iface.description,
        )
