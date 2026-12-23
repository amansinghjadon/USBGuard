"""CRUD repositories for v2.0.0 interfaces, policy rules, and enforcement audit log."""

from __future__ import annotations

import sqlite3

from usbguard.core.models import EnforcementAction, PolicyRule, USBInterface
from usbguard.storage.database import Database
from usbguard.storage.repositories import now_iso


class PolicyRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    # --- USB Interfaces ---
    @staticmethod
    def _iface_from_row(row: sqlite3.Row) -> USBInterface:
        return USBInterface(
            instance_id=str(row["instance_id"]),
            parent_instance_key=str(row["parent_instance_key"] or ""),
            fingerprint=str(row["fingerprint"] or ""),
            vid=str(row["vid"] or ""),
            pid=str(row["pid"] or ""),
            capability=str(row["capability"] or "OTHER"),
            pnp_class=str(row["pnp_class"] or "Unknown"),
            service=str(row["service"] or ""),
            description=str(row["description"] or ""),
            interface_index=str(row["interface_index"] or ""),
            is_baseline=bool(row["is_baseline"]),
            is_blocked=bool(row["is_blocked"]),
            last_seen=str(row["last_seen"] or ""),
        )

    def upsert_interface(self, iface: USBInterface) -> None:
        ts = iface.last_seen or now_iso()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO usb_interfaces (
                    instance_id, parent_instance_key, fingerprint, vid, pid,
                    capability, pnp_class, service, description, interface_index,
                    is_baseline, is_blocked, last_seen
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(instance_id) DO UPDATE SET
                    parent_instance_key = excluded.parent_instance_key,
                    fingerprint = excluded.fingerprint,
                    vid = excluded.vid,
                    pid = excluded.pid,
                    capability = excluded.capability,
                    pnp_class = excluded.pnp_class,
                    service = excluded.service,
                    description = excluded.description,
                    interface_index = excluded.interface_index,
                    is_baseline = CASE WHEN usb_interfaces.is_baseline = 1 THEN 1 ELSE excluded.is_baseline END,
                    last_seen = excluded.last_seen
                """,
                (
                    iface.instance_id,
                    iface.parent_instance_key,
                    iface.fingerprint,
                    iface.vid,
                    iface.pid,
                    iface.capability,
                    iface.pnp_class,
                    iface.service,
                    iface.description,
                    iface.interface_index,
                    1 if iface.is_baseline else 0,
                    1 if iface.is_blocked else 0,
                    ts,
                ),
            )

    def set_interface_blocked(self, instance_id: str, blocked: bool) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE usb_interfaces SET is_blocked = ? WHERE instance_id = ?",
                (1 if blocked else 0, instance_id),
            )

    def get_interface(self, instance_id: str) -> USBInterface | None:
        row = self.db.query_one(
            "SELECT * FROM usb_interfaces WHERE instance_id = ?", (instance_id,)
        )
        return self._iface_from_row(row) if row else None

    def list_interfaces(self, blocked_only: bool = False) -> list[USBInterface]:
        where = "WHERE is_blocked = 1" if blocked_only else ""
        rows = self.db.query(
            f"SELECT * FROM usb_interfaces {where} ORDER BY is_blocked DESC, last_seen DESC, description"
        )
        return [self._iface_from_row(r) for r in rows]

    def baseline_instance_ids(self) -> set[str]:
        rows = self.db.query("SELECT instance_id FROM usb_interfaces WHERE is_baseline = 1")
        return {str(r["instance_id"]) for r in rows}

    # --- Policy Rules ---
    @staticmethod
    def _rule_from_row(row: sqlite3.Row) -> PolicyRule:
        return PolicyRule(
            id=int(row["id"]),
            target_type=str(row["target_type"]),
            fingerprint=str(row["fingerprint"] or ""),
            capability=str(row["capability"] or ""),
            action=str(row["action"]),
            reason=str(row["reason"] or ""),
            enabled=bool(row["enabled"]),
            created_at=str(row["created_at"] or ""),
        )

    def upsert_rule(self, rule: PolicyRule) -> int:
        ts = rule.created_at or now_iso()
        with self.db.transaction() as conn:
            existing = conn.execute(
                """
                SELECT id FROM policy_rules
                WHERE target_type = ? AND COALESCE(fingerprint, '') = ? AND COALESCE(capability, '') = ?
                """,
                (rule.target_type, rule.fingerprint, rule.capability),
            ).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE policy_rules SET action = ?, reason = ?, enabled = ?, created_at = ?
                    WHERE id = ?
                    """,
                    (rule.action, rule.reason, 1 if rule.enabled else 0, ts, int(existing["id"])),
                )
                return int(existing["id"])
            cur = conn.execute(
                """
                INSERT INTO policy_rules (target_type, fingerprint, capability, action, reason, enabled, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rule.target_type,
                    rule.fingerprint,
                    rule.capability,
                    rule.action,
                    rule.reason,
                    1 if rule.enabled else 0,
                    ts,
                ),
            )
            return int(cur.lastrowid or 0)

    def list_rules(self, enabled_only: bool = False) -> list[PolicyRule]:
        where = "WHERE enabled = 1" if enabled_only else ""
        rows = self.db.query(f"SELECT * FROM policy_rules {where} ORDER BY id DESC")
        return [self._rule_from_row(r) for r in rows]

    def delete_rule(self, rule_id: int) -> bool:
        with self.db.transaction() as conn:
            cur = conn.execute("DELETE FROM policy_rules WHERE id = ?", (rule_id,))
            return cur.rowcount > 0

    # --- Enforcement Audit Log ---
    @staticmethod
    def _action_from_row(row: sqlite3.Row) -> EnforcementAction:
        return EnforcementAction(
            id=int(row["id"]),
            timestamp=str(row["timestamp"]),
            mode=str(row["mode"]),
            action=str(row["action"]),
            instance_id=str(row["instance_id"] or ""),
            fingerprint=str(row["fingerprint"] or ""),
            device_name=str(row["device_name"] or ""),
            capability=str(row["capability"] or ""),
            rule_source=str(row["rule_source"] or ""),
            reason=str(row["reason"] or ""),
            executed=bool(row["executed"]),
            success=bool(row["success"]),
            detail=str(row["detail"] or ""),
        )

    def record_action(self, entry: EnforcementAction) -> int:
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO enforcement_actions (
                    timestamp, mode, action, instance_id, fingerprint, device_name,
                    capability, rule_source, reason, executed, success, detail
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry.timestamp or now_iso(),
                    entry.mode,
                    entry.action,
                    entry.instance_id,
                    entry.fingerprint,
                    entry.device_name,
                    entry.capability,
                    entry.rule_source,
                    entry.reason,
                    1 if entry.executed else 0,
                    1 if entry.success else 0,
                    entry.detail,
                ),
            )
            return int(cur.lastrowid or 0)

    def list_actions(self, limit: int = 200) -> list[EnforcementAction]:
        rows = self.db.query(
            "SELECT * FROM enforcement_actions ORDER BY id DESC LIMIT ?",
            (max(1, min(2000, int(limit))),),
        )
        return [self._action_from_row(r) for r in rows]
