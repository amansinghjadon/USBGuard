# USBGuard v2.0.0 — Windows ARM64 / x64 Continuation

Clean, modular Python 3.11+ continuation of **USB GUARD v1.0.0**, preserving its exact `cyber_navy` SOC identity, sidebar workflow, conservative read-only heuristic engine (`INFO` / `LOW` / `REVIEW`), cross-platform detector structure, and **100% backward-compatible SQLite schema** with `%LOCALAPPDATA%\USBGuard\usb_guard.db`.

## Key Features & Fixes Included (v2.0.0)
1. **BadUSB / HID Default-Block Policy** (`usbguard/policy/`): Flags and (in `ENFORCE` mode) disables untrusted newly plugged HID/input devices via Windows `pnputil` unless allowlisted, while protecting pre-existing baseline keyboards/mice from lockout.
2. **Unauthorized Storage & AutoRun Defense**: Blocks untrusted USB Mass Storage devices in `ENFORCE` mode and performs a read-only check of Windows `NoDriveTypeAutoRun` policy status without touching USB files.
3. **Per-Interface Composite Capability Control**: Classifies `HID`, `STORAGE`, `NETWORK`, `AUDIO`, `VIDEO`, and `HUB` interfaces (`MI_00`, `MI_01`, ...) and lets you allow one capability (e.g., `STORAGE`) while blocking another (`HID` / `NETWORK`) on the same physical plug.
4. **Automatic Screen-Lock Lockdown**: Detects Windows lock state (`Win+L`) via `ctypes` and blocks ANY newly plugged device while locked—even previously allowlisted ones—plus a safe **Simulate Screen Lock** test toggle inside **Policy & Control**.
5. **Safety First**: Defaults to **`AUDIT_ONLY`** dry-run mode (never disables hardware until you explicitly switch to `ENFORCE` as Administrator), validates PnP IDs strictly (rejecting root hubs), and provides **Emergency Unblock All**.
6. **All v1.1.0 Fixes Preserved**: Accurate Windows 11 detection (build `>= 22000`), responsive UI wrapping fixing clipping and the half-empty `USB Device Details` modal, `Device History` default `ALL` filter, and zero-dependency pure-Python PDF 1.4 + CSV exporters.

> **Honest Windows user-mode limitation:** `pnputil /disable-device` acts after Windows OS enumeration completes. Preventing instantaneous millisecond-zero BadUSB keystrokes requires a signed Windows KMDF/UMDF kernel filter driver or OS Device Installation Restrictions (Group Policy / Intune).

## Directory Structure
- `main.py` — Application entry point
- `usbguard/core/` — Models, atomic config, rotating logging, Windows 11 platform check, SHA-256 fingerprinting
- `usbguard/storage/` — Backward-compatible SQLite layer (original 4 tables + additive `usb_interfaces`, `policy_rules`, `enforcement_actions`)
- `usbguard/policy/` — Capability classifier, `PolicyEngine`, safe `pnputil` `DeviceEnforcer`, `SessionLockMonitor`, `AutoRunStatus`, `PolicyService`
- `usbguard/detection/` — Windows (`Win32_PnPEntity`), macOS (`system_profiler`), Linux (`sysfs`) detectors + background `MonitorEngine`
- `usbguard/analysis/` — Conservative heuristic engine + explicit user trust service
- `usbguard/reporting/` — 4-section report builder, CSV exporter, pure-Python PDF 1.4 exporter
- `usbguard/notifications/` — In-app notification queue + optional best-effort OS toast alerts
- `usbguard/ui/` — `cyber_navy` / `slate_dark` themes, responsive widgets, 8 views, 2 modals
- `tests/` — Automated unit test suite (`unittest`)

## Step-by-Step Windows Setup, Run & Test (ARM64 or x64)

### 1. Install Python 3.11+
Download the **Windows installer (ARM64)** for ARM64 VMs/PCs (or **64-bit x64** on Intel/AMD) from python.org.
During setup, check **"Add python.exe to PATH"** and keep **tcl/tk and IDLE** checked.

### 2. Verify Python & Run Unit Tests
Open PowerShell inside the `usbguard_app` folder:
```powershell
python --version
python -m unittest discover -s tests -v
```

### 3. Run USBGuard from Source
```powershell
python main.py
```
It will automatically detect and reuse your existing `%LOCALAPPDATA%\USBGuard\usb_guard.db` (make a backup copy first if testing against live data).

### 4. Package as a Windows Executable (`--onedir`)
```powershell
python -m pip install pyinstaller>=6.0
pyinstaller --clean USBGuard.spec
```
Output executable:
```text
dist\USBGuard\USBGuard.exe
dist\USBGuard\_internal\
```

## Manual Verification Checklist on Windows
1. Confirm **About USB Guard** reports `Windows 11 (ARM64)` (not `Windows 10`).
2. Resize the window down to ~960px wide and verify no buttons, KPI headers, or paragraphs clip.
3. Open **USB Device Details** and verify content spans the full modal width.
4. Click **Trust / Untrust** on one device → confirm `TRUSTED DEVICES` increments to `1`, level changes from `REVIEW` to `INFO`/`LOW`, and event appears in **Device History**.
5. Disconnect and reconnect a USB device (or virtual USB device in UTM) → confirm `CONNECTED` and `DISCONNECTED` events record cleanly.
6. Export both a **CSV** and a **PDF** from **Reports** and open both files to verify formatting.
7. Toggle **Stop Monitoring** / **Start Monitoring** and confirm clean pause/resume with zero UI freeze.
