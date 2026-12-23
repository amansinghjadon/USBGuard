"""Safe Windows PnP enforcer (`pnputil`) with AUDIT_ONLY dry-run and emergency unblock."""

from __future__ import annotations

import os
import platform
import re
import subprocess
import sys
from typing import Callable

from usbguard.core.logging_setup import get_logger
from usbguard.core.models import (
    ACTION_BLOCK,
    EVENT_UNBLOCKED,
    EnforcementAction,
    MODE_AUDIT,
    MODE_ENFORCE,
    PolicyDecision,
)
from usbguard.storage.policy_repo import PolicyRepository
from usbguard.storage.repositories import now_iso

logger = get_logger("policy.enforcer")

# Strict allowlist pattern for real Windows USB PnP instance IDs
_SAFE_PNP_ID_RE = re.compile(r"^USB\\[A-Za-z0-9_&\-\.:]+\\[A-Za-z0-9_&\-\.:]+$", re.IGNORECASE)


def is_admin() -> bool:
    """Return True when running with elevated/Administrator privileges."""
    if platform.system() == "Windows":
        try:
            import ctypes
            return bool(ctypes.windll.shell32.IsUserAnAdmin())  # type: ignore[attr-defined]
        except Exception:
            return False
    if hasattr(os, "geteuid"):
        try:
            return os.geteuid() == 0
        except Exception:
            return False
    return False


def is_safe_windows_instance_id(instance_id: str) -> bool:
    """Reject root hubs, wildcards, and malformed strings before calling pnputil."""
    s = (instance_id or "").strip()
    if not s or "ROOT_HUB" in s.upper():
        return False
    return bool(_SAFE_PNP_ID_RE.match(s))


CommandRunner = Callable[[list[str]], tuple[int, str]]


def _default_runner(cmd: list[str]) -> tuple[int, str]:
    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=10.0,
        shell=False,
        creationflags=creation_flags,
    )
    out = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
    return proc.returncode, out[:500]


class DeviceEnforcer:
    """Executes or simulates blocking/unblocking USB interfaces safely."""

    def __init__(
        self,
        policy_repo: PolicyRepository,
        runner: CommandRunner | None = None,
        admin_checker: Callable[[], bool] | None = None,
        is_windows_override: bool | None = None,
    ) -> None:
        self.policy_repo = policy_repo
        self._runner = runner or _default_runner
        self._admin_checker = admin_checker or is_admin
        self._is_windows = (
            is_windows_override if is_windows_override is not None else (platform.system() == "Windows")
        )

    def can_enforce_live(self) -> tuple[bool, str]:
        if not self._is_windows:
            return False, "Live pnputil enforcement is Windows-only; running in audit simulation."
        if not self._admin_checker():
            return False, "Administrator privileges required for live pnputil blocking."
        return True, "Ready for live Windows PnP enforcement."

    def apply_decision(self, decision: PolicyDecision, mode: str) -> EnforcementAction:
        ts = now_iso()
        if decision.action != ACTION_BLOCK:
            entry = EnforcementAction(
                timestamp=ts,
                mode=mode,
                action=decision.action,
                instance_id=decision.instance_id,
                fingerprint=decision.fingerprint,
                device_name=decision.device_name,
                capability=decision.capability,
                rule_source=decision.rule_source,
                reason=decision.reason,
                executed=False,
                success=True,
                detail="No OS command executed (audit/allow).",
            )
            entry.id = self.policy_repo.record_action(entry)
            return entry

        # Only reach here when mode == ENFORCE and action == BLOCK
        if mode != MODE_ENFORCE:
            entry = EnforcementAction(
                timestamp=ts,
                mode=MODE_AUDIT,
                action="WOULD_BLOCK",
                instance_id=decision.instance_id,
                fingerprint=decision.fingerprint,
                device_name=decision.device_name,
                capability=decision.capability,
                rule_source=decision.rule_source,
                reason=decision.reason,
                executed=False,
                success=True,
                detail="Audit mode active — no device disabled.",
            )
            entry.id = self.policy_repo.record_action(entry)
            return entry

        ok_env, env_msg = self.can_enforce_live()
        if not ok_env:
            entry = EnforcementAction(
                timestamp=ts,
                mode=mode,
                action="BLOCK_SKIPPED",
                instance_id=decision.instance_id,
                fingerprint=decision.fingerprint,
                device_name=decision.device_name,
                capability=decision.capability,
                rule_source=decision.rule_source,
                reason=decision.reason,
                executed=False,
                success=False,
                detail=env_msg,
            )
            entry.id = self.policy_repo.record_action(entry)
            return entry

        if not is_safe_windows_instance_id(decision.instance_id):
            entry = EnforcementAction(
                timestamp=ts,
                mode=mode,
                action="BLOCK_REJECTED",
                instance_id=decision.instance_id,
                fingerprint=decision.fingerprint,
                device_name=decision.device_name,
                capability=decision.capability,
                rule_source=decision.rule_source,
                reason=decision.reason,
                executed=False,
                success=False,
                detail="Rejected unsafe or root-hub instance ID.",
            )
            entry.id = self.policy_repo.record_action(entry)
            return entry

        cmd = ["pnputil", "/disable-device", decision.instance_id]
        try:
            rc, output = self._runner(cmd)
            success = rc == 0
            if success:
                self.policy_repo.set_interface_blocked(decision.instance_id, True)
            logger.warning("pnputil disable %s -> rc=%d", decision.instance_id, rc)
        except Exception as exc:
            success = False
            output = str(exc)
            logger.error("pnputil disable failed for %s: %s", decision.instance_id, exc)

        entry = EnforcementAction(
            timestamp=ts,
            mode=mode,
            action=ACTION_BLOCK,
            instance_id=decision.instance_id,
            fingerprint=decision.fingerprint,
            device_name=decision.device_name,
            capability=decision.capability,
            rule_source=decision.rule_source,
            reason=decision.reason,
            executed=True,
            success=success,
            detail=output,
        )
        entry.id = self.policy_repo.record_action(entry)
        return entry

    def unblock_interface(self, instance_id: str, reason: str = "Manual unblock by user.") -> EnforcementAction:
        iface = self.policy_repo.get_interface(instance_id)
        ts = now_iso()
        ok_env, env_msg = self.can_enforce_live()
        executed = False
        success = True
        detail = env_msg

        if ok_env and is_safe_windows_instance_id(instance_id):
            cmd = ["pnputil", "/enable-device", instance_id]
            try:
                rc, output = self._runner(cmd)
                executed = True
                success = rc == 0
                detail = output
            except Exception as exc:
                executed = True
                success = False
                detail = str(exc)
        elif not is_safe_windows_instance_id(instance_id):
            success = False
            detail = "Invalid instance ID; marked unblocked in DB only."

        if success or not executed:
            self.policy_repo.set_interface_blocked(instance_id, False)

        entry = EnforcementAction(
            timestamp=ts,
            mode=MODE_ENFORCE if executed else MODE_AUDIT,
            action=EVENT_UNBLOCKED,
            instance_id=instance_id,
            fingerprint=iface.fingerprint if iface else "",
            device_name=iface.description if iface else instance_id,
            capability=iface.capability if iface else "",
            rule_source="USER_UNBLOCK",
            reason=reason,
            executed=executed,
            success=success,
            detail=detail,
        )
        entry.id = self.policy_repo.record_action(entry)
        return entry

    def unblock_all(self) -> list[EnforcementAction]:
        """Emergency recovery: re-enable every interface blocked by USBGuard."""
        results: list[EnforcementAction] = []
        for iface in self.policy_repo.list_interfaces(blocked_only=True):
            results.append(
                self.unblock_interface(iface.instance_id, reason="Emergency Unblock All triggered.")
            )
        return results
