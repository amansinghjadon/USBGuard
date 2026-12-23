"""CRUD repositories for USBGuard SQLite tables."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from typing import Any

from usbguard.core.models import (
    ConnectionEvent,
    REVIEW_LEVEL_INFO,
    REVIEW_LEVEL_LOW,
    REVIEW_LEVEL_REVIEW,
    TrustedDevice,
    USBDevice,
)
from usbguard.storage.database import Database


def now_iso() -> str:
    """Return local timezone-aware ISO-8601 timestamp matching v1.0.0 format."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _safe_serial(serial: str, store_serials: bool) -> str:
    return serial if store_serials else ""


class MetadataRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def get(self, key: str, default: str | None = None) -> str | None:
        val_col = self.db.metadata_value_column
        row = self.db.query_one(
            f'SELECT "{val_col}" AS v FROM app_metadata WHERE key = ?', (key,)
        )
        return str(row["v"]) if row and row["v"] is not None else default

    def set(self, key: str, value: str) -> None:
        val_col = self.db.metadata_value_column
        with self.db.transaction() as conn:
            conn.execute(
                f'INSERT INTO app_metadata (key, "{val_col}") VALUES (?, ?) '
                f'ON CONFLICT(key) DO UPDATE SET "{val_col}" = excluded."{val_col}"',
                (key, value),
            )

    def all(self) -> dict[str, str]:
        val_col = self.db.metadata_value_column
        rows = self.db.query(f'SELECT key, "{val_col}" AS v FROM app_metadata ORDER BY key')
        return {str(r["key"]): "" if r["v"] is None else str(r["v"]) for r in rows}


class DeviceRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    @staticmethod
    def _from_row(row: sqlite3.Row) -> USBDevice:
        return USBDevice(
            instance_key=str(row["instance_key"]),
            fingerprint=str(row["fingerprint"] or ""),
            name=str(row["name"] or "Unknown USB Device"),
            manufacturer=str(row["manufacturer"] or "Unavailable"),
            product=str(row["product"] or "Unavailable"),
            vid=str(row["vid"] or ""),
            pid=str(row["pid"] or ""),
            serial_number=str(row["serial_number"] or ""),
            device_class=str(row["device_class"] or "Unknown"),
            device_path=str(row["device_path"] or ""),
            bus_info=str(row["bus_info"] or "Unavailable"),
            speed=str(row["speed"] or "Unavailable"),
            platform=str(row["platform"] or "Unknown"),
            first_seen=str(row["first_seen"] or ""),
            last_seen=str(row["last_seen"] or ""),
            connected=bool(row["connected"]),
            review_level=str(row["review_level"] or REVIEW_LEVEL_REVIEW),
            review_summary=str(row["review_summary"] or ""),
        )

    def get_by_instance_key(self, instance_key: str) -> USBDevice | None:
        row = self.db.query_one(
            "SELECT * FROM devices WHERE instance_key = ?", (instance_key,)
        )
        return self._from_row(row) if row else None

    def get_by_fingerprint(self, fingerprint: str) -> list[USBDevice]:
        rows = self.db.query(
            "SELECT * FROM devices WHERE fingerprint = ? ORDER BY last_seen DESC",
            (fingerprint,),
        )
        return [self._from_row(r) for r in rows]

    def list_connected(self) -> list[USBDevice]:
        rows = self.db.query(
            "SELECT * FROM devices WHERE connected = 1 ORDER BY name COLLATE NOCASE, instance_key"
        )
        return [self._from_row(r) for r in rows]

    def list_all(self) -> list[USBDevice]:
        rows = self.db.query(
            "SELECT * FROM devices ORDER BY connected DESC, last_seen DESC"
        )
        return [self._from_row(r) for r in rows]

    def upsert(self, device: USBDevice, store_serials: bool = True) -> None:
        ts = now_iso()
        first_seen = device.first_seen or ts
        last_seen = device.last_seen or ts
        serial = _safe_serial(device.serial_number, store_serials)
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO devices (
                    instance_key, fingerprint, name, manufacturer, product,
                    vid, pid, serial_number, device_class, device_path,
                    bus_info, speed, platform, first_seen, last_seen,
                    connected, review_level, review_summary
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(instance_key) DO UPDATE SET
                    fingerprint = excluded.fingerprint,
                    name = excluded.name,
                    manufacturer = excluded.manufacturer,
                    product = excluded.product,
                    vid = excluded.vid,
                    pid = excluded.pid,
                    serial_number = CASE
                        WHEN ? THEN excluded.serial_number
                        ELSE devices.serial_number
                    END,
                    device_class = excluded.device_class,
                    device_path = excluded.device_path,
                    bus_info = excluded.bus_info,
                    speed = excluded.speed,
                    platform = excluded.platform,
                    last_seen = excluded.last_seen,
                    connected = excluded.connected,
                    review_level = excluded.review_level,
                    review_summary = excluded.review_summary
                """,
                (
                    device.instance_key,
                    device.fingerprint,
                    device.name,
                    device.manufacturer,
                    device.product,
                    device.vid,
                    device.pid,
                    serial,
                    device.device_class,
                    device.device_path,
                    device.bus_info,
                    device.speed,
                    device.platform,
                    first_seen,
                    last_seen,
                    1 if device.connected else 0,
                    device.review_level,
                    device.review_summary,
                    1 if store_serials else 0,
                ),
            )

    def mark_disconnected(self, instance_key: str, timestamp: str | None = None) -> None:
        ts = timestamp or now_iso()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE devices SET connected = 0, last_seen = ? WHERE instance_key = ?",
                (ts, instance_key),
            )

    def review_distribution(self, connected_only: bool = True) -> dict[str, int]:
        where = "WHERE connected = 1" if connected_only else ""
        rows = self.db.query(
            f"SELECT review_level, COUNT(*) AS cnt FROM devices {where} GROUP BY review_level"
        )
        dist = {REVIEW_LEVEL_REVIEW: 0, REVIEW_LEVEL_LOW: 0, REVIEW_LEVEL_INFO: 0}
        for r in rows:
            lvl = str(r["review_level"] or REVIEW_LEVEL_REVIEW).upper()
            dist[lvl] = dist.get(lvl, 0) + int(r["cnt"])
        return dist


class TrustedDeviceRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    @staticmethod
    def _from_row(row: sqlite3.Row) -> TrustedDevice:
        return TrustedDevice(
            fingerprint=str(row["fingerprint"]),
            custom_name=str(row["custom_name"] or row["device_name"] or "Trusted Device"),
            device_name=str(row["device_name"] or ""),
            manufacturer=str(row["manufacturer"] or "Unavailable"),
            product=str(row["product"] or "Unavailable"),
            vid=str(row["vid"] or ""),
            pid=str(row["pid"] or ""),
            serial_number=str(row["serial_number"] or ""),
            device_class=str(row["device_class"] or "Unknown"),
            added_at=str(row["added_at"] or ""),
            notes=str(row["notes"] or ""),
        )

    def list_all(self) -> list[TrustedDevice]:
        rows = self.db.query(
            "SELECT * FROM trusted_devices ORDER BY added_at DESC, custom_name COLLATE NOCASE"
        )
        return [self._from_row(r) for r in rows]

    def get(self, fingerprint: str) -> TrustedDevice | None:
        row = self.db.query_one(
            "SELECT * FROM trusted_devices WHERE fingerprint = ?", (fingerprint,)
        )
        return self._from_row(row) if row else None

    def is_trusted(self, fingerprint: str) -> bool:
        row = self.db.query_one(
            "SELECT 1 FROM trusted_devices WHERE fingerprint = ?", (fingerprint,)
        )
        return row is not None

    def trusted_fingerprints(self) -> set[str]:
        rows = self.db.query("SELECT fingerprint FROM trusted_devices")
        return {str(r["fingerprint"]) for r in rows}

    def upsert(self, record: TrustedDevice, store_serials: bool = True) -> None:
        serial = _safe_serial(record.serial_number, store_serials)
        added_at = record.added_at or now_iso()
        with self.db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO trusted_devices (
                    fingerprint, custom_name, device_name, manufacturer, product,
                    vid, pid, serial_number, device_class, added_at, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(fingerprint) DO UPDATE SET
                    custom_name = excluded.custom_name,
                    notes = excluded.notes
                """,
                (
                    record.fingerprint,
                    record.custom_name.strip() or record.device_name,
                    record.device_name,
                    record.manufacturer,
                    record.product,
                    record.vid,
                    record.pid,
                    serial,
                    record.device_class,
                    added_at,
                    record.notes.strip(),
                ),
            )

    def update_label_and_notes(self, fingerprint: str, custom_name: str, notes: str) -> None:
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE trusted_devices SET custom_name = ?, notes = ? WHERE fingerprint = ?",
                (custom_name.strip(), notes.strip(), fingerprint),
            )

    def remove(self, fingerprint: str) -> bool:
        with self.db.transaction() as conn:
            cur = conn.execute(
                "DELETE FROM trusted_devices WHERE fingerprint = ?", (fingerprint,)
            )
            return cur.rowcount > 0

    def count(self) -> int:
        row = self.db.query_one("SELECT COUNT(*) AS cnt FROM trusted_devices")
        return int(row["cnt"]) if row else 0


class EventRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    @staticmethod
    def _from_row(row: sqlite3.Row) -> ConnectionEvent:
        return ConnectionEvent(
            id=int(row["id"]),
            event_type=str(row["event_type"] or ""),
            timestamp=str(row["timestamp"] or ""),
            fingerprint=str(row["fingerprint"] or ""),
            instance_key=str(row["instance_key"] or ""),
            device_name=str(row["device_name"] or ""),
            manufacturer=str(row["manufacturer"] or "Unavailable"),
            product=str(row["product"] or "Unavailable"),
            vid=str(row["vid"] or ""),
            pid=str(row["pid"] or ""),
            serial_number=str(row["serial_number"] or ""),
            device_class=str(row["device_class"] or "Unknown"),
            device_path=str(row["device_path"] or ""),
            review_level=str(row["review_level"] or REVIEW_LEVEL_REVIEW),
            review_reason=str(row["review_reason"] or ""),
            details_json=str(row["details_json"] or "{}"),
        )

    def record(
        self,
        event: ConnectionEvent,
        store_serials: bool = True,
        extra_details: dict[str, Any] | None = None,
    ) -> int:
        serial = _safe_serial(event.serial_number, store_serials)
        details = event.details_json
        if extra_details is not None:
            details = json.dumps(extra_details, ensure_ascii=False)
        ts = event.timestamp or now_iso()
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO connection_events (
                    event_type, timestamp, fingerprint, instance_key,
                    device_name, manufacturer, product, vid, pid,
                    serial_number, device_class, device_path,
                    review_level, review_reason, details_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_type,
                    ts,
                    event.fingerprint,
                    event.instance_key,
                    event.device_name,
                    event.manufacturer,
                    event.product,
                    event.vid,
                    event.pid,
                    serial,
                    event.device_class,
                    event.device_path,
                    event.review_level,
                    event.review_reason,
                    details,
                ),
            )
            return int(cur.lastrowid or 0)

    def list_filtered(
        self,
        search: str = "",
        event_type: str = "ALL",
        level: str = "ALL",
        date_from: str = "",
        date_to: str = "",
        limit: int = 500,
    ) -> list[ConnectionEvent]:
        clauses: list[str] = []
        params: list[Any] = []

        if event_type and event_type.upper() != "ALL":
            clauses.append("event_type = ?")
            params.append(event_type.upper())

        if level and level.upper() != "ALL":
            clauses.append("review_level = ?")
            params.append(level.upper())

        if date_from.strip():
            clauses.append("timestamp >= ?")
            params.append(date_from.strip())

        if date_to.strip():
            d_to = date_to.strip()
            if len(d_to) == 10:
                d_to += "T23:59:59"
            clauses.append("timestamp <= ?")
            params.append(d_to)

        if search.strip():
            pattern = f"%{search.strip()}%"
            clauses.append(
                "(device_name LIKE ? OR manufacturer LIKE ? OR vid LIKE ? OR pid LIKE ? "
                "OR serial_number LIKE ? OR fingerprint LIKE ? OR review_reason LIKE ?)"
            )
            params.extend([pattern] * 7)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM connection_events {where} ORDER BY id DESC LIMIT ?"
        params.append(max(1, min(5000, int(limit))))
        rows = self.db.query(sql, tuple(params))
        return [self._from_row(r) for r in rows]

    def recent(self, limit: int = 25) -> list[ConnectionEvent]:
        return self.list_filtered(limit=limit)

    def count(self) -> int:
        row = self.db.query_one("SELECT COUNT(*) AS cnt FROM connection_events")
        return int(row["cnt"]) if row else 0
