"""USBGuard desktop application entry point."""

from __future__ import annotations

import sys

from usbguard.core.logging_setup import setup_logging
from usbguard.updater import check_for_updates

def main() -> int:
    setup_logging()
    from usbguard.ui.app import USBGuardApp

    app = USBGuardApp()
    app.after(1500, lambda: check_for_updates(app))
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
