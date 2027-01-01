"""Anime-inspired dark crimson theme, Ronin background canvas, icons, and hover animations."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QPointF,
    QRectF,
    QSize,
    Qt,
    QVariantAnimation,
)
from PySide6.QtGui import (
    QColor,
    QEnterEvent,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import QAbstractButton, QFrame, QPushButton, QWidget

APP_STYLESHEET = """
QMainWindow, QWidget#RootCanvas {
    background-color: #0b0608;
    color: #f8fafc;
    font-family: "Segoe UI", system-ui, sans-serif;
    font-size: 13px;
}

QWidget#Sidebar {
    background-color: rgba(14, 7, 10, 0.84);
    border-right: 1px solid rgba(220, 38, 38, 0.24);
}

QLabel[role="page-title"] {
    font-size: 22px;
    font-weight: 700;
    color: #ffffff;
}

QLabel[role="page-subtitle"] {
    font-size: 12px;
    color: #cbd5e1;
}

QLabel[role="section-kicker"] {
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.2px;
    color: #fca5a5;
}

QLabel[role="card-title"] {
    font-size: 14px;
    font-weight: 600;
    color: #f8fafc;
}

QLabel[role="muted"] {
    font-size: 12px;
    color: #94a3b8;
}

QLabel[role="stat-number"] {
    font-size: 28px;
    font-weight: 700;
    color: #ffffff;
}

QLineEdit, QPlainTextEdit, QListWidget {
    background-color: rgba(12, 7, 9, 0.84);
    border: 1px solid rgba(148, 163, 184, 0.24);
    border-radius: 8px;
    padding: 8px 10px;
    color: #f8fafc;
    selection-background-color: #dc2626;
}

QLineEdit:focus, QPlainTextEdit:focus, QListWidget:focus {
    border: 1px solid #ef4444;
}

QListWidget::item {
    padding: 6px 8px;
    border-radius: 6px;
}

QListWidget::item:hover {
    background-color: rgba(220, 38, 38, 0.14);
}

QListWidget::item:selected {
    background-color: rgba(220, 38, 38, 0.34);
    color: #ffffff;
}

QCheckBox {
    spacing: 8px;
    color: #e2e8f0;
    font-weight: 500;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 1px solid rgba(239, 68, 68, 0.55);
    background-color: rgba(20, 10, 13, 0.9);
}

QCheckBox::indicator:checked {
    background-color: #dc2626;
    border-color: #ef4444;
}

QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px;
}

QScrollBar::handle:vertical {
    background: rgba(220, 38, 38, 0.4);
    border-radius: 4px;
    min-height: 24px;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}
"""


def get_asset_path(filename: str) -> Path:
    """Resolve an asset path reliably in both source and frozen PyInstaller builds."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "missionguard" / "assets" / filename
    return Path(__file__).resolve().parent / "assets" / filename


class AtmosphericCanvas(QWidget):
    """Renders the Crimson Ronin background artwork with aspect-preserving crop & dark overlay."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        bg_path = get_asset_path("bg_ronin.jpg")
        self._source_pixmap = QPixmap(str(bg_path)) if bg_path.is_file() else QPixmap()
        self._scaled_cache: QPixmap | None = None
        self._cached_size: QSize = QSize()

    def _get_scaled_background(self, target_size: QSize) -> QPixmap | None:
        if self._source_pixmap.isNull() or target_size.isEmpty():
            return None
        if self._scaled_cache is None or self._cached_size != target_size:
            self._scaled_cache = self._source_pixmap.scaled(
                target_size,
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            self._cached_size = target_size
        return self._scaled_cache

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        scaled = self._get_scaled_background(self.size())
        if scaled is not None and not scaled.isNull():
            # Center-crop horizontally; bias slightly toward upper-center so sun & ronin remain clear
            sx = max(0, (scaled.width() - self.width()) // 2)
            sy = max(0, int((scaled.height() - self.height()) * 0.42))
            painter.drawPixmap(self.rect(), scaled, QRectF(sx, sy, self.width(), self.height()).toRect())
        else:
            fallback = QLinearGradient(0, 0, self.width(), self.height())
            fallback.setColorAt(0.0, QColor("#0b0507"))
            fallback.setColorAt(1.0, QColor("#1a080d"))
            painter.fillRect(self.rect(), fallback)

        # Balanced translucent dark overlay for high contrast without hiding the artwork
        overlay = QLinearGradient(0, 0, self.width(), self.height())
        overlay.setColorAt(0.0, QColor(10, 5, 7, 172))
        overlay.setColorAt(0.45, QColor(12, 6, 8, 128))
        overlay.setColorAt(1.0, QColor(10, 5, 7, 152))
        painter.fillRect(self.rect(), overlay)


class HoverCard(QFrame):
    """Translucent card with a smooth 180ms crimson border & surface hover transition."""

    def __init__(self, hero: bool = False, subcard: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._hero = hero
        self._subcard = subcard
        self._hover_progress = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim_value)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def _on_anim_value(self, value: float) -> None:
        self._hover_progress = float(value)
        self.update()

    def enterEvent(self, event: QEnterEvent) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._hover_progress)
        self._anim.setEndValue(1.0)
        self._anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._hover_progress)
        self._anim.setEndValue(0.0)
        self._anim.start()
        super().leaveEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        t = self._hover_progress

        if self._hero:
            bg_alpha = int(172 + 16 * t)
            bg = QColor(28, 12, 16, bg_alpha)
            border = QColor(239, 68, 68, int(145 + 75 * t))
        elif self._subcard:
            bg_alpha = int(150 + 22 * t)
            bg = QColor(18, 9, 13, bg_alpha)
            border = QColor(220, 38, 38, int(68 + 82 * t))
        else:
            bg_alpha = int(162 + 20 * t)
            bg = QColor(18, 10, 14, bg_alpha)
            border = QColor(220, 38, 38, int(74 + 86 * t))

        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.1))
        painter.drawRoundedRect(rect, 12.0, 12.0)


class NavButton(QPushButton):
    """Sidebar navigation item with smooth 170ms hover animation and active crimson highlight."""

    def __init__(self, text: str, icon: QIcon | None = None, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        if icon is not None:
            self.setIcon(icon)
            self.setIconSize(QSize(16, 16))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._active = False
        self._hover_progress = 0.0
        self._badge_text = ""
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(170)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim_value)
        self.setFixedHeight(40)
        self.setStyleSheet(
            "QPushButton { text-align: left; padding: 0 14px; border: none; "
            "background: transparent; color: #cbd5e1; font-size: 13px; font-weight: 500; }"
        )

    def set_active(self, active: bool) -> None:
        self._active = active
        color = "#ffffff" if active else "#cbd5e1"
        weight = "600" if active else "500"
        self.setStyleSheet(
            f"QPushButton {{ text-align: left; padding: 0 14px; border: none; "
            f"background: transparent; color: {color}; font-size: 13px; font-weight: {weight}; }}"
        )
        self.update()

    def set_badge(self, text: str) -> None:
        self._badge_text = text
        self.update()

    def _on_anim_value(self, value: float) -> None:
        self._hover_progress = float(value)
        self.update()

    def enterEvent(self, event: QEnterEvent) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._hover_progress)
        self._anim.setEndValue(1.0)
        self._anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._hover_progress)
        self._anim.setEndValue(0.0)
        self._anim.start()
        super().leaveEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        t = self._hover_progress

        if self._active:
            grad = QLinearGradient(0, 0, rect.width(), 0)
            grad.setColorAt(0.0, QColor(220, 38, 38, int(92 + 20 * t)))
            grad.setColorAt(1.0, QColor(127, 29, 29, int(45 + 15 * t)))
            painter.setBrush(grad)
            painter.setPen(QPen(QColor(239, 68, 68, int(135 + 40 * t)), 1.0))
            painter.drawRoundedRect(rect, 8.0, 8.0)
        elif t > 0.01:
            painter.setBrush(QColor(220, 38, 38, int(36 * t)))
            painter.setPen(QPen(QColor(239, 68, 68, int(65 * t)), 1.0))
            painter.drawRoundedRect(rect, 8.0, 8.0)

        painter.end()
        super().paintEvent(event)

        if self._badge_text:
            badge_p = QPainter(self)
            badge_p.setRenderHint(QPainter.RenderHint.Antialiasing)
            pill_w = max(28, 12 + len(self._badge_text) * 6)
            pill_rect = QRectF(rect.right() - pill_w - 8, (rect.height() - 18) / 2, pill_w, 18)
            badge_p.setBrush(QColor(220, 38, 38, 210))
            badge_p.setPen(Qt.PenStyle.NoPen)
            badge_p.drawRoundedRect(pill_rect, 9.0, 9.0)
            badge_p.setPen(QColor("#ffffff"))
            font = badge_p.font()
            font.setPointSize(8)
            font.setBold(True)
            badge_p.setFont(font)
            badge_p.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, self._badge_text)
            badge_p.end()


class HoverButton(QPushButton):
    """Action button with smooth 160ms background and border hover transition."""

    def __init__(self, text: str = "", primary: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._primary = primary
        self._hover_progress = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim_value)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setStyleSheet(
            "QPushButton { background: transparent; border: none; padding: 8px 14px; "
            "color: #f8fafc; font-weight: 600; font-size: 12px; }"
        )

    def _on_anim_value(self, value: float) -> None:
        self._hover_progress = float(value)
        self.update()

    def enterEvent(self, event: QEnterEvent) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._hover_progress)
        self._anim.setEndValue(1.0)
        self._anim.start()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._hover_progress)
        self._anim.setEndValue(0.0)
        self._anim.start()
        super().leaveEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        t = self._hover_progress

        if self._primary:
            bg = QColor(int(215 - 22 * t), int(38 - 10 * t), int(38 - 10 * t), 235)
            border = QColor(248, 113, 113, int(140 + 80 * t))
        else:
            bg = QColor(int(36 + 22 * t), int(20 + 10 * t), int(25 + 12 * t), 220)
            border = QColor(239, 68, 68, int(65 + 95 * t))

        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(rect, 8.0, 8.0)
        painter.end()
        super().paintEvent(event)


class AnimatedToggleSwitch(QAbstractButton):
    """Smooth 180ms animated ON/OFF pill switch for Protection Status."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(64, 30)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._knob_pos = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim_value)
        self.toggled.connect(self._animate_to_state)

    def _on_anim_value(self, val: float) -> None:
        self._knob_pos = float(val)
        self.update()

    def _animate_to_state(self, checked: bool) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._knob_pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def setChecked(self, checked: bool) -> None:
        super().setChecked(checked)
        if self._anim.state() != QVariantAnimation.State.Running:
            self._knob_pos = 1.0 if checked else 0.0
            self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        t = self._knob_pos

        r = int(55 + (220 - 55) * t)
        g = int(42 + (38 - 42) * t)
        b = int(48 + (38 - 48) * t)
        painter.setBrush(QColor(r, g, b, 240))
        painter.setPen(QPen(QColor(239, 68, 68, int(80 + 130 * t)), 1.2))
        painter.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)

        # Label inside pill
        painter.setPen(QColor("#ffffff"))
        font = painter.font()
        font.setPointSize(8)
        font.setBold(True)
        painter.setFont(font)
        if t > 0.5:
            painter.drawText(QRectF(8, 0, 28, self.height()), Qt.AlignmentFlag.AlignCenter, "ON")
        else:
            painter.drawText(QRectF(self.width() - 36, 0, 28, self.height()), Qt.AlignmentFlag.AlignCenter, "OFF")

        # Sliding circular knob
        knob_d = rect.height() - 6
        x = rect.left() + 3 + t * (rect.width() - knob_d - 6)
        y = rect.top() + 3
        painter.setBrush(QColor("#ffffff"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(x, y, knob_d, knob_d))


def make_card(hero: bool = False, subcard: bool = False) -> HoverCard:
    return HoverCard(hero=hero, subcard=subcard)


def make_icon(kind: str, color: str = "#e2e8f0", size: int = 18) -> QIcon:
    """Create crisp vector QIcon primitives without external icon packs."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    s = float(size)

    if kind == "shield":
        poly = QPolygonF([
            QPointF(s * 0.5, s * 0.1),
            QPointF(s * 0.85, s * 0.25),
            QPointF(s * 0.80, s * 0.62),
            QPointF(s * 0.5, s * 0.90),
            QPointF(s * 0.20, s * 0.62),
            QPointF(s * 0.15, s * 0.25),
        ])
        p.drawPolygon(poly)
    elif kind == "dashboard":
        p.drawRoundedRect(QRectF(s * 0.15, s * 0.15, s * 0.28, s * 0.28), 2, 2)
        p.drawRoundedRect(QRectF(s * 0.57, s * 0.15, s * 0.28, s * 0.28), 2, 2)
        p.drawRoundedRect(QRectF(s * 0.15, s * 0.57, s * 0.28, s * 0.28), 2, 2)
        p.drawRoundedRect(QRectF(s * 0.57, s * 0.57, s * 0.28, s * 0.28), 2, 2)
    elif kind == "globe":
        p.drawEllipse(QRectF(s * 0.15, s * 0.15, s * 0.70, s * 0.70))
        p.drawLine(QPointF(s * 0.15, s * 0.5), QPointF(s * 0.85, s * 0.5))
        p.drawEllipse(QRectF(s * 0.34, s * 0.15, s * 0.32, s * 0.70))
    elif kind == "lock":
        p.drawRoundedRect(QRectF(s * 0.22, s * 0.45, s * 0.56, s * 0.40), 2, 2)
        path = QPainterPath()
        path.moveTo(s * 0.32, s * 0.45)
        path.arcTo(QRectF(s * 0.32, s * 0.16, s * 0.36, s * 0.42), 180, -180)
        p.drawPath(path)
    elif kind == "video":
        p.drawRoundedRect(QRectF(s * 0.12, s * 0.25, s * 0.54, s * 0.50), 2.5, 2.5)
        tri = QPolygonF([QPointF(s * 0.66, s * 0.42), QPointF(s * 0.88, s * 0.30), QPointF(s * 0.88, s * 0.70), QPointF(s * 0.66, s * 0.58)])
        p.drawPolygon(tri)
    elif kind == "settings":
        p.drawEllipse(QRectF(s * 0.34, s * 0.34, s * 0.32, s * 0.32))
        p.drawEllipse(QRectF(s * 0.16, s * 0.16, s * 0.68, s * 0.68))
    elif kind == "info":
        p.drawEllipse(QRectF(s * 0.15, s * 0.15, s * 0.70, s * 0.70))
        p.drawLine(QPointF(s * 0.5, s * 0.45), QPointF(s * 0.5, s * 0.72))
        p.drawPoint(QPointF(s * 0.5, s * 0.31))
    elif kind == "play":
        p.setBrush(QColor(color))
        tri = QPolygonF([QPointF(s * 0.32, s * 0.22), QPointF(s * 0.78, s * 0.50), QPointF(s * 0.32, s * 0.78)])
        p.drawPolygon(tri)

    p.end()
    return QIcon(pm)
