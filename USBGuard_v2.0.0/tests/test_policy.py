"""Unit tests for USBGuard v2.0.0 BadUSB, storage, capability, and screen-lock policies."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from usbguard.core.config import AppSettings
from usbguard.core.models import (
    ACTION_ALLOW,
    ACTION_BLOCK,
    ACTION_WOULD_BLOCK,
    CAP_HID,
    CAP_HUB,
    CAP_NETWORK,
    CAP_STORAGE,
    MODE_AUDIT,
    MODE_ENFORCE,
    PolicyRule,
    USBInterface,
)
from usbguard.policy.classifier import classify_capability, extract_interface_index
from usbguard.policy.engine import PolicyEngine
from usbguard.policy.enforcer import DeviceEnforcer, is_safe_windows_instance_id
from usbguard.policy.service import PolicyService
from usbguard.policy.session_lock import SessionLockMonitor
from usbguard.storage.database import Database
from usbguard.storage.policy_repo import PolicyRepository
from usbguard.storage.repositories import EventRepository, TrustedDeviceRepository


def _iface(
    cap: str,
    instance_id: str = r"USB\VID_1234&PID_5678&MI_00\6&1A2B3C&0&0000",
    fp: str = "aaaaaaaaaaaaaaaaaaaaaaaa",
    is_baseline: bool = False,
    mi: str = "MI_00",
    desc: str = "Test Interface",
) -> USBInterface:
    return USBInterface(
        instance_id=instance_id,
        parent_instance_key="bbbbbbbbbbbbbbbbbbbbbbbb",
        fingerprint=fp,
        vid="1234",
        pid="5678",
        capability=cap,
        pnp_class=cap,
        description=desc,
        interface_index=mi,
        is_baseline=is_baseline,
    )


class TestCapabilityClassifier(unittest.TestCase):
    def test_classifies_core_capabilities(self) -> None:
        self.assertEqual(classify_capability("HIDClass", "hidusb", "USB Input Device"), CAP_HID)
        self.assertEqual(classify_capability("DiskDrive", "usbstor", "USB Mass Storage"), CAP_STORAGE)
        self.assertEqual(classify_capability("Net", "usbrndis6", "USB RNDIS Adapter"), CAP_NETWORK)
        self.assertEqual(classify_capability("USB", "", "Generic USB Hub"), CAP_HUB)
        self.assertEqual(extract_interface_index(r"USB\VID_046D&PID_C52B&MI_01\7&1234"), "MI_01")


class TestPolicyEngine(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = PolicyEngine()

    def test_blocks_new_untrusted_hid_by_default_badusb(self) -> None:
        s = AppSettings(enforcement_mode=MODE_ENFORCE, block_new_hid_by_default=True)
        decision = self.engine.evaluate(
            _iface(CAP_HID), is_trusted=False, is_new_arrival=True,
            screen_locked=False, settings=s, rules=[],
        )
        self.assertEqual(decision.action, ACTION_BLOCK)
        self.assertEqual(decision.rule_source, "DEFAULT_NEW_HID")

    def test_audit_mode_returns_would_block(self) -> None:
        s = AppSettings(enforcement_mode=MODE_AUDIT, block_new_hid_by_default=True)
        decision = self.engine.evaluate(
            _iface(CAP_HID), is_trusted=False, is_new_arrival=True,
            screen_locked=False, settings=s, rules=[],
        )
        self.assertEqual(decision.action, ACTION_WOULD_BLOCK)

    def test_baseline_hid_safeguard_prevents_lockout(self) -> None:
        s = AppSettings(enforcement_mode=MODE_ENFORCE, protect_baseline_hid=True, lockdown_on_screen_lock=True)
        decision = self.engine.evaluate(
            _iface(CAP_HID, is_baseline=True), is_trusted=False, is_new_arrival=False,
            screen_locked=True, settings=s, rules=[],
        )
        self.assertEqual(decision.action, ACTION_ALLOW)
        self.assertEqual(decision.rule_source, "BASELINE_HID_SAFEGUARD")

    def test_lockdown_blocks_new_previously_trusted_device_while_locked(self) -> None:
        s = AppSettings(enforcement_mode=MODE_ENFORCE, lockdown_on_screen_lock=True)
        decision = self.engine.evaluate(
            _iface(CAP_STORAGE, is_baseline=False), is_trusted=True, is_new_arrival=True,
            screen_locked=True, settings=s, rules=[],
        )
        self.assertEqual(decision.action, ACTION_BLOCK)
        self.assertTrue(decision.is_lockdown)
        self.assertEqual(decision.rule_source, "LOCKDOWN")

    def test_per_interface_composite_control_allows_storage_blocks_hid_and_net(self) -> None:
        fp = "deadbeefdeadbeefdeadbeef"
        rules = [
            PolicyRule(target_type="DEVICE_CAPABILITY", fingerprint=fp, capability=CAP_STORAGE, action=ACTION_ALLOW),
            PolicyRule(target_type="DEVICE_CAPABILITY", fingerprint=fp, capability=CAP_HID, action=ACTION_BLOCK),
        ]
        s = AppSettings(enforcement_mode=MODE_ENFORCE, block_composite_network=True)

        d_storage = self.engine.evaluate(
            _iface(CAP_STORAGE, fp=fp, mi="MI_00"), is_trusted=False, is_new_arrival=True,
            screen_locked=False, settings=s, rules=rules, has_sibling_interfaces=True,
        )
        d_hid = self.engine.evaluate(
            _iface(CAP_HID, fp=fp, mi="MI_01"), is_trusted=True, is_new_arrival=True,
            screen_locked=False, settings=s, rules=rules, has_sibling_interfaces=True,
        )
        d_net = self.engine.evaluate(
            _iface(CAP_NETWORK, fp=fp, mi="MI_02"), is_trusted=False, is_new_arrival=True,
            screen_locked=False, settings=s, rules=rules, has_sibling_interfaces=True,
        )
        self.assertEqual(d_storage.action, ACTION_ALLOW)
        self.assertEqual(d_hid.action, ACTION_BLOCK)
        self.assertEqual(d_net.action, ACTION_BLOCK)


class TestEnforcerAndService(unittest.TestCase):
    def test_instance_id_validation_blocks_root_hubs_and_shell_chars(self) -> None:
        self.assertTrue(is_safe_windows_instance_id(r"USB\VID_046D&PID_C52B&MI_01\7&1A2B3C&0&0001"))
        self.assertFalse(is_safe_windows_instance_id(r"USB\ROOT_HUB30\4&1234"))
        self.assertFalse(is_safe_windows_instance_id(r"USB\VID_046D;calc.exe\1"))
        self.assertFalse(is_safe_windows_instance_id(""))

    def test_enforce_and_emergency_unblock_all(self) -> None:
        commands_run: list[list[str]] = []

        def fake_runner(cmd: list[str]) -> tuple[int, str]:
            commands_run.append(cmd)
            return 0, "OK"

        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "usb_guard.db")
            repo = PolicyRepository(db)
            trusted = TrustedDeviceRepository(db)
            events = EventRepository(db)
            enforcer = DeviceEnforcer(
                policy_repo=repo,
                runner=fake_runner,
                admin_checker=lambda: True,
                is_windows_override=True,
            )
            lm = SessionLockMonitor()
            lm.set_simulated_lock(True)

            bad_iface = _iface(CAP_HID, instance_id=r"USB\VID_1234&PID_5678\BAD01")
            repo.upsert_interface(bad_iface)

            engine = PolicyEngine()
            s = AppSettings(enforcement_mode=MODE_ENFORCE, lockdown_on_screen_lock=True)
            decision = engine.evaluate(
                bad_iface, is_trusted=True, is_new_arrival=True,
                screen_locked=lm.is_screen_locked(), settings=s, rules=[],
            )
            audit = enforcer.apply_decision(decision, mode=MODE_ENFORCE)
            self.assertTrue(audit.executed)
            self.assertTrue(audit.success)
            self.assertEqual(commands_run[0], ["pnputil", "/disable-device", r"USB\VID_1234&PID_5678\BAD01"])
            self.assertTrue(repo.get_interface(bad_iface.instance_id).is_blocked)  # type: ignore[union-attr]

            # Emergency unblock re-enables all blocked interfaces
            recovered = enforcer.unblock_all()
            self.assertEqual(len(recovered), 1)
            self.assertEqual(commands_run[1], ["pnputil", "/enable-device", r"USB\VID_1234&PID_5678\BAD01"])
            self.assertFalse(repo.get_interface(bad_iface.instance_id).is_blocked)  # type: ignore[union-attr]

            # Confirm audit log persists cleanly
            self.assertEqual(len(repo.list_actions()), 2)
            _ = PolicyService(repo, trusted, events, engine, enforcer, lm)
            db.close()


if __name__ == "__main__":
    unittest.main()
