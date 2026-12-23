"""In-app notification feed plus optional best-effort native OS toast alerts."""

from __future__ import annotations

import platform
import subprocess
import sys
import threading
from collections import deque
from typing import Callable

from usbguard.core.logging_setup import get_logger
from usbguard.core.models import NotificationItem

logger = get_logger("notifications")


def _send_native_toast(title: str, message: str) -> None:
    """Best-effort OS notification using built-in OS tools (no extra packages)."""
    system = platform.system()
    safe_title = (title or "USB Guard").replace("'", "''").replace("\n", " ")[:120]
    safe_msg = (message or "").replace("'", "''").replace("\n", " ")[:240]
    try:
        if system == "Windows":
            creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
            ps = (
                "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, "
                "ContentType = WindowsRuntime] | Out-Null; "
                "$tpl = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent("
                "[Windows.UI.Notifications.ToastTemplateType]::ToastText02); "
                "$txt = $tpl.GetElementsByTagName('text'); "
                f"$txt.Item(0).AppendChild($tpl.CreateTextNode('{safe_title}')) | Out-Null; "
                f"$txt.Item(1).AppendChild($tpl.CreateTextNode('{safe_msg}')) | Out-Null; "
                "$toast = [Windows.UI.Notifications.ToastNotification]::new($tpl); "
                "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('USB Guard').Show($toast)"
            )
            subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps],
                timeout=6,
                capture_output=True,
                shell=False,
                creationflags=creation_flags,
            )
        elif system == "Darwin":
            as_title = safe_title.replace("\\", "\\\\").replace('"', '\\"')
            as_msg = safe_msg.replace("\\", "\\\\").replace('"', '\\"')
            subprocess.run(
                ["osascript", "-e", f'display notification "{as_msg}" with title "{as_title}"'],
                timeout=4,
                capture_output=True,
                shell=False,
            )
        else:
            subprocess.run(
                ["notify-send", safe_title, safe_msg],
                timeout=4,
                capture_output=True,
                shell=False,
            )
    except Exception as exc:
        logger.debug("Best-effort OS notification unavailable: %s", exc)


class NotificationManager:
    """Stores recent in-app notifications and dispatches optional OS toasts."""

    def __init__(self, native_enabled_provider: Callable[[], bool], max_items: int = 100) -> None:
        self._native_enabled = native_enabled_provider
        self._items: deque[NotificationItem] = deque(maxlen=max_items)
        self._listeners: list[Callable[[NotificationItem], None]] = []

    def add_listener(self, callback: Callable[[NotificationItem], None]) -> None:
        self._listeners.append(callback)

    def push(self, item: NotificationItem) -> None:
        self._items.appendleft(item)
        for cb in list(self._listeners):
            try:
                cb(item)
            except Exception:
                logger.exception("Notification listener failed")
        if self._native_enabled():
            threading.Thread(
                target=_send_native_toast,
                args=(item.title, item.message),
                daemon=True,
            ).start()

    def recent(self, limit: int = 20) -> list[NotificationItem]:
        return list(self._items)[:limit]
