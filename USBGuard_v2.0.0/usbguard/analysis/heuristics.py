"""Conservative descriptor-based USB heuristic review engine."""

from __future__ import annotations

from usbguard.core.fingerprinting import classify_serial_number, is_valid_vid_pid
from usbguard.core.models import (
    AnalysisResult,
    REVIEW_LEVEL_INFO,
    REVIEW_LEVEL_LOW,
    REVIEW_LEVEL_REVIEW,
    USBDevice,
)


SECURITY_DISCLAIMER = (
    "Heuristic descriptor check: USB Guard evaluates descriptor completeness, VID/PID validity, "
    "identifier consistency, and Trusted Devices membership. Standard HID devices are not flagged "
    "solely for being HID. Descriptor analysis cannot inspect device firmware, detect BadUSB "
    "microcontroller reprogramming, or prove that a device is safe or malicious."
)


class HeuristicAnalyzer:
    """Read-only, evidence-based USB descriptor analyzer.

    Classification levels match USBGuard v1.0.0:
      - INFO:   Trusted device with valid VID/PID and complete descriptors.
      - LOW:    Trusted device with limited or unavailable optional descriptors.
      - REVIEW: Untrusted device, missing/invalid VID or PID, or identifier change.
    """

    def analyze(
        self,
        device: USBDevice,
        is_trusted: bool,
        previous_record: USBDevice | None = None,
    ) -> AnalysisResult:
        reasons: list[str] = []
        recommendations: list[str] = []
        serial_kind = classify_serial_number(device.serial_number)
        valid_ids = is_valid_vid_pid(device.vid, device.pid)

        id_changed = False
        if previous_record is not None:
            if (
                previous_record.fingerprint
                and device.fingerprint
                and previous_record.fingerprint != device.fingerprint
            ):
                id_changed = True
                reasons.append(
                    "Device identity fingerprint changed for the same path "
                    f"(previous {previous_record.fingerprint[:8]}... -> {device.fingerprint[:8]}...)."
                )
            elif (
                previous_record.vid
                and previous_record.pid
                and (previous_record.vid != device.vid or previous_record.pid != device.pid)
            ):
                id_changed = True
                reasons.append(
                    "VID/PID changed on an existing instance path "
                    f"({previous_record.vid}:{previous_record.pid} -> {device.vid}:{device.pid})."
                )

        if not valid_ids:
            reasons.append("Vendor ID (VID) or Product ID (PID) is missing, zero, or malformed.")
            recommendations.append(
                "Inspect the physical device and Windows Device Manager hardware IDs before trusting."
            )

        if not is_trusted:
            reasons.append("Device is not present in the user's Trusted Devices list.")
            recommendations.append(
                "Confirm physical ownership of the connected device; if expected and verified, "
                "approve it in Trusted Devices with a clear label."
            )

        limited_info_notes: list[str] = []
        if not device.manufacturer or device.manufacturer.lower() in ("unavailable", "unknown"):
            limited_info_notes.append("Manufacturer descriptor is unavailable.")
        if serial_kind in ("Unavailable", "Instance / Port Identifier (non-hardware serial)", "Placeholder / Zero-filled"):
            limited_info_notes.append(f"Serial number status: {serial_kind}.")
        if not device.speed or device.speed.lower() == "unavailable":
            limited_info_notes.append("Link speed telemetry is unavailable from OS query.")

        if id_changed or not valid_ids or not is_trusted:
            level = REVIEW_LEVEL_REVIEW
            summary = reasons[0] if reasons else "Manual review required."
            if not recommendations:
                recommendations.append("Verify the physical peripheral and its descriptor fields.")
        elif limited_info_notes:
            level = REVIEW_LEVEL_LOW
            reasons.extend(limited_info_notes)
            summary = limited_info_notes[0]
            recommendations.append(
                "Trusted device recognized with limited optional descriptors; no action required unless unexpected."
            )
        else:
            level = REVIEW_LEVEL_INFO
            reasons.append("Trusted device with valid VID/PID and complete descriptors.")
            summary = "Trusted device with valid VID/PID and complete descriptors."
            recommendations.append("No action required.")

        return AnalysisResult(
            level=level,
            summary=summary,
            reasons=reasons,
            recommendations=recommendations,
            serial_classification=serial_kind,
            is_trusted=is_trusted,
        )
