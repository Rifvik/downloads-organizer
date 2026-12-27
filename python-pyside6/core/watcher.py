# -*- coding: utf-8 -*-
"""Optional real-time folder watcher using watchdog with debouncing."""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any, Callable

from .engine import execute_organize, validate_target_folder

try:
    from watchdog.events import FileSystemEventHandler
    from watchdog.observers import Observer

    WATCHDOG_AVAILABLE = True
except ImportError:
    WATCHDOG_AVAILABLE = False
    FileSystemEventHandler = object  # type: ignore
    Observer = None  # type: ignore


class _DebouncedHandler(FileSystemEventHandler):
    def __init__(self, on_dirty: Callable[[], None]) -> None:
        super().__init__()
        self._on_dirty = on_dirty

    def on_created(self, event: Any) -> None:
        self._on_dirty()

    def on_modified(self, event: Any) -> None:
        self._on_dirty()

    def on_moved(self, event: Any) -> None:
        self._on_dirty()


class FolderWatcher:
    """Watches a folder and auto-organizes files after filesystem activity settles."""

    def __init__(
        self,
        get_config: Callable[[], dict[str, Any]],
        on_session: Callable[[dict[str, Any]], None],
    ) -> None:
        self._get_config = get_config
        self._on_session = on_session
        self._observer: Any = None
        self._stop_event = threading.Event()
        self._dirty_at: float | None = None
        self._lock = threading.Lock()
        self._worker: threading.Thread | None = None
        self.active = False

    def start(self) -> tuple[bool, str]:
        if not WATCHDOG_AVAILABLE:
            return False, "Install 'watchdog' (pip install watchdog) to enable Auto-Watch."

        self.stop()
        cfg = self._get_config()
        target = cfg.get("target_folder", "")
        ok, err = validate_target_folder(target)
        if not ok:
            return False, err

        self._stop_event.clear()
        self._observer = Observer()
        self._observer.schedule(_DebouncedHandler(self._mark_dirty), str(Path(target)), recursive=False)
        self._observer.start()

        self._worker = threading.Thread(target=self._loop, daemon=True)
        self._worker.start()
        self.active = True
        return True, ""

    def _mark_dirty(self) -> None:
        with self._lock:
            self._dirty_at = time.monotonic()

    def _loop(self) -> None:
        while not self._stop_event.is_set():
            time.sleep(0.25)
            cfg = self._get_config()
            debounce_s = max(0.5, float(cfg.get("watch_debounce_ms", 2500)) / 1000.0)
            should_run = False
            with self._lock:
                if self._dirty_at is not None and (time.monotonic() - self._dirty_at) >= debounce_s:
                    self._dirty_at = None
                    should_run = True
            if should_run:
                try:
                    session = execute_organize(cfg, None, trigger="watcher")
                    if session.get("records"):
                        self._on_session(session)
                except Exception:
                    pass

    def stop(self) -> None:
        self._stop_event.set()
        if self._observer is not None:
            try:
                self._observer.stop()
                self._observer.join(timeout=2)
            except Exception:
                pass
            self._observer = None
        if self._worker is not None and self._worker.is_alive():
            self._worker.join(timeout=2)
        self._worker = None
        self.active = False
