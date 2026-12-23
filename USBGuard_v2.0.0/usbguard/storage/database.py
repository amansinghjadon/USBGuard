"""Thread-safe SQLite database manager compatible with USBGuard v1.0.0 `usb_guard.db`."""

from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from usbguard.core.logging_setup import get_logger

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS app_metadata (
    key TEXT PRIMARY KEY,
    value TEXT
);

CREATE TABLE IF NOT EXISTS devices (
    instance_key TEXT PRIMARY KEY,
    fingerprint TEXT NOT NULL,
    name TEXT,
    manufacturer TEXT,
    product TEXT,
    vid TEXT,
    pid TEXT,
    serial_number TEXT,
    device_class TEXT,
    device_path TEXT,
    bus_info TEXT,
    speed TEXT,
    platform TEXT,
    first_seen TEXT,
    last_seen TEXT,
    connected INTEGER NOT NULL DEFAULT 0,
    review_level TEXT,
    review_summary TEXT
);

CREATE TABLE IF NOT EXISTS connection_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    event_type TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    fingerprint TEXT,
    instance_key TEXT,
    device_name TEXT,
    manufacturer TEXT,
    product TEXT,
    vid TEXT,
    pid TEXT,
    serial_number TEXT,
    device_class TEXT,
    device_path TEXT,
    review_level TEXT,
    review_reason TEXT,
    details_json TEXT
);

CREATE TABLE IF NOT EXISTS trusted_devices (
    fingerprint TEXT PRIMARY KEY,
    custom_name TEXT,
    device_name TEXT,
    manufacturer TEXT,
    product TEXT,
    vid TEXT,
    pid TEXT,
    serial_number TEXT,
    device_class TEXT,
    added_at TEXT,
    notes TEXT
);

-- v2.0.0 Additive Policy & Enforcement Tables (never alters v1.0.0 tables)
CREATE TABLE IF NOT EXISTS usb_interfaces (
    instance_id TEXT PRIMARY KEY,
    parent_instance_key TEXT,
    fingerprint TEXT NOT NULL,
    vid TEXT,
    pid TEXT,
    capability TEXT NOT NULL,
    pnp_class TEXT,
    service TEXT,
    description TEXT,
    interface_index TEXT,
    is_baseline INTEGER NOT NULL DEFAULT 0,
    is_blocked INTEGER NOT NULL DEFAULT 0,
    last_seen TEXT
);

CREATE TABLE IF NOT EXISTS policy_rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    target_type TEXT NOT NULL,
    fingerprint TEXT,
    capability TEXT,
    action TEXT NOT NULL,
    reason TEXT,
    enabled INTEGER NOT NULL DEFAULT 1,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS enforcement_actions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    mode TEXT NOT NULL,
    action TEXT NOT NULL,
    instance_id TEXT,
    fingerprint TEXT,
    device_name TEXT,
    capability TEXT,
    rule_source TEXT,
    reason TEXT,
    executed INTEGER NOT NULL DEFAULT 0,
    success INTEGER NOT NULL DEFAULT 1,
    detail TEXT
);

CREATE INDEX IF NOT EXISTS idx_devices_fingerprint ON devices (fingerprint);
CREATE INDEX IF NOT EXISTS idx_devices_connected ON devices (connected);
CREATE INDEX IF NOT EXISTS idx_events_timestamp ON connection_events (timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_events_level ON connection_events (review_level);
CREATE INDEX IF NOT EXISTS idx_events_type ON connection_events (event_type);
CREATE INDEX IF NOT EXISTS idx_interfaces_fp ON usb_interfaces (fingerprint);
CREATE INDEX IF NOT EXISTS idx_interfaces_blocked ON usb_interfaces (is_blocked);
CREATE INDEX IF NOT EXISTS idx_rules_lookup ON policy_rules (target_type, fingerprint, capability);
CREATE INDEX IF NOT EXISTS idx_enforcement_ts ON enforcement_actions (id DESC);
"""

logger = get_logger("storage")


class Database:
    """SQLite connection manager preserving all 4 verified USBGuard tables."""

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self._lock = threading.RLock()
        self._conn: sqlite3.Connection | None = None
        self._metadata_value_col: str = "value"
        self.initialize()

    @property
    def metadata_value_column(self) -> str:
        return self._metadata_value_col

    def initialize(self) -> None:
        with self._lock:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            if self._conn is not None:
                self._conn.close()
            self._conn = sqlite3.connect(
                str(self.db_path),
                check_same_thread=False,
                timeout=15.0,
            )
            self._conn.row_factory = sqlite3.Row
            try:
                self._conn.execute("PRAGMA journal_mode=WAL;")
            except sqlite3.OperationalError:
                pass
            self._conn.execute("PRAGMA foreign_keys=ON;")
            self._conn.executescript(_SCHEMA_SQL)
            self._detect_metadata_value_column()
            self._conn.commit()
            logger.info("Initialized SQLite database at %s", self.db_path)

    def _detect_metadata_value_column(self) -> None:
        """Support existing v1.0.0 `app_metadata` even if column 2 has a different name."""
        assert self._conn is not None
        rows = self._conn.execute("PRAGMA table_info(app_metadata)").fetchall()
        cols = [str(r["name"]) for r in rows]
        for col in cols:
            if col != "key":
                self._metadata_value_col = col
                return
        self._metadata_value_col = "value"

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            if self._conn is None:
                self.initialize()
            assert self._conn is not None
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    def query(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with self._lock:
            if self._conn is None:
                self.initialize()
            assert self._conn is not None
            return self._conn.execute(sql, params).fetchall()

    def query_one(self, sql: str, params: tuple = ()) -> sqlite3.Row | None:
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.close()
                finally:
                    self._conn = None

    def table_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for table in ("app_metadata", "devices", "connection_events", "trusted_devices"):
            row = self.query_one(f"SELECT COUNT(*) AS cnt FROM {table}")
            counts[table] = int(row["cnt"]) if row else 0
        return counts
