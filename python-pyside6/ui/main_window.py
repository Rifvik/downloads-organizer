# -*- coding: utf-8 -*-
"""Modernized PySide6 MainWindow with Preview, Undo, Rules Editor, Watcher, and System Tray."""

from __future__ import annotations

import os
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QThread, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.config import (
    APP_NAME,
    APP_VERSION,
    DEFAULT_CATEGORIES,
    ConfigManager,
    set_startup_registry,
)
from core.engine import (
    ScanPreview,
    execute_organize,
    load_history,
    save_history,
    scan_preview,
    undo_session,
)
from core.watcher import FolderWatcher
from ui.widgets import THEMES, AnimatedToggle, CategorySummaryCard, NavButton, format_bytes


def open_in_explorer(path_str: str) -> None:
    p = Path(path_str)
    if not p.exists():
        return
    if sys.platform == "win32":
        if p.is_file():
            subprocess.Popen(["explorer", "/select,", str(p)])
        else:
            os.startfile(str(p))  # type: ignore[attr-defined]


class OrganizeWorker(QObject):
    progress = Signal(int, int, str)
    finished = Signal(dict)
    failed = Signal(str)

    def __init__(self, cfg: dict[str, Any], selected: set[str] | None) -> None:
        super().__init__()
        self._cfg = cfg
        self._selected = selected
        self._stop = False

    def stop(self) -> None:
        self._stop = True

    def run(self) -> None:
        try:
            session = execute_organize(
                self._cfg,
                self._selected,
                trigger="manual",
                on_progress=lambda cur, tot, name: self.progress.emit(cur, tot, name),
                should_stop=lambda: self._stop,
            )
            self.finished.emit(session)
        except Exception as exc:
            self.failed.emit(str(exc))


class CategoryDialog(QDialog):
    def __init__(self, parent=None, existing: dict[str, Any] | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Edit Category" if existing else "New Category")
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.name_edit = QLineEdit(existing["name"] if existing else "")
        self.color_edit = QLineEdit(existing.get("color", "#215E61") if existing else "#215E61")
        self.exts_edit = QLineEdit(
            ", ".join(existing.get("extensions", [])) if existing else ".stl, .obj"
        )
        form.addRow("Category Name:", self.name_edit)
        form.addRow("Hex Color:", self.color_edit)
        form.addRow("Extensions:", self.exts_edit)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def result_rule(self, existing: dict[str, Any] | None = None) -> dict[str, Any] | None:
        name = self.name_edit.text().strip()
        if not name:
            return None
        exts = [
            e if e.startswith(".") else f".{e}"
            for e in (s.strip().lower() for s in self.exts_edit.text().split(","))
            if e
        ]
        color = self.color_edit.text().strip() or "#215E61"
        return {
            "id": existing["id"] if existing else f"cat_{abs(hash(name))}",
            "name": name,
            "color": color,
            "extensions": exts,
            "enabled": existing.get("enabled", True) if existing else True,
        }


class MainWindow(QMainWindow):
    watcher_session_ready = Signal(dict)

    def __init__(self, config: ConfigManager, start_hidden: bool = False) -> None:
        super().__init__()
        self._config = config
        self._preview: ScanPreview | None = None
        self._selected_paths: set[str] = set()
        self._category_filter: str | None = None
        self._worker: OrganizeWorker | None = None
        self._thread: QThread | None = None
        self._is_running = False
        self._force_quit = False

        # Debounce timer for folder path typing (no disk write per keystroke)
        self._path_debounce = QTimer(self)
        self._path_debounce.setSingleShot(True)
        self._path_debounce.setInterval(550)
        self._path_debounce.timeout.connect(self._commit_folder_path)

        self._watcher = FolderWatcher(
            get_config=self._config.snapshot,
            on_session=lambda s: self.watcher_session_ready.emit(s),
        )
        self.watcher_session_ready.connect(self._on_watcher_session)

        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(940, 640)
        self.resize(1120, 740)
        self._app_icon = self._load_or_create_icon()
        self.setWindowIcon(self._app_icon)

        self._build_ui()
        self._build_tray()
        self._apply_theme(self._config.get("theme", "light"))
        self._sync_ui_from_config()
        self._refresh_scan()
        self._refresh_history()

        if self._config.get("auto_watch", False) or start_hidden:
            self._set_watcher_active(True, notify=False)

    def _load_or_create_icon(self) -> QIcon:
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
        for candidate in (base / "assets" / "icon.ico", base / "assets" / "icon.png"):
            if candidate.exists():
                return QIcon(str(candidate))

        px = QPixmap(64, 64)
        px.fill(Qt.GlobalColor.transparent)
        p = QPainter(px)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor("#215E61"))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(4, 4, 56, 56, 14, 14)
        p.setBrush(QColor("#FF9E20"))
        path = QPainterPath()
        path.moveTo(14, 26)
        path.lineTo(14, 48)
        path.lineTo(50, 48)
        path.lineTo(50, 30)
        path.lineTo(35, 30)
        path.lineTo(30, 26)
        path.closeSubpath()
        p.drawPath(path)
        p.setPen(QPen(QColor("#FFFFFF"), 3.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(32, 18, 32, 37)
        p.drawLine(25, 31, 32, 38)
        p.drawLine(39, 31, 32, 38)
        p.end()
        return QIcon(px)

    # ── UI Layout ─────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        outer.addWidget(self._build_sidebar())

        self._pages = QStackedWidget()
        self._pages.addWidget(self._build_dashboard_page())
        self._pages.addWidget(self._build_rules_page())
        self._pages.addWidget(self._build_history_page())
        self._pages.addWidget(self._build_settings_page())
        outer.addWidget(self._pages, 1)

    def _build_sidebar(self) -> QWidget:
        sb = QWidget()
        sb.setObjectName("Sidebar")
        sb.setFixedWidth(235)
        lay = QVBoxLayout(sb)
        lay.setContentsMargins(14, 20, 14, 16)
        lay.setSpacing(6)

        title = QLabel("Downloads\nOrganizer")
        title.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        title.setStyleSheet("color: #FFFFFF; background: transparent;")
        ver = QLabel(f"v{APP_VERSION} · Python")
        ver.setStyleSheet("color: #94A3B8; font-size: 11px; background: transparent;")
        lay.addWidget(title)
        lay.addWidget(ver)
        lay.addSpacing(14)

        self._nav_buttons: list[NavButton] = []
        for idx, name in enumerate(("Dashboard", "Rules & Categories", "History & Undo", "Settings")):
            btn = NavButton(name)
            btn.clicked.connect(lambda _=False, i=idx: self._switch_page(i))
            self._nav_buttons.append(btn)
            lay.addWidget(btn)
        self._nav_buttons[0].setChecked(True)

        lay.addStretch()

        # Sidebar Auto-Watch status card
        watch_card = QFrame()
        watch_card.setObjectName("SidebarWatchCard")
        wlay = QHBoxLayout(watch_card)
        wlay.setContentsMargins(12, 10, 12, 10)
        wcol = QVBoxLayout()
        wcol.setSpacing(2)
        wt = QLabel("Auto-Watch")
        wt.setStyleSheet("color: #F8FAFC; font-weight: 600; background: transparent;")
        self._sidebar_watch_lbl = QLabel("Paused")
        self._sidebar_watch_lbl.setStyleSheet("color: #94A3B8; font-size: 11px; background: transparent;")
        wcol.addWidget(wt)
        wcol.addWidget(self._sidebar_watch_lbl)

        self._sidebar_watch_toggle = AnimatedToggle()
        self._sidebar_watch_toggle.toggled.connect(lambda on: self._set_watcher_active(on))
        wlay.addLayout(wcol, 1)
        wlay.addWidget(self._sidebar_watch_toggle)
        lay.addWidget(watch_card)
        return sb

    def _build_dashboard_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(14)

        # Header
        hdr = QHBoxLayout()
        tcol = QVBoxLayout()
        h_title = QLabel("Dashboard")
        h_title.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
        h_sub = QLabel("Preview what will move before organizing — with full one-click undo")
        h_sub.setObjectName("MutedLabel")
        tcol.addWidget(h_title)
        tcol.addWidget(h_sub)
        hdr.addLayout(tcol)
        hdr.addStretch()

        self._refresh_btn = QPushButton("Rescan")
        self._refresh_btn.setObjectName("OutlineBtn")
        self._refresh_btn.clicked.connect(self._refresh_scan)

        self._undo_last_btn = QPushButton("Undo Last")
        self._undo_last_btn.setObjectName("SecondaryBtn")
        self._undo_last_btn.setEnabled(False)
        self._undo_last_btn.clicked.connect(self._undo_latest_session)

        self._organize_btn = QPushButton("Organize Now")
        self._organize_btn.setObjectName("PrimaryBtn")
        self._organize_btn.clicked.connect(self._start_organize)

        self._stop_btn = QPushButton("Stop")
        self._stop_btn.setObjectName("OutlineBtn")
        self._stop_btn.setVisible(False)
        self._stop_btn.clicked.connect(self._stop_organize)

        for b in (self._refresh_btn, self._undo_last_btn, self._organize_btn, self._stop_btn):
            b.setFixedHeight(38)
            hdr.addWidget(b)
        lay.addLayout(hdr)

        # Target Folder bar
        fcard = QFrame()
        fcard.setObjectName("Card")
        flay = QHBoxLayout(fcard)
        flay.setContentsMargins(16, 12, 16, 12)
        flay.setSpacing(10)

        flbl = QLabel("Target Folder")
        flbl.setObjectName("MutedLabel")
        self._folder_input = QLineEdit()
        self._folder_input.textEdited.connect(lambda _: self._path_debounce.start())

        browse_btn = QPushButton("Browse")
        browse_btn.setObjectName("OutlineBtn")
        browse_btn.setFixedHeight(36)
        browse_btn.clicked.connect(self._browse_folder)

        open_btn = QPushButton("Open")
        open_btn.setObjectName("OutlineBtn")
        open_btn.setFixedHeight(36)
        open_btn.clicked.connect(lambda: open_in_explorer(self._folder_input.text().strip()))

        flay.addWidget(flbl)
        flay.addWidget(self._folder_input, 1)
        flay.addWidget(browse_btn)
        flay.addWidget(open_btn)
        lay.addWidget(fcard)

        # Error banner + Progress bar
        self._error_banner = QLabel("")
        self._error_banner.setObjectName("ErrorBanner")
        self._error_banner.setVisible(False)
        lay.addWidget(self._error_banner)

        self._progress_bar = QProgressBar()
        self._progress_bar.setFixedHeight(8)
        self._progress_bar.setTextVisible(False)
        self._progress_bar.setVisible(False)
        lay.addWidget(self._progress_bar)

        # Category Breakdown Grid
        srow = QHBoxLayout()
        srow.addWidget(QLabel("Category Breakdown (click card to filter)"))
        srow.addStretch()
        self._summary_meta = QLabel("0 items")
        self._summary_meta.setObjectName("MutedLabel")
        srow.addWidget(self._summary_meta)
        lay.addLayout(srow)

        self._cat_grid_wrap = QWidget()
        self._cat_grid = QGridLayout(self._cat_grid_wrap)
        self._cat_grid.setContentsMargins(0, 0, 0, 0)
        self._cat_grid.setSpacing(10)
        lay.addWidget(self._cat_grid_wrap)

        # Preview Toolbar & Table
        tbar = QHBoxLayout()
        self._select_all_chk = QCheckBox("Dry-Run Preview")
        self._select_all_chk.setChecked(True)
        self._select_all_chk.stateChanged.connect(self._on_select_all_changed)

        self._filter_lbl = QLabel("")
        self._filter_lbl.setObjectName("MutedLabel")

        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("Filter files…")
        self._search_input.setFixedWidth(220)
        self._search_input.textChanged.connect(self._render_preview_table)

        tbar.addWidget(self._select_all_chk)
        tbar.addWidget(self._filter_lbl)
        tbar.addStretch()
        tbar.addWidget(self._search_input)
        lay.addLayout(tbar)

        self._table = QTableWidget(0, 4)
        self._table.setHorizontalHeaderLabels(["Move", "Item", "Size", "Destination"])
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self._table.verticalHeader().setVisible(False)
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        lay.addWidget(self._table, 1)

        self._status_lbl = QLabel("Ready")
        self._status_lbl.setObjectName("MutedLabel")
        lay.addWidget(self._status_lbl)
        return page

    def _build_rules_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(14)

        hdr = QHBoxLayout()
        title = QLabel("Rules & Categories")
        title.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
        hdr.addWidget(title)
        hdr.addStretch()

        reset_btn = QPushButton("Reset Defaults")
        reset_btn.setObjectName("OutlineBtn")
        reset_btn.clicked.connect(self._reset_rules)

        add_btn = QPushButton("+ New Category")
        add_btn.setObjectName("PrimaryBtn")
        add_btn.clicked.connect(self._add_category)

        hdr.addWidget(reset_btn)
        hdr.addWidget(add_btn)
        lay.addLayout(hdr)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._rules_container = QWidget()
        self._rules_layout = QVBoxLayout(self._rules_container)
        self._rules_layout.setSpacing(10)
        scroll.setWidget(self._rules_container)
        lay.addWidget(scroll, 1)

        # Extra rule toggles
        card = QFrame()
        card.setObjectName("Card")
        clay = QVBoxLayout(card)
        clay.setContentsMargins(16, 14, 16, 14)
        clay.setSpacing(10)

        r1 = QHBoxLayout()
        r1.addWidget(QLabel("Move non-category subfolders into Folders/"))
        r1.addStretch()
        self._move_folders_toggle = AnimatedToggle()
        self._move_folders_toggle.toggled.connect(self._on_move_folders_toggled)
        r1.addWidget(self._move_folders_toggle)

        r2 = QHBoxLayout()
        r2.addWidget(QLabel("Skip hidden & system files (desktop.ini, dotfiles)"))
        r2.addStretch()
        self._skip_hidden_toggle = AnimatedToggle()
        self._skip_hidden_toggle.toggled.connect(self._on_skip_hidden_toggled)
        r2.addWidget(self._skip_hidden_toggle)

        r3 = QHBoxLayout()
        r3.addWidget(QLabel("Ignored extensions:"))
        self._ignored_exts_input = QLineEdit()
        save_ign = QPushButton("Save")
        save_ign.setObjectName("OutlineBtn")
        save_ign.clicked.connect(self._save_ignored_exts)
        r3.addWidget(self._ignored_exts_input, 1)
        r3.addWidget(save_ign)

        clay.addLayout(r1)
        clay.addLayout(r2)
        clay.addLayout(r3)
        lay.addWidget(card)
        return page

    def _build_history_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(14)

        hdr = QHBoxLayout()
        title = QLabel("History & Undo")
        title.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
        hdr.addWidget(title)
        hdr.addStretch()

        clear_btn = QPushButton("Clear History")
        clear_btn.setObjectName("OutlineBtn")
        clear_btn.clicked.connect(self._clear_history)
        hdr.addWidget(clear_btn)
        lay.addLayout(hdr)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._history_container = QWidget()
        self._history_layout = QVBoxLayout(self._history_container)
        self._history_layout.setSpacing(10)
        scroll.setWidget(self._history_container)
        lay.addWidget(scroll, 1)
        return page

    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(14)

        title = QLabel("Settings")
        title.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold))
        lay.addWidget(title)

        card = QFrame()
        card.setObjectName("Card")
        clay = QVBoxLayout(card)
        clay.setContentsMargins(18, 16, 18, 16)
        clay.setSpacing(14)

        def add_toggle_row(label: str, desc: str) -> AnimatedToggle:
            row = QHBoxLayout()
            col = QVBoxLayout()
            l1 = QLabel(label)
            l1.setFont(QFont("Segoe UI", 10, QFont.Weight.DemiBold))
            l2 = QLabel(desc)
            l2.setObjectName("MutedLabel")
            col.addWidget(l1)
            col.addWidget(l2)
            t = AnimatedToggle()
            row.addLayout(col, 1)
            row.addWidget(t)
            clay.addLayout(row)
            return t

        self._set_watch_toggle = add_toggle_row(
            "Real-Time Auto-Watch",
            "Automatically organize new files once downloads complete (requires watchdog).",
        )
        self._set_watch_toggle.toggled.connect(lambda on: self._set_watcher_active(on))

        self._set_tray_toggle = add_toggle_row(
            "Minimize to System Tray on Close",
            "Keep the app running in the background when closing the window.",
        )
        self._set_tray_toggle.toggled.connect(lambda on: self._config.set("minimize_to_tray", on))

        self._set_startup_toggle = add_toggle_row(
            "Run on Windows Startup",
            "Registers a properly quoted command in HKCU\\...\\Run with startup flags.",
        )
        self._set_startup_toggle.toggled.connect(self._on_startup_toggled)

        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("Startup Mode:"))
        mode_row.addStretch()
        self._startup_mode_combo = QComboBox()
        self._startup_mode_combo.addItem("Start minimized in System Tray (--background)", "tray")
        self._startup_mode_combo.addItem("Organize once silently & exit (--silent)", "silent")
        self._startup_mode_combo.currentIndexChanged.connect(self._on_startup_mode_changed)
        mode_row.addWidget(self._startup_mode_combo)
        clay.addLayout(mode_row)

        theme_row = QHBoxLayout()
        theme_row.addWidget(QLabel("Theme:"))
        theme_row.addStretch()
        self._theme_combo = QComboBox()
        self._theme_combo.addItem("Light", "light")
        self._theme_combo.addItem("Dark", "dark")
        self._theme_combo.currentIndexChanged.connect(self._on_theme_changed)
        theme_row.addWidget(self._theme_combo)
        clay.addLayout(theme_row)

        lay.addWidget(card)
        lay.addStretch()
        return page

    def _build_tray(self) -> None:
        self._tray = QSystemTrayIcon(self._app_icon, self)
        menu = QMenu()
        show_act = QAction("Open Dashboard", self)
        show_act.triggered.connect(self._restore_from_tray)
        org_act = QAction("Organize Now", self)
        org_act.triggered.connect(self._start_organize)
        quit_act = QAction("Quit", self)
        quit_act.triggered.connect(self._quit_app)
        menu.addAction(show_act)
        menu.addAction(org_act)
        menu.addSeparator()
        menu.addAction(quit_act)
        self._tray.setContextMenu(menu)
        self._tray.activated.connect(
            lambda reason: self._restore_from_tray()
            if reason == QSystemTrayIcon.ActivationReason.Trigger
            else None
        )
        self._tray.show()

    def _restore_from_tray(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _quit_app(self) -> None:
        self._force_quit = True
        self._watcher.stop()
        self._tray.hide()
        QApplication.quit()

    # ── Theme & Styling ───────────────────────────────────────────────────────

    def _apply_theme(self, name: str) -> None:
        t = THEMES.get(name, THEMES["light"])
        self.setStyleSheet(f"""
            QMainWindow, QWidget {{
                background: {t['bg']};
                color: {t['text']};
                font-family: "Segoe UI", Arial, sans-serif;
            }}
            #Sidebar {{
                background: {t['sidebar']};
            }}
            #SidebarWatchCard {{
                background: {t['sidebar_hover']};
                border-radius: 10px;
                border: 1px solid rgba(255,255,255,0.08);
            }}
            #NavButton {{
                background: transparent;
                color: #CBD5E1;
                border: none;
                border-radius: 9px;
                text-align: left;
                padding: 0 12px;
                font-size: 13px;
                font-weight: 500;
            }}
            #NavButton:hover {{
                background: {t['sidebar_hover']};
                color: #FFFFFF;
            }}
            #NavButton:checked {{
                background: {t['teal']};
                color: #FFFFFF;
                font-weight: 600;
            }}
            #Card, #CategorySummaryCard {{
                background: {t['surface']};
                border: 1px solid {t['border']};
                border-radius: 12px;
            }}
            #CategorySummaryCard[selected="true"] {{
                border: 2px solid {t['teal']};
            }}
            #CardCount, #CardTitle {{
                background: transparent;
            }}
            #MutedLabel {{
                color: {t['muted']};
                background: transparent;
            }}
            #ErrorBanner {{
                background: rgba(239, 68, 68, 0.14);
                border: 1px solid {t['danger']};
                color: {t['danger']};
                padding: 10px 14px;
                border-radius: 9px;
                font-weight: 600;
            }}
            QLineEdit, QComboBox {{
                background: {t['surface_subtle']};
                border: 1px solid {t['border']};
                border-radius: 8px;
                padding: 6px 10px;
                color: {t['text']};
            }}
            QLineEdit:focus {{
                border-color: {t['teal']};
            }}
            #PrimaryBtn {{
                background: {t['accent']};
                color: #14181F;
                border: none;
                border-radius: 9px;
                padding: 0 16px;
                font-weight: 700;
            }}
            #PrimaryBtn:hover {{ background: {t['accent_hover']}; }}
            #PrimaryBtn:disabled {{ background: {t['border']}; color: {t['muted']}; }}
            #SecondaryBtn {{
                background: {t['teal']};
                color: #FFFFFF;
                border: none;
                border-radius: 9px;
                padding: 0 14px;
                font-weight: 600;
            }}
            #SecondaryBtn:hover {{ background: {t['teal_hover']}; }}
            #SecondaryBtn:disabled {{ background: {t['border']}; color: {t['muted']}; }}
            #OutlineBtn {{
                background: {t['surface']};
                color: {t['text']};
                border: 1px solid {t['border']};
                border-radius: 9px;
                padding: 0 14px;
                font-weight: 600;
            }}
            #OutlineBtn:hover {{ border-color: {t['teal']}; }}
            QTableWidget {{
                background: {t['surface']};
                border: 1px solid {t['border']};
                border-radius: 10px;
                gridline-color: {t['border']};
            }}
            QHeaderView::section {{
                background: {t['surface_subtle']};
                color: {t['muted']};
                border: none;
                padding: 8px;
                font-weight: 700;
            }}
            QProgressBar {{
                background: {t['border']};
                border: none;
                border-radius: 4px;
            }}
            QProgressBar::chunk {{
                background: {t['teal']};
                border-radius: 4px;
            }}
        """)

    # ── Sync & Navigation ─────────────────────────────────────────────────────

    def _switch_page(self, index: int) -> None:
        self._pages.setCurrentIndex(index)
        for i, btn in enumerate(self._nav_buttons):
            btn.setChecked(i == index)
        if index == 1:
            self._render_rules()
        elif index == 2:
            self._refresh_history()

    def _sync_ui_from_config(self) -> None:
        self._folder_input.setText(self._config.get("target_folder", ""))
        self._move_folders_toggle.setCheckedSilent(bool(self._config.get("move_folders", False)))
        self._skip_hidden_toggle.setCheckedSilent(bool(self._config.get("skip_hidden", True)))
        self._ignored_exts_input.setText(", ".join(self._config.get("ignored_extensions", [])))
        self._set_tray_toggle.setCheckedSilent(bool(self._config.get("minimize_to_tray", True)))
        self._set_startup_toggle.setCheckedSilent(bool(self._config.get("run_on_startup", False)))
        self._set_watch_toggle.setCheckedSilent(bool(self._config.get("auto_watch", False)))
        self._sidebar_watch_toggle.setCheckedSilent(bool(self._config.get("auto_watch", False)))

        mode = self._config.get("startup_mode", "tray")
        idx = self._startup_mode_combo.findData(mode)
        if idx >= 0:
            self._startup_mode_combo.blockSignals(True)
            self._startup_mode_combo.setCurrentIndex(idx)
            self._startup_mode_combo.blockSignals(False)

        theme = self._config.get("theme", "light")
        t_idx = self._theme_combo.findData(theme)
        if t_idx >= 0:
            self._theme_combo.blockSignals(True)
            self._theme_combo.setCurrentIndex(t_idx)
            self._theme_combo.blockSignals(False)

        self._render_rules()

    # ── Dashboard Scan / Organize ─────────────────────────────────────────────

    def _browse_folder(self) -> None:
        cur = self._folder_input.text().strip() or str(Path.home() / "Downloads")
        picked = QFileDialog.getExistingDirectory(self, "Select Target Folder", cur)
        if picked:
            self._folder_input.setText(picked)
            self._commit_folder_path()

    def _commit_folder_path(self) -> None:
        self._config.set("target_folder", self._folder_input.text().strip())
        self._refresh_scan()

    def _refresh_scan(self) -> None:
        try:
            self._preview = scan_preview(self._config.snapshot())
            self._selected_paths = {i.source_path for i in self._preview.items}
            self._error_banner.setVisible(False)
            self._render_category_cards()
            self._render_preview_table()
        except Exception as exc:
            self._preview = None
            self._selected_paths.clear()
            self._error_banner.setText(str(exc))
            self._error_banner.setVisible(True)
            self._table.setRowCount(0)
            self._organize_btn.setEnabled(False)

    def _render_category_cards(self) -> None:
        while self._cat_grid.count():
            item = self._cat_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not self._preview:
            return

        self._summary_meta.setText(
            f"{len(self._preview.items)} item(s) · {format_bytes(self._preview.total_bytes)}"
            + (f" · {len(self._preview.skipped)} skipped" if self._preview.skipped else "")
        )

        cols = 4
        for idx, cat in enumerate(self._preview.categories):
            card = CategorySummaryCard(
                cat.name,
                cat.color,
                cat.count,
                cat.total_bytes,
                selected=(self._category_filter == cat.name),
            )
            card.clicked.connect(self._toggle_category_filter)
            self._cat_grid.addWidget(card, idx // cols, idx % cols)

    def _toggle_category_filter(self, cat_name: str) -> None:
        self._category_filter = None if self._category_filter == cat_name else cat_name
        self._render_category_cards()
        self._render_preview_table()

    def _render_preview_table(self) -> None:
        self._table.setRowCount(0)
        if not self._preview:
            return

        query = self._search_input.text().strip().lower()
        filtered = [
            item
            for item in self._preview.items
            if (not self._category_filter or item.category == self._category_filter)
            and (not query or query in item.name.lower() or query in item.category.lower())
        ]
        self._filter_lbl.setText(f"(Filtered: {self._category_filter})" if self._category_filter else "")

        self._table.setRowCount(len(filtered))
        for row, item in enumerate(filtered):
            chk = QCheckBox()
            chk.setChecked(item.source_path in self._selected_paths)
            chk.stateChanged.connect(
                lambda state, p=item.source_path: self._toggle_row_selection(p, bool(state))
            )
            chk_wrap = QWidget()
            c_lay = QHBoxLayout(chk_wrap)
            c_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
            c_lay.setContentsMargins(0, 0, 0, 0)
            c_lay.addWidget(chk)

            self._table.setCellWidget(row, 0, chk_wrap)
            self._table.setItem(row, 1, QTableWidgetItem(item.name))
            self._table.setItem(row, 2, QTableWidgetItem("Folder" if item.is_dir else format_bytes(item.size_bytes)))
            self._table.setItem(row, 3, QTableWidgetItem(f"{item.category}/"))

        self._update_organize_button()

    def _toggle_row_selection(self, path: str, checked: bool) -> None:
        if checked:
            self._selected_paths.add(path)
        else:
            self._selected_paths.discard(path)
        self._update_organize_button()

    def _on_select_all_changed(self, state: int) -> None:
        if not self._preview:
            return
        if state:
            self._selected_paths = {i.source_path for i in self._preview.items}
        else:
            self._selected_paths.clear()
        self._render_preview_table()

    def _update_organize_button(self) -> None:
        n = len(self._selected_paths)
        self._organize_btn.setEnabled((not self._is_running) and n > 0)
        self._organize_btn.setText(f"Organize ({n})" if n > 0 else "Organize Now")

    def _start_organize(self) -> None:
        if self._is_running or not self._selected_paths:
            return

        self._is_running = True
        self._organize_btn.setEnabled(False)
        self._stop_btn.setVisible(True)
        self._progress_bar.setRange(0, len(self._selected_paths))
        self._progress_bar.setValue(0)
        self._progress_bar.setVisible(True)

        self._worker = OrganizeWorker(self._config.snapshot(), set(self._selected_paths))
        self._thread = QThread()
        self._worker.moveToThread(self._thread)

        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_organize_progress)
        self._worker.finished.connect(self._on_organize_finished)
        self._worker.failed.connect(self._on_organize_failed)
        # Safe Qt thread lifecycle cleanup
        self._worker.finished.connect(self._thread.quit)
        self._worker.failed.connect(self._thread.quit)
        self._thread.finished.connect(self._worker.deleteLater)
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.finished.connect(self._clear_thread_refs)
        self._thread.start()

    def _clear_thread_refs(self) -> None:
        self._worker = None
        self._thread = None

    def _stop_organize(self) -> None:
        if self._worker:
            self._worker.stop()

    def _on_organize_progress(self, current: int, total: int, name: str) -> None:
        self._progress_bar.setRange(0, max(1, total))
        self._progress_bar.setValue(current)
        self._status_lbl.setText(f"Moving ({current}/{total}): {name}")

    def _on_organize_finished(self, session: dict[str, Any]) -> None:
        self._is_running = False
        self._stop_btn.setVisible(False)
        self._progress_bar.setVisible(False)
        moved = len(session.get("records", []))
        skipped = len(session.get("skipped", []))
        self._status_lbl.setText(f"Done: moved {moved} item(s), skipped {skipped}.")
        self._refresh_history()
        self._refresh_scan()

    def _on_organize_failed(self, err: str) -> None:
        self._is_running = False
        self._stop_btn.setVisible(False)
        self._progress_bar.setVisible(False)
        self._status_lbl.setText(f"Error: {err}")
        QMessageBox.warning(self, APP_NAME, err)

    # ── Rules Editor ──────────────────────────────────────────────────────────

    def _render_rules(self) -> None:
        while self._rules_layout.count():
            item = self._rules_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        for cat in self._config.get("categories", []):
            card = QFrame()
            card.setObjectName("Card")
            row = QHBoxLayout(card)
            row.setContentsMargins(14, 10, 14, 10)

            dot = QFrame()
            dot.setFixedSize(12, 12)
            dot.setStyleSheet(f"background: {cat.get('color', '#215E61')}; border-radius: 6px;")

            col = QVBoxLayout()
            name_lbl = QLabel(cat["name"])
            name_lbl.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
            ext_lbl = QLabel(", ".join(cat.get("extensions", [])))
            ext_lbl.setObjectName("MutedLabel")
            ext_lbl.setWordWrap(True)
            col.addWidget(name_lbl)
            col.addWidget(ext_lbl)

            toggle = AnimatedToggle()
            toggle.setCheckedSilent(bool(cat.get("enabled", True)))
            toggle.toggled.connect(lambda on, cid=cat["id"]: self._toggle_category_rule(cid, on))

            edit_btn = QPushButton("Edit")
            edit_btn.setObjectName("OutlineBtn")
            edit_btn.clicked.connect(lambda _=False, c=cat: self._edit_category(c))

            del_btn = QPushButton("Delete")
            del_btn.setObjectName("OutlineBtn")
            del_btn.clicked.connect(lambda _=False, cid=cat["id"]: self._delete_category(cid))

            row.addWidget(dot)
            row.addLayout(col, 1)
            row.addWidget(toggle)
            row.addWidget(edit_btn)
            row.addWidget(del_btn)
            self._rules_layout.addWidget(card)
        self._rules_layout.addStretch()

    def _toggle_category_rule(self, cat_id: str, enabled: bool) -> None:
        cats = deepcopy(self._config.get("categories", []))
        for c in cats:
            if c["id"] == cat_id:
                c["enabled"] = enabled
        self._config.set("categories", cats)
        self._refresh_scan()

    def _add_category(self) -> None:
        dlg = CategoryDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            rule = dlg.result_rule()
            if rule:
                cats = deepcopy(self._config.get("categories", []))
                cats.append(rule)
                self._config.set("categories", cats)
                self._render_rules()
                self._refresh_scan()

    def _edit_category(self, cat: dict[str, Any]) -> None:
        dlg = CategoryDialog(self, existing=cat)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            rule = dlg.result_rule(existing=cat)
            if rule:
                cats = [rule if c["id"] == cat["id"] else c for c in self._config.get("categories", [])]
                self._config.set("categories", cats)
                self._render_rules()
                self._refresh_scan()

    def _delete_category(self, cat_id: str) -> None:
        cats = [c for c in self._config.get("categories", []) if c["id"] != cat_id]
        self._config.set("categories", cats)
        self._render_rules()
        self._refresh_scan()

    def _reset_rules(self) -> None:
        self._config.set("categories", deepcopy(DEFAULT_CATEGORIES))
        self._render_rules()
        self._refresh_scan()

    def _on_move_folders_toggled(self, on: bool) -> None:
        self._config.set("move_folders", on)
        self._refresh_scan()

    def _on_skip_hidden_toggled(self, on: bool) -> None:
        self._config.set("skip_hidden", on)
        self._refresh_scan()

    def _save_ignored_exts(self) -> None:
        exts = [
            e if e.startswith(".") else f".{e}"
            for e in (s.strip().lower() for s in self._ignored_exts_input.text().split(","))
            if e
        ]
        self._config.set("ignored_extensions", exts)
        self._refresh_scan()

    # ── History & Undo ────────────────────────────────────────────────────────

    def _refresh_history(self) -> None:
        sessions = load_history()
        last_undoable = next((s for s in sessions if not s.get("undone") and s.get("records")), None)
        self._undo_last_btn.setEnabled(last_undoable is not None)
        self._undo_last_btn.setProperty("session_id", last_undoable["id"] if last_undoable else "")

        while self._history_layout.count():
            item = self._history_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not sessions:
            lbl = QLabel("No history sessions yet.")
            lbl.setObjectName("MutedLabel")
            self._history_layout.addWidget(lbl)
            self._history_layout.addStretch()
            return

        for s in sessions:
            card = QFrame()
            card.setObjectName("Card")
            clay = QVBoxLayout(card)
            clay.setContentsMargins(14, 12, 14, 12)
            top = QHBoxLayout()
            header = QLabel(
                f"{s['timestamp'][:19].replace('T', ' ')} UTC  ·  [{s.get('trigger', 'manual')}]  ·  {len(s.get('records', []))} moved"
                + ("  (Undone)" if s.get("undone") else "")
            )
            header.setFont(QFont("Segoe UI", 10, QFont.Weight.DemiBold))
            top.addWidget(header)
            top.addStretch()
            if not s.get("undone") and s.get("records"):
                ubtn = QPushButton("Undo Session")
                ubtn.setObjectName("OutlineBtn")
                ubtn.clicked.connect(lambda _=False, sid=s["id"]: self._undo_by_id(sid))
                top.addWidget(ubtn)
            clay.addLayout(top)

            sample = ", ".join(r["name"] for r in s.get("records", [])[:6])
            if len(s.get("records", [])) > 6:
                sample += f" (+{len(s['records']) - 6} more)"
            sub = QLabel(sample)
            sub.setObjectName("MutedLabel")
            sub.setWordWrap(True)
            clay.addWidget(sub)
            self._history_layout.addWidget(card)
        self._history_layout.addStretch()

    def _undo_latest_session(self) -> None:
        sid = self._undo_last_btn.property("session_id")
        if sid:
            self._undo_by_id(sid)

    def _undo_by_id(self, session_id: str) -> None:
        try:
            res = undo_session(session_id)
            self._status_lbl.setText(f"Restored {res['restored']} item(s) to original paths.")
            self._refresh_history()
            self._refresh_scan()
        except Exception as exc:
            QMessageBox.warning(self, APP_NAME, str(exc))

    def _clear_history(self) -> None:
        save_history([])
        self._refresh_history()

    # ── Settings & Watcher ────────────────────────────────────────────────────

    def _set_watcher_active(self, enable: bool, notify: bool = True) -> None:
        if enable:
            ok, err = self._watcher.start()
            if not ok:
                self._sidebar_watch_toggle.setCheckedSilent(False)
                self._set_watch_toggle.setCheckedSilent(False)
                self._sidebar_watch_lbl.setText("Unavailable")
                if notify:
                    QMessageBox.warning(self, APP_NAME, err)
                return
            self._config.set("auto_watch", True)
            self._sidebar_watch_toggle.setCheckedSilent(True)
            self._set_watch_toggle.setCheckedSilent(True)
            self._sidebar_watch_lbl.setText("Watching live")
        else:
            self._watcher.stop()
            self._config.set("auto_watch", False)
            self._sidebar_watch_toggle.setCheckedSilent(False)
            self._set_watch_toggle.setCheckedSilent(False)
            self._sidebar_watch_lbl.setText("Paused")

    def _on_watcher_session(self, session: dict[str, Any]) -> None:
        n = len(session.get("records", []))
        self._status_lbl.setText(f"Auto-Watch organized {n} new item(s).")
        self._refresh_history()
        self._refresh_scan()

    def _on_startup_toggled(self, enabled: bool) -> None:
        mode = self._config.get("startup_mode", "tray")
        ok, err = set_startup_registry(enabled, mode)
        if not ok:
            self._set_startup_toggle.setCheckedSilent(not enabled)
            QMessageBox.warning(self, APP_NAME, err)
            return
        self._config.set("run_on_startup", enabled)

    def _on_startup_mode_changed(self) -> None:
        mode = self._startup_mode_combo.currentData()
        self._config.set("startup_mode", mode)
        if self._config.get("run_on_startup", False):
            set_startup_registry(True, mode)

    def _on_theme_changed(self) -> None:
        theme = self._theme_combo.currentData()
        self._config.set("theme", theme)
        self._apply_theme(theme)

    def closeEvent(self, event) -> None:  # noqa: N802
        if not self._force_quit and self._config.get("minimize_to_tray", True):
            event.ignore()
            self.hide()
            return
        self._watcher.stop()
        if self._worker:
            self._worker.stop()
        if self._thread and self._thread.isRunning():
            self._thread.quit()
            self._thread.wait(2000)
        self._config.save()
        event.accept()
