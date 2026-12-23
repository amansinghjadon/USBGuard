"""Unit tests for USBGuard v1.1.0 core, storage, detection, heuristics, and reporting."""

from __future__ import annotations

import json
import queue
import sqlite3
import tempfile
import unittest
from pathlib import Path

from usbguard.analysis.heuristics import HeuristicAnalyzer
from usbguard.analysis.trust import TrustService
from usbguard.core.config import AppSettings, ConfigManager
from usbguard.core.fingerprinting import (
    classify_serial_number,
    compute_fingerprint,
    compute_instance_key,
    is_valid_vid_pid,
)
from usbguard.core.models import (
    EVENT_CONNECTED,
    EVENT_DISCONNECTED,
    EVENT_IDENTIFIER_CHANGED,
    EVENT_TRUSTED,
    EVENT_UNTRUSTED,
    REVIEW_LEVEL_INFO,
    REVIEW_LEVEL_LOW,
    REVIEW_LEVEL_REVIEW,
    USBDevice,
)
from usbguard.core.platform_info import classify_windows_release
from usbguard.detection.base import USBDetector
from usbguard.detection.macos_detector import parse_macos_profiler_payload
from usbguard.detection.monitor import MonitorEngine
from usbguard.detection.windows_detector import parse_windows_pnp_payload
from usbguard.reporting.csv_exporter import export_report_csv
from usbguard.reporting.pdf_exporter import export_report_pdf
from usbguard.reporting.report_builder import build_report_text
from usbguard.storage.database import Database
from usbguard.storage.repositories import (
    DeviceRepository,
    EventRepository,
    MetadataRepository,
    TrustedDeviceRepository,
)


class FakeDetector(USBDetector):
    platform_label = "Windows"

    def __init__(self, batches: list[list[USBDevice]]) -> None:
        self._batches = list(batches)

    def scan(self) -> list[USBDevice]:
        if self._batches:
            return self._batches.pop(0)
        return []


def _sample_device(
    vid: str = "046D",
    pid: str = "C52B",
    serial: str = "SN12345678",
    name: str = "Logitech USB Receiver",
    manufacturer: str = "Logitech",
    path: str = r"USB\VID_046D&PID_C52B\SN12345678",
    device_class: str = "HIDClass",
    speed: str = "12 Mbps",
) -> USBDevice:
    fp = compute_fingerprint(vid, pid, serial, manufacturer, name, device_class)
    ik = compute_instance_key("Windows", vid, pid, path, serial, name)
    return USBDevice(
        instance_key=ik,
        fingerprint=fp,
        name=name,
        manufacturer=manufacturer,
        product=name,
        vid=vid,
        pid=pid,
        serial_number=serial,
        device_class=device_class,
        device_path=path,
        bus_info="Bus 1",
        speed=speed,
        platform="Windows",
    )


class TestPlatformAndFingerprinting(unittest.TestCase):
    def test_windows_11_detected_from_build(self) -> None:
        label, build = classify_windows_release("10", "10.0.22631")
        self.assertEqual(label, "Windows 11")
        self.assertEqual(build, 22631)

    def test_windows_10_preserved_for_older_build(self) -> None:
        label, build = classify_windows_release("10", "10.0.19045")
        self.assertEqual(label, "Windows 10")
        self.assertEqual(build, 19045)

    def test_serial_classification_distinguishes_vm_paths(self) -> None:
        self.assertEqual(classify_serial_number("SN12345678"), "Hardware Serial")
        self.assertIn("Instance", classify_serial_number("68284-0000:00:04.0"))
        self.assertIn("Instance", classify_serial_number("MSFT20314159-000"))
        self.assertIn("Instance", classify_serial_number("7&1A2B3C&0&2"))
        self.assertEqual(classify_serial_number(""), "Unavailable")

    def test_vid_pid_validation(self) -> None:
        self.assertTrue(is_valid_vid_pid("0409", "55AA"))
        self.assertFalse(is_valid_vid_pid("0000", "55AA"))
        self.assertFalse(is_valid_vid_pid("ZZZZ", "1234"))
        self.assertFalse(is_valid_vid_pid("", "1234"))

    def test_fingerprint_is_24_hex(self) -> None:
        fp = compute_fingerprint("0409", "55AA", "MSFT20314159", "Std", "Hub", "USB")
        self.assertEqual(len(fp), 24)
        int(fp, 16)


class TestParsers(unittest.TestCase):
    def test_windows_pnp_json_parser(self) -> None:
        payload = json.dumps(
            [
                {
                    "Name": "Generic USB Hub",
                    "Description": "Generic USB Hub",
                    "Manufacturer": "(Standard USB HUBs)",
                    "PNPClass": "USB",
                    "PNPDeviceID": r"USB\VID_0409&PID_55AA\MSFT20314159-0000:00:04.0-4",
                },
                {
                    "Name": "USB Input Device",
                    "Description": "USB Input Device",
                    "Manufacturer": "(Standard system devices)",
                    "PNPClass": "HIDClass",
                    "PNPDeviceID": r"USB\VID_0627&PID_0001\68284-0000:00:04.0",
                },
                {
                    "Name": "USB Root Hub",
                    "PNPDeviceID": r"USB\ROOT_HUB30\4&1234",
                },
            ]
        )
        devices = parse_windows_pnp_payload(payload)
        self.assertEqual(len(devices), 2)
        self.assertEqual(devices[0].vid, "0409")
        self.assertEqual(devices[0].pid, "55AA")
        self.assertEqual(devices[1].device_class, "HIDClass")

    def test_macos_profiler_json_parser(self) -> None:
        payload = json.dumps(
            {
                "SPUSBDataType": [
                    {
                        "_name": "USB31Bus",
                        "_items": [
                            {
                                "_name": "Flash Drive",
                                "vendor_id": "0x0781  (SanDisk Corp.)",
                                "product_id": "0x5581",
                                "serial_num": "AA01020304",
                                "manufacturer": "SanDisk",
                                "device_speed": "Up to 5 Gb/s",
                                "location_id": "0x00100000 / 1",
                            }
                        ],
                    }
                ]
            }
        )
        devices = parse_macos_profiler_payload(payload)
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0].vid, "0781")
        self.assertEqual(devices[0].pid, "5581")


class TestDatabaseAndHeuristics(unittest.TestCase):
    def test_opens_existing_v1_schema_with_alternate_metadata_col(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "usb_guard.db"
            # Simulate an existing v1.0.0 database where app_metadata column 2 is named 'val'
            raw = sqlite3.connect(str(db_path))
            raw.execute("CREATE TABLE app_metadata (key TEXT PRIMARY KEY, val TEXT)")
            raw.execute("INSERT INTO app_metadata (key, val) VALUES ('schema_version', '1')")
            raw.commit()
            raw.close()

            db = Database(db_path)
            self.assertEqual(db.metadata_value_column, "val")
            meta = MetadataRepository(db)
            self.assertEqual(meta.get("schema_version"), "1")
            meta.set("app_version", "1.1.0")
            self.assertEqual(meta.get("app_version"), "1.1.0")
            counts = db.table_counts()
            self.assertEqual(set(counts.keys()), {"app_metadata", "devices", "connection_events", "trusted_devices"})
            db.close()

    def test_heuristic_levels_and_trust_workflow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "usb_guard.db")
            devices = DeviceRepository(db)
            trusted = TrustedDeviceRepository(db)
            events = EventRepository(db)
            analyzer = HeuristicAnalyzer()
            trust_svc = TrustService(devices, trusted, events, analyzer)

            dev = _sample_device()
            untrusted_res = analyzer.analyze(dev, is_trusted=False)
            self.assertEqual(untrusted_res.level, REVIEW_LEVEL_REVIEW)

            dev.review_level = untrusted_res.level
            dev.review_summary = untrusted_res.summary
            devices.upsert(dev)

            # Trust device with complete descriptors -> INFO
            trust_svc.trust_device(dev, "My Receiver", "Desk keyboard")
            updated = devices.get_by_instance_key(dev.instance_key)
            assert updated is not None
            self.assertEqual(updated.review_level, REVIEW_LEVEL_INFO)
            self.assertEqual(events.list_filtered(event_type=EVENT_TRUSTED)[0].device_name, "My Receiver")

            # Trusted device with unavailable speed -> LOW
            limited = _sample_device(speed="Unavailable")
            limited_res = analyzer.analyze(limited, is_trusted=True)
            self.assertEqual(limited_res.level, REVIEW_LEVEL_LOW)

            # Remove trust -> back to REVIEW + event logged
            self.assertTrue(trust_svc.untrust_fingerprint(dev.fingerprint))
            reverted = devices.get_by_instance_key(dev.instance_key)
            assert reverted is not None
            self.assertEqual(reverted.review_level, REVIEW_LEVEL_REVIEW)
            self.assertEqual(len(events.list_filtered(event_type=EVENT_UNTRUSTED)), 1)
            db.close()


class TestMonitorAndReports(unittest.TestCase):
    def test_monitor_logs_connect_disconnect_and_id_change(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "usb_guard.db")
            devices = DeviceRepository(db)
            trusted = TrustedDeviceRepository(db)
            events = EventRepository(db)
            analyzer = HeuristicAnalyzer()
            settings = AppSettings(db_path=str(Path(tmp) / "usb_guard.db"))
            ui_q: queue.Queue = queue.Queue()

            d1 = _sample_device(name="Hub A", vid="0409", pid="55AA", path=r"USB\VID_0409&PID_55AA\HUBA")
            d2 = _sample_device(name="Flash B", vid="0781", pid="5581", path=r"USB\VID_0781&PID_5581\FLASHB")
            d1_mut = _sample_device(name="Hub A Spoof", vid="0409", pid="55AA", path=r"USB\VID_0409&PID_55AA\HUBA", manufacturer="Other")
            d1_mut.instance_key = d1.instance_key

            detector = FakeDetector([[d1], [d1, d2], [d1_mut]])
            engine = MonitorEngine(
                detector, devices, trusted, events, analyzer, lambda: settings, ui_q
            )

            # Baseline scan: persists d1 without startup event spam
            engine.perform_scan_cycle()
            self.assertEqual(len(devices.list_connected()), 1)
            self.assertEqual(events.count(), 0)

            # Scan 2: d2 connected
            engine.perform_scan_cycle()
            self.assertEqual(len(events.list_filtered(event_type=EVENT_CONNECTED)), 1)

            # Scan 3: d2 disconnected + d1 identifier changed
            engine.perform_scan_cycle()
            self.assertEqual(len(events.list_filtered(event_type=EVENT_DISCONNECTED)), 1)
            self.assertEqual(len(events.list_filtered(event_type=EVENT_IDENTIFIER_CHANGED)), 1)
            db.close()

    def test_report_csv_and_pdf_exports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dev = _sample_device()
            dev.review_level = REVIEW_LEVEL_REVIEW
            dev.review_summary = "Untrusted device."
            text = build_report_text([dev], [], [], total_event_count=0, scope="ALL")
            self.assertIn("1. CURRENT USB INVENTORY", text)
            self.assertIn("2. DEVICES REQUIRING REVIEW", text)
            self.assertIn("3. TRUSTED DEVICES", text)
            self.assertIn("4. RECENT CONNECTION HISTORY", text)

            csv_path = export_report_csv(
                Path(tmp) / "out.csv",
                devices=[dev],
                trusted=[],
                events=[],
                delimiter=";",
                include_headers=True,
                store_serial_numbers=False,
            )
            csv_content = csv_path.read_text(encoding="utf-8")
            self.assertIn(";", csv_content)
            self.assertNotIn("SN12345678", csv_content)  # privacy toggle honored

            pdf_path = export_report_pdf(Path(tmp) / "out.pdf", report_text=("\n".join([text] * 4)))
            pdf_bytes = pdf_path.read_bytes()
            self.assertTrue(pdf_bytes.startswith(b"%PDF-1.4"))
            self.assertIn(b"%%EOF", pdf_bytes)
            self.assertRegex(pdf_bytes, rb"/Count [2-9]\d*")
            self.assertIn(b"USB GUARD - Security & Inventory Report", pdf_bytes)

    def test_config_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mgr = ConfigManager(Path(tmp) / "settings.json")
            s = AppSettings(scan_interval=9999, theme="invalid", csv_delimiter=";")
            self.assertEqual(s.scan_interval, 3600)
            self.assertEqual(s.theme, "cyber_navy")
            mgr.save(s)
            loaded = mgr.load()
            self.assertEqual(loaded.csv_delimiter, ";")
            self.assertEqual(loaded.scan_interval, 3600)


if __name__ == "__main__":
    unittest.main()
