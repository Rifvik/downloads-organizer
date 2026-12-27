# -*- coding: utf-8 -*-
"""Custom PySide6 widgets with proper Qt Property animation and Light/Dark theme support."""

from __future__ import annotations

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath
from PySide6.QtWidgets import QCheckBox, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout


THEMES = {
    "light": {
        "bg": "#F5F5F4",
        "surface": "#FFFFFF",
        "surface_subtle": "#FAFAF9",
        "sidebar": "#14181F",
        "sidebar_hover": "#1F2631",
        "border": "#E7E5E4",
        "text": "#18181B",
        "muted": "#64748B",
        "teal": "#215E61",
        "teal_hover": "#194B4E",
        "accent": "#FF9E20",
        "accent_hover": "#E68910",
        "danger": "#EF4444",
        "success": "#10B981",
    },
    "dark": {
        "bg": "#0F1218",
        "surface": "#171C25",
        "surface_subtle": "#1D2430",
        "sidebar": "#0B0E13",
        "sidebar_hover": "#161C26",
        "border": "#262F3F",
        "text": "#F1F5F9",
        "muted": "#94A3B8",
        "teal": "#2B7A7E",
        "teal_hover": "#215E61",
        "accent": "#FF9E20",
        "accent_hover": "#E68910",
        "danger": "#F87171",
        "success": "#34D399",
    },
}


def format_bytes(size: int) -> str:
    if size <= 0:
        return "0 B"
    units = ("B", "KB", "MB", "GB", "TB")
    val = float(size)
    idx = 0
    while val >= 1024.0 and idx < len(units) - 1:
        val /= 1024.0
        idx += 1
    return f"{val:.0f} {units[idx]}" if idx == 0 or val >= 10 else f"{val:.1f} {units[idx]}"


class AnimatedToggle(QCheckBox):
    """Smooth toggle switch using a real Qt Property so QPropertyAnimation works."""

    def __init__(self, parent=None, active_color: str = "#215E61") -> None:
        super().__init__(parent)
        self._thumb_pos: float = 0.0
        self._active_color = QColor(active_color)
        self._animation = QPropertyAnimation(self, b"thumb_pos", self)
        self._animation.setDuration(180)
        self._animation.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self.setFixedSize(46, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggled.connect(self._animate)

    def _get_thumb_pos(self) -> float:
        return self._thumb_pos

    def _set_thumb_pos(self, value: float) -> None:
        self._thumb_pos = float(value)
        self.update()

    thumb_pos = Property(float, _get_thumb_pos, _set_thumb_pos)

    def setCheckedSilent(self, checked: bool) -> None:
        """Set state without firing signals or playing an animation (used during initial load)."""
        self.blockSignals(True)
        self.setChecked(checked)
        self._thumb_pos = 1.0 if checked else 0.0
        self.blockSignals(False)
        self.update()

    def _animate(self, checked: bool) -> None:
        self._animation.stop()
        self._animation.setStartValue(self._thumb_pos)
        self._animation.setEndValue(1.0 if checked else 0.0)
        self._animation.start()

    def paintEvent(self, event) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        track_color = self._active_color if self.isChecked() else QColor("#94A3B8")
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(track_color))
        path = QPainterPath()
        path.addRoundedRect(0.0, 0.0, float(w), float(h), h / 2.0, h / 2.0)
        p.drawPath(path)

        margin = 3.0
        radius = (h - margin * 2.0) / 2.0
        travel = w - margin * 2.0 - radius * 2.0
        cx = margin + radius + self._thumb_pos * travel
        cy = h / 2.0

        p.setBrush(QBrush(QColor(0, 0, 0, 35)))
        p.drawEllipse(QPointF(cx, cy + 0.8), radius, radius)
        p.setBrush(QBrush(QColor("#FFFFFF")))
        p.drawEllipse(QPointF(cx, cy), radius, radius)
        p.end()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(46, 24)


class CategorySummaryCard(QFrame):
    """Clickable live category summary card showing item count and total size."""

    clicked = Signal(str)

    def __init__(self, name: str, color: str, count: int, total_bytes: int, selected: bool = False) -> None:
        super().__init__()
        self._name = name
        self.setObjectName("CategorySummaryCard")
        self.setProperty("selected", selected)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumWidth(148)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 11, 14, 11)
        layout.setSpacing(4)

        top = QHBoxLayout()
        dot = QFrame()
        dot.setFixedSize(10, 10)
        dot.setStyleSheet(f"background: {color}; border-radius: 5px; border: none;")

        count_lbl = QLabel(str(count))
        count_lbl.setFont(QFont("Segoe UI", 16, QFont.Weight.Bold))
        count_lbl.setObjectName("CardCount")

        top.addWidget(dot)
        top.addStretch()
        top.addWidget(count_lbl)

        name_lbl = QLabel(name)
        name_lbl.setFont(QFont("Segoe UI", 10, QFont.Weight.DemiBold))
        name_lbl.setObjectName("CardTitle")

        size_lbl = QLabel(format_bytes(total_bytes) if count > 0 else "Empty")
        size_lbl.setFont(QFont("Segoe UI", 9))
        size_lbl.setObjectName("MutedLabel")

        layout.addLayout(top)
        layout.addWidget(name_lbl)
        layout.addWidget(size_lbl)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._name)
        super().mousePressEvent(event)


class NavButton(QPushButton):
    """Sidebar navigation item with active state styling."""

    def __init__(self, label: str, parent=None) -> None:
        super().__init__(label, parent)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(40)
        self.setObjectName("NavButton")
