# -*- coding: utf-8 -*-
"""Persistent configuration and Windows startup registry helpers."""

from __future__ import annotations

import json
import os
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any

APP_NAME = "Downloads Organizer"
APP_REG_NAME = "DownloadsOrganizer"
APP_VERSION = "2.0.0"
STARTUP_REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

DEFAULT_CATEGORIES: list[dict[str, Any]] = [
    {
        "id": "apps",
        "name": "Apps & Installers",
        "color": "#3B82F6",
        "extensions": [".exe", ".msi", ".msix", ".bat", ".cmd", ".ps1", ".apk", ".appx"],
        "enabled": True,
    },
    {
        "id": "images",
        "name": "Images",
        "color": "#10B981",
        "extensions": [
            ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg",
            ".ico", ".bmp", ".tiff", ".tif", ".avif", ".heic", ".psd", ".ai",
        ],
        "enabled": True,
    },
    {
        "id": "media",
        "name": "Videos & Media",
        "color": "#8B5CF6",
        "extensions": [
            ".mp4", ".mkv", ".mov", ".avi", ".wmv", ".flv", ".webm",
            ".mp3", ".wav", ".flac", ".aac", ".m4a", ".ogg", ".opus",
        ],
        "enabled": True,
    },
    {
        "id": "documents",
        "name": "Documents",
        "color": "#F59E0B",
        "extensions": [
            ".pdf", ".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt",
            ".txt", ".csv", ".md", ".epub", ".rtf", ".json", ".xml", ".yaml",
        ],
        "enabled": True,
    },
    {
        "id": "archives",
        "name": "Zips & Archives",
        "color": "#EC4899",
        "extensions": [
            ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz", ".iso",
            ".tgz", ".tar.gz", ".tar.bz2", ".tar.xz",
        ],
        "enabled": True,
    },
    {
        "id": "code",
        "name": "Code & Scripts",
        "color": "#06B6D4",
        "extensions": [
            ".py", ".rs", ".js", ".ts", ".html", ".css", ".sql", ".sh",
            ".c", ".cpp", ".go", ".java", ".cs", ".toml",
        ],
        "enabled": True,
    },
]

DEFAULT_IGNORED_EXTENSIONS = [
    ".crdownload", ".part", ".tmp", ".temp", ".opdownload",
    ".download", ".aria2", ".!ut", ".lnk",
]

DEFAULT_IGNORED_NAMES = ["desktop.ini", "thumbs.db", ".ds_store"]


def app_data_dir() -> Path:
    base = Path(os.environ.get("APPDATA", Path.home()))
    directory = base / "DownloadsOrganizerPy"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def config_file_path() -> Path:
    return app_data_dir() / "config.json"


def history_file_path() -> Path:
    return app_data_dir() / "history.json"


def get_startup_command(mode: str = "tray") -> str:
    """Return properly quoted command string with --background or --silent flag."""
    flag = "--silent" if mode == "silent" else "--background"
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" {flag}'

    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    runner = str(pythonw if pythonw.exists() else exe)
    entry = str(Path(sys.argv[0]).resolve())
    return f'"{runner}" "{entry}" {flag}'


def is_startup_enabled() -> bool:
    """Read actual Windows HKCU Run registry state."""
    if sys.platform != "win32":
        return False
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_REG_KEY, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, APP_REG_NAME)
            return True
    except OSError:
        return False


def set_startup_registry(enable: bool, mode: str = "tray") -> tuple[bool, str]:
    """Add or remove the properly quoted startup command in Windows Registry."""
    if sys.platform != "win32":
        return True, ""
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, STARTUP_REG_KEY, 0, winreg.KEY_SET_VALUE
        ) as key:
            if enable:
                winreg.SetValueEx(
                    key, APP_REG_NAME, 0, winreg.REG_SZ, get_startup_command(mode)
                )
            else:
                try:
                    winreg.DeleteValue(key, APP_REG_NAME)
                except FileNotFoundError:
                    pass
        return True, ""
    except OSError as exc:
        return False, f"Could not update Windows startup registry: {exc}"


class ConfigManager:
    """Manages atomic JSON persistence for application settings."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = self._defaults()
        self.load()

    @staticmethod
    def _defaults() -> dict[str, Any]:
        return {
            "target_folder": str(Path.home() / "Downloads"),
            "move_folders": False,
            "skip_hidden": True,
            "auto_watch": False,
            "watch_debounce_ms": 2500,
            "minimize_to_tray": True,
            "run_on_startup": False,
            "startup_mode": "tray",
            "theme": "light",
            "ignored_extensions": list(DEFAULT_IGNORED_EXTENSIONS),
            "ignored_names": list(DEFAULT_IGNORED_NAMES),
            "categories": deepcopy(DEFAULT_CATEGORIES),
        }

    def load(self) -> None:
        path = config_file_path()
        try:
            if path.exists():
                loaded = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self._data.update(loaded)
        except Exception:
            pass
        self._data["run_on_startup"] = is_startup_enabled()

    def save(self) -> None:
        path = config_file_path()
        tmp = path.with_suffix(".json.tmp")
        try:
            tmp.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
            os.replace(tmp, path)
        except OSError:
            pass

    def get(self, key: str, default: Any = None) -> Any:
        return self._data.get(key, default)

    def set(self, key: str, value: Any, persist: bool = True) -> None:
        self._data[key] = value
        if persist:
            self.save()

    def snapshot(self) -> dict[str, Any]:
        return deepcopy(self._data)
