"""USBGuard desktop application entry point."""

from __future__ import annotations

import sys

from usbguard.core.logging_setup import setup_logging


def main() -> int:
    setup_logging()
    from usbguard.ui.app import USBGuardApp

    app = USBGuardApp()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
