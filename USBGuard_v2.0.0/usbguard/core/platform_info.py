"""Accurate OS & architecture detection (fixes Windows 11 reported as Windows 10)."""

from __future__ import annotations

import platform
import sys
from dataclasses import dataclass


@dataclass(frozen=True)
class HostPlatformInfo:
    os_family: str          # "Windows", "macOS", "Linux"
    display_name: str       # e.g. "Windows 11"
    architecture: str       # e.g. "ARM64", "x64"
    build_number: int | None
    python_version: str
    raw_release: str

    @property
    def telemetry_label(self) -> str:
        return f"{self.display_name} ({self.architecture})"


def _normalize_arch(machine: str) -> str:
    m = (machine or "").strip().lower()
    if m in ("arm64", "aarch64"):
        return "ARM64"
    if m in ("amd64", "x86_64", "x64"):
        return "x64"
    if m in ("i386", "i686", "x86"):
        return "x86"
    return machine.upper() if machine else "Unknown"


def _parse_windows_build(version_str: str) -> int | None:
    parts = (version_str or "").strip().split(".")
    if len(parts) >= 3:
        try:
            return int(parts[2])
        except ValueError:
            return None
    return None


def classify_windows_release(release: str, version_str: str, build_override: int | None = None) -> tuple[str, int | None]:
    """Return accurate Windows marketing version using build number.

    Python's `platform.release()` reports "10" on Windows 11 because Windows
    kept major version 10.0. Windows 11 begins at build 22000.
    """
    build = build_override if build_override is not None else _parse_windows_build(version_str)
    rel = (release or "").strip()
    if rel == "10" and build is not None and build >= 22000:
        return "Windows 11", build
    if rel:
        return f"Windows {rel}", build
    return "Windows", build


def get_host_platform_info() -> HostPlatformInfo:
    """Gather accurate host OS, build, architecture, and Python runtime info."""
    sys_name = platform.system()
    raw_release = platform.release()
    raw_version = platform.version()
    arch = _normalize_arch(platform.machine())
    py_ver = platform.python_version()

    if sys_name == "Windows":
        build_num: int | None = None
        if hasattr(sys, "getwindowsversion"):
            try:
                build_num = int(sys.getwindowsversion().build)  # type: ignore[attr-defined]
            except Exception:
                build_num = None
        display, build = classify_windows_release(raw_release, raw_version, build_override=build_num)
        return HostPlatformInfo(
            os_family="Windows",
            display_name=display,
            architecture=arch,
            build_number=build,
            python_version=py_ver,
            raw_release=raw_release,
        )

    if sys_name == "Darwin":
        mac_ver = platform.mac_ver()[0] or raw_release
        return HostPlatformInfo(
            os_family="macOS",
            display_name=f"macOS {mac_ver}".strip(),
            architecture=arch,
            build_number=None,
            python_version=py_ver,
            raw_release=mac_ver,
        )

    if sys_name == "Linux":
        distro = f"Linux {raw_release}".strip()
        try:
            with open("/etc/os-release", "r", encoding="utf-8") as fh:
                data = {}
                for line in fh:
                    if "=" in line:
                        k, v = line.strip().split("=", 1)
                        data[k] = v.strip().strip('"')
                if data.get("PRETTY_NAME"):
                    distro = data["PRETTY_NAME"]
        except OSError:
            pass
        return HostPlatformInfo(
            os_family="Linux",
            display_name=distro,
            architecture=arch,
            build_number=None,
            python_version=py_ver,
            raw_release=raw_release,
        )

    return HostPlatformInfo(
        os_family=sys_name or "Unknown",
        display_name=f"{sys_name} {raw_release}".strip() or "Unknown OS",
        architecture=arch,
        build_number=None,
        python_version=py_ver,
        raw_release=raw_release,
    )
