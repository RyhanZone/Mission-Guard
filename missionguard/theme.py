"""Anime-inspired dark crimson theme, atmospheric backdrop, and reusable UI widgets."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPolygonF,
    QRadialGradient,
)
from PySide6.QtWidgets import QFrame, QWidget

APP_STYLESHEET = """
QMainWindow, QWidget#RootCanvas {
    background-color: #0b0608;
    color: #f8fafc;
    font-family: "Segoe UI", system-ui, sans-serif;
    font-size: 13px;
}

QWidget#Sidebar {
    background-color: rgba(18, 9, 13, 0.92);
    border-right: 1px solid rgba(220, 38, 38, 0.22);
}

QPushButton[nav="true"] {
    text-align: left;
    padding: 10px 14px;
    border-radius: 8px;
    border: 1px solid transparent;
    background-color: transparent;
    color: #cbd5e1;
    font-size: 13px;
    font-weight: 500;
}

QPushButton[nav="true"]:hover {
    background-color: rgba(220, 38, 38, 0.12);
    color: #ffffff;
}

QPushButton[nav="true"][active="true"] {
    background-color: qlineargradient(
        x1:0, y1:0, x2:1, y2:0,
        stop:0 rgba(220, 38, 38, 0.34),
        stop:1 rgba(127, 29, 29, 0.18)
    );
    border: 1px solid rgba(239, 68, 68, 0.48);
    color: #ffffff;
    font-weight: 600;
}

QFrame[card="true"] {
    background-color: rgba(20, 11, 15, 0.82);
    border: 1px solid rgba(220, 38, 38, 0.24);
    border-radius: 12px;
}

QFrame[hero="true"] {
    background-color: rgba(28, 12, 17, 0.86);
    border: 1px solid rgba(239, 68, 68, 0.55);
    border-radius: 12px;
}

QLabel[role="page-title"] {
    font-size: 22px;
    font-weight: 700;
    color: #ffffff;
}

QLabel[role="page-subtitle"] {
    font-size: 12px;
    color: #94a3b8;
}

QLabel[role="card-title"] {
    font-size: 14px;
    font-weight: 600;
    color: #f1f5f9;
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
    background-color: rgba(12, 7, 9, 0.88);
    border: 1px solid rgba(148, 163, 184, 0.22);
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
    border-radius: 4px;
}

QListWidget::item:selected {
    background-color: rgba(220, 38, 38, 0.35);
    color: #ffffff;
}

QPushButton {
    background-color: rgba(38, 22, 28, 0.92);
    border: 1px solid rgba(148, 163, 184, 0.25);
    border-radius: 8px;
    padding: 8px 14px;
    color: #f8fafc;
    font-weight: 600;
}

QPushButton:hover {
    background-color: rgba(58, 30, 38, 0.95);
    border-color: rgba(239, 68, 68, 0.5);
}

QPushButton[primary="true"] {
    background-color: #dc2626;
    border: 1px solid #ef4444;
    color: #ffffff;
}

QPushButton[primary="true"]:hover {
    background-color: #b91c1c;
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
    border: 1px solid rgba(239, 68, 68, 0.5);
    background-color: #140b0e;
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
    background: rgba(220, 38, 38, 0.35);
    border-radius: 4px;
    min-height: 24px;
}
"""


class AtmosphericCanvas(QWidget):
    """Original dark-crimson atmospheric background inspired by the MissionGuard reference."""

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w = float(self.width())
        h = float(self.height())

        # Base dark charcoal-crimson gradient
        bg = QLinearGradient(0, 0, w, h)
        bg.setColorAt(0.0, QColor("#090507"))
        bg.setColorAt(0.55, QColor("#16090d"))
        bg.setColorAt(1.0, QColor("#0a0507"))
        painter.fillRect(self.rect(), bg)

        # Restrained atmospheric crimson glow behind center-right
        glow = QRadialGradient(QPointF(w * 0.58, h * 0.38), max(w, h) * 0.52)
        glow.setColorAt(0.0, QColor(185, 28, 28, 58))
        glow.setColorAt(0.55, QColor(127, 29, 29, 24))
        glow.setColorAt(1.0, QColor(0, 0, 0, 0))
        painter.fillRect(self.rect(), glow)

        # Subtle stylized guardian/horizon silhouette (original vector art, low contrast)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(12, 6, 8, 125))
        cx = w * 0.58
        horizon = QPainterPath()
        horizon.moveTo(0, h)
        horizon.lineTo(0, h * 0.84)
        horizon.quadTo(w * 0.35, h * 0.78, cx - 55, h * 0.82)
        horizon.lineTo(cx - 28, h * 0.48)
        # Stylized conical hat silhouette
        horizon.lineTo(cx - 88, h * 0.44)
        horizon.lineTo(cx, h * 0.32)
        horizon.lineTo(cx + 88, h * 0.44)
        horizon.lineTo(cx + 28, h * 0.48)
        horizon.lineTo(cx + 55, h * 0.82)
        horizon.quadTo(w * 0.82, h * 0.79, w, h * 0.86)
        horizon.lineTo(w, h)
        horizon.closeSubpath()
        painter.drawPath(horizon)

        # Subtle floating crimson petals
        petals = [
            (0.36, 0.24, 10, 4, -22),
            (0.48, 0.66, 12, 5, 18),
            (0.66, 0.22, 9, 4, 32),
            (0.74, 0.54, 11, 4, -15),
            (0.84, 0.34, 8, 3, 25),
            (0.42, 0.84, 10, 4, -28),
        ]
        painter.setBrush(QColor(220, 38, 38, 65))
        for px, py, rw, rh, angle in petals:
            painter.save()
            painter.translate(w * px, h * py)
            painter.rotate(angle)
            painter.drawEllipse(QRectF(-rw / 2, -rh / 2, rw, rh))
            painter.restore()


def make_card(hero: bool = False) -> QFrame:
    card = QFrame()
    card.setProperty("hero" if hero else "card", True)
    return card


def draw_shield_polygon(size: int = 24) -> QPolygonF:
    s = float(size)
    return QPolygonF(
        [
            QPointF(s * 0.5, s * 0.08),
            QPointF(s * 0.88, s * 0.24),
            QPointF(s * 0.82, s * 0.62),
            QPointF(s * 0.5, s * 0.92),
            QPointF(s * 0.18, s * 0.62),
            QPointF(s * 0.12, s * 0.24),
        ]
    )
