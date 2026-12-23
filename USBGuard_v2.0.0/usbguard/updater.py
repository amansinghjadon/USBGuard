import os
import sys
import json
import zipfile
import tempfile
import subprocess
import urllib.request
from tkinter import messagebox

APP_VERSION = "2.0.0"
GITHUB_USER = "amansinghjadon"
REPO_NAME = "USBGuard_v2.0.0_source--1-"  # Agar repo ka naam change kiya ho to yahan update karein
API_URL = f"https://api.github.com/repos/{GITHUB_USER}/{REPO_NAME}/releases/latest"


def _parse_version(v: str) -> tuple:
    return tuple(int(x) for x in v.lstrip("vV").split(".") if x.isdigit())


def check_for_updates(root=None) -> None:
    if not getattr(sys, "frozen", False):
        return

    try:
        req = urllib.request.Request(API_URL, headers={"User-Agent": "USBGuard-Updater"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return

    latest_tag = data.get("tag_name", "")
    if not latest_tag or _parse_version(latest_tag) <= _parse_version(APP_VERSION):
        return

    zip_url = None
    for asset in data.get("assets", []):
        if asset.get("name", "").endswith(".zip"):
            zip_url = asset.get("browser_download_url")
            break

    if not zip_url:
        return

    ask = messagebox.askyesno(
        "Update Available",
        f"USBGuard ka naya version ({latest_tag}) available hai!\n"
        f"Current version: v{APP_VERSION}\n\n"
        "Kya aap abhi update karna chahte hain?",
        parent=root,
    )
    if not ask:
        return

    _download_and_apply_update(zip_url)


def _download_and_apply_update(zip_url: str) -> None:
    try:
        app_dir = os.path.dirname(sys.executable)
        exe_path = sys.executable
        tmp_dir = tempfile.mkdtemp(prefix="usbguard_upd_")
        zip_path = os.path.join(tmp_dir, "update.zip")

        urllib.request.urlretrieve(zip_url, zip_path)

        extract_dir = os.path.join(tmp_dir, "extracted")
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_dir)

        src_dir = extract_dir
        nested = os.path.join(extract_dir, "USBGuard")
        if os.path.isdir(nested):
            src_dir = nested

        bat_path = os.path.join(tmp_dir, "apply_update.bat")
        with open(bat_path, "w", encoding="utf-8") as f:
            f.write(
                f"""@echo off
timeout /t 2 /nobreak >nul
xcopy /E /Y /I "{src_dir}\\*" "{app_dir}\\"
start "" "{exe_path}"
rmdir /S /Q "{tmp_dir}"
"""
            )

        subprocess.Popen(["cmd", "/c", bat_path], creationflags=subprocess.CREATE_NO_WINDOW)
        sys.exit(0)
    except Exception as e:
        messagebox.showerror("Update Failed", f"Update download/install nahi ho paya:\n{e}")