"""Dark coral MissionGuard theme, Ronin background canvas, vector icons, and hover animations."""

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

# Palette tokens matching MissionGuard dark coral design system
BG_MAIN = "#111418"
BG_SECONDARY = "#171A1E"
BG_CARD = "#1C2025"
BG_ELEVATED = "#24282D"
ACCENT_CORAL = "#FF8A65"
TEXT_PRIMARY = "#F5F5F5"
TEXT_SECONDARY = "#A6A9AD"
TEXT_MUTED = "#777D83"
BORDER_SUBTLE = "rgba(255, 255, 255, 0.09)"
COLOR_SUCCESS = "#52D69A"
COLOR_WARNING = "#F0B45A"
COLOR_ERROR = "#F04452"

APP_STYLESHEET = """
QMainWindow, QWidget#RootCanvas {
    background-color: #111418;
    color: #F5F5F5;
    font-family: "Segoe UI", system-ui, sans-serif;
    font-size: 13px;
}

QWidget#Sidebar {
    background-color: rgba(23, 26, 30, 0.90);
    border-right: 1px solid rgba(255, 255, 255, 0.09);
}

QWidget#TopHeader {
    background-color: rgba(23, 26, 30, 0.88);
    border-bottom: 1px solid rgba(255, 255, 255, 0.09);
}

QLabel[role="page-title"] {
    font-size: 20px;
    font-weight: 700;
    color: #F5F5F5;
}

QLabel[role="page-subtitle"] {
    font-size: 12px;
    color: #A6A9AD;
}

QLabel[role="section-kicker"] {
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1.4px;
    color: #FF8A65;
}

QLabel[role="card-title"] {
    font-size: 14px;
    font-weight: 600;
    color: #F5F5F5;
}

QLabel[role="muted"] {
    font-size: 12px;
    color: #777D83;
}

QLabel[role="secondary"] {
    font-size: 12px;
    color: #A6A9AD;
}

QLabel[role="stat-number"] {
    font-size: 30px;
    font-weight: 700;
    color: #F5F5F5;
}

QLineEdit, QPlainTextEdit, QListWidget {
    background-color: #111418;
    border: 1px solid rgba(255, 255, 255, 0.09);
    border-radius: 8px;
    padding: 8px 12px;
    color: #F5F5F5;
    selection-background-color: #FF8A65;
    selection-color: #111418;
}

QLineEdit:focus, QPlainTextEdit:focus, QListWidget:focus {
    border: 1px solid #FF8A65;
}

QListWidget::item {
    padding: 7px 10px;
    border-radius: 6px;
}

QListWidget::item:hover {
    background-color: rgba(255, 138, 101, 0.12);
}

QListWidget::item:selected {
    background-color: rgba(255, 138, 101, 0.24);
    color: #F5F5F5;
}

QCheckBox {
    spacing: 8px;
    color: #F5F5F5;
    font-weight: 500;
}

QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 1px solid rgba(255, 255, 255, 0.22);
    background-color: #111418;
}

QCheckBox::indicator:checked {
    background-color: #FF8A65;
    border-color: #FF8A65;
}

QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 2px;
}

QScrollBar::handle:vertical {
    background: rgba(255, 255, 255, 0.16);
    border-radius: 4px;
    min-height: 24px;
}

QScrollBar::handle:vertical:hover {
    background: rgba(255, 138, 101, 0.45);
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
    """Main #111418 dark canvas matching the MissionGuard dark coral design system."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        bg_path = get_asset_path("bg_ronin.jpg")
        self._source_pixmap = QPixmap(str(bg_path)) if bg_path.is_file() else QPixmap()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(BG_MAIN))


class HoverCard(QFrame):
    """#1C2025 card with 180ms coral border hover transition; hero cards display the Ronin artwork."""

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
        self._hero_pixmap: QPixmap | None = None
        if hero:
            bg_path = get_asset_path("bg_ronin.jpg")
            if bg_path.is_file():
                self._hero_pixmap = QPixmap(str(bg_path))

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

        clip = QPainterPath()
        clip.addRoundedRect(rect, 10.0, 10.0)
        painter.setClipPath(clip)

        if self._hero and self._hero_pixmap is not None and not self._hero_pixmap.isNull():
            painter.fillRect(rect, QColor(BG_CARD))
            scaled = self._hero_pixmap.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            sx = max(0, scaled.width() - self.width())
            sy = max(0, int((scaled.height() - self.height()) * 0.35))
            painter.drawPixmap(
                self.rect(),
                scaled,
                QRectF(sx, sy, self.width(), self.height()).toRect(),
            )
            grad = QLinearGradient(0, 0, rect.width(), 0)
            grad.setColorAt(0.0, QColor(28, 32, 37, 250))
            grad.setColorAt(0.38, QColor(28, 32, 37, 232))
            grad.setColorAt(1.0, QColor(28, 32, 37, 115))
            painter.fillRect(rect, grad)
        elif self._subcard:
            painter.fillRect(rect, QColor(23, 26, 30, 235))
        else:
            painter.fillRect(rect, QColor(28, 32, 37, 240))

        painter.setClipping(False)
        border = QColor(
            255,
            int(255 - (255 - 138) * t),
            int(255 - (255 - 101) * t),
            int((72 if self._hero else 23) + 82 * t),
        )
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(rect, 10.0, 10.0)


class NavButton(QPushButton):
    """Sidebar navigation item with left coral accent bar and 170ms hover animation."""

    def __init__(self, text: str, icon: QIcon | None = None, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        if icon is not None:
            self.setIcon(icon)
            self.setIconSize(QSize(17, 17))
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
            "background: transparent; color: #A6A9AD; font-size: 13px; font-weight: 500; }"
        )

    def set_active(self, active: bool) -> None:
        self._active = active
        color = "#F5F5F5" if active else "#A6A9AD"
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
            painter.setBrush(QColor(255, 138, 101, int(36 + 10 * t)))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(rect, 8.0, 8.0)
            # Left coral accent bar
            bar = QRectF(rect.left(), rect.top() + 7, 3.0, rect.height() - 14)
            painter.setBrush(QColor(ACCENT_CORAL))
            painter.drawRoundedRect(bar, 1.5, 1.5)
        elif t > 0.01:
            painter.setBrush(QColor(36, 40, 45, int(210 * t)))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(rect, 8.0, 8.0)

        painter.end()
        super().paintEvent(event)

        if self._badge_text:
            badge_p = QPainter(self)
            badge_p.setRenderHint(QPainter.RenderHint.Antialiasing)
            pill_w = max(28, 12 + len(self._badge_text) * 6)
            pill_rect = QRectF(rect.right() - pill_w - 8, (rect.height() - 18) / 2, pill_w, 18)
            badge_p.setBrush(QColor(255, 138, 101, 42))
            badge_p.setPen(QPen(QColor(255, 138, 101, 140), 1.0))
            badge_p.drawRoundedRect(pill_rect, 9.0, 9.0)
            badge_p.setPen(QColor(ACCENT_CORAL))
            font = badge_p.font()
            font.setPointSize(8)
            font.setBold(True)
            badge_p.setFont(font)
            badge_p.drawText(pill_rect, Qt.AlignmentFlag.AlignCenter, self._badge_text)
            badge_p.end()


class HoverButton(QPushButton):
    """Action button with #24282D surface or #FF8A65 coral primary fill and 160ms hover."""

    def __init__(self, text: str = "", primary: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self._primary = primary
        self._hover_progress = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_anim_value)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        fg = "#111418" if primary else "#F5F5F5"
        self.setStyleSheet(
            f"QPushButton {{ background: transparent; border: none; padding: 8px 14px; "
            f"color: {fg}; font-weight: 600; font-size: 12px; }}"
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
            bg = QColor(255, int(138 + 18 * t), int(101 + 18 * t), 245)
            border = QColor(255, 138, 101, 255)
        else:
            bg = QColor(int(36 + 10 * t), int(40 + 10 * t), int(45 + 10 * t), 235)
            border = QColor(
                255,
                int(255 - (255 - 138) * t),
                int(255 - (255 - 101) * t),
                int(24 + 140 * t),
            )

        painter.setBrush(bg)
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(rect, 8.0, 8.0)
        painter.end()
        super().paintEvent(event)


class AnimatedToggleSwitch(QAbstractButton):
    """Smooth 180ms animated ON/OFF pill switch with coral accent when enabled."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(62, 30)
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

        r = int(45 + (255 - 45) * t)
        g = int(49 + (138 - 49) * t)
        b = int(56 + (101 - 56) * t)
        painter.setBrush(QColor(r, g, b, 245))
        painter.setPen(QPen(QColor(255, 138, 101, int(45 + 170 * t)), 1.0))
        painter.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)

        knob_d = rect.height() - 6
        x = rect.left() + 3 + t * (rect.width() - knob_d - 6)
        y = rect.top() + 3
        painter.setBrush(QColor("#111418" if t > 0.5 else "#F5F5F5"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawEllipse(QRectF(x, y, knob_d, knob_d))


def make_card(hero: bool = False, subcard: bool = False) -> HoverCard:
    return HoverCard(hero=hero, subcard=subcard)


def make_icon(kind: str, color: str = "#A6A9AD", size: int = 18) -> QIcon:
    """Create crisp vector QIcon primitives (no emoji icons)."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(
        QColor(color),
        1.6,
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )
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
    elif kind == "list":
        for y in (0.28, 0.50, 0.72):
            p.drawPoint(QPointF(s * 0.20, s * y))
            p.drawLine(QPointF(s * 0.34, s * y), QPointF(s * 0.82, s * y))
    elif kind == "lock":
        p.drawRoundedRect(QRectF(s * 0.22, s * 0.45, s * 0.56, s * 0.40), 2, 2)
        path = QPainterPath()
        path.moveTo(s * 0.32, s * 0.45)
        path.arcTo(QRectF(s * 0.32, s * 0.16, s * 0.36, s * 0.42), 180, -180)
        p.drawPath(path)
    elif kind == "video":
        p.drawRoundedRect(QRectF(s * 0.12, s * 0.25, s * 0.54, s * 0.50), 2.5, 2.5)
        tri = QPolygonF([
            QPointF(s * 0.66, s * 0.42),
            QPointF(s * 0.88, s * 0.30),
            QPointF(s * 0.88, s * 0.70),
            QPointF(s * 0.66, s * 0.58),
        ])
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
        tri = QPolygonF([
            QPointF(s * 0.32, s * 0.22),
            QPointF(s * 0.78, s * 0.50),
            QPointF(s * 0.32, s * 0.78),
        ])
        p.drawPolygon(tri)

    p.end()
    return QIcon(pm)
