"""Custom widgets for YANDEX MUSIC PYTHON."""

from __future__ import annotations

import math
import time
from typing import Iterable

from PySide6.QtCore import (
    QEasingCurve,
    QPointF,
    QRectF,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QLabel,
    QSlider,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)


TEXT = "#F3F5FF"
MUTED = "#8B93B5"
VIOLET = "#8B5CF6"
PINK = "#F472B6"
CYAN = "#22D3EE"
GREEN = "#4ADE80"
RED = "#FB7185"

FREQUENCY_LABELS = ("32", "64", "125", "250", "500", "1к", "2к", "4к", "8к", "16к")

APP_STYLESHEET = f"""
QWidget {{
    color: {TEXT};
    font-family: "Segoe UI";
    font-size: 9.5pt;
}}
QMainWindow, QWidget#Root {{
    background: #070912;
}}
QWidget#Content {{
    background: #070912;
}}
QToolTip {{
    background: #161B2E;
    color: {TEXT};
    border: 1px solid #2C3354;
    padding: 6px 8px;
    border-radius: 6px;
}}
QPushButton {{
    border: none;
    outline: none;
}}
QPushButton#NavButton {{
    background: transparent;
    color: #A6AECB;
    text-align: left;
    padding: 9px 14px 9px 20px;
    border-radius: 10px;
    font-size: 9.5pt;
}}
QPushButton#NavButton:hover {{
    background: rgba(255, 255, 255, 14);
    color: #FFFFFF;
}}
QPushButton#NavButton:checked {{
    background: rgba(139, 92, 246, 42);
    color: #FFFFFF;
}}
QPushButton#ToolButton {{
    background: rgba(255, 255, 255, 9);
    border: 1px solid rgba(255, 255, 255, 18);
    border-radius: 9px;
    color: #C8CEE6;
    font-size: 11pt;
}}
QPushButton#ToolButton:hover {{
    background: rgba(255, 255, 255, 20);
    color: #FFFFFF;
    border-color: rgba(255, 255, 255, 35);
}}
QPushButton#ToolButton:pressed {{
    background: rgba(255, 255, 255, 30);
}}
QPushButton#ToolButton:checked {{
    background: rgba(139, 92, 246, 90);
    border-color: rgba(167, 139, 250, 160);
    color: #FFFFFF;
}}
QPushButton#ToolButton:disabled {{
    color: #4D5573;
    background: rgba(255, 255, 255, 4);
}}
QLineEdit#SearchField {{
    background: rgba(255, 255, 255, 10);
    border: 1px solid rgba(255, 255, 255, 20);
    border-radius: 10px;
    padding: 7px 12px;
    selection-background-color: {VIOLET};
    color: {TEXT};
}}
QLineEdit#SearchField:focus {{
    border: 1px solid rgba(139, 92, 246, 180);
    background: rgba(255, 255, 255, 15);
}}
QLabel#BrandName {{
    font-size: 13pt;
    font-weight: 700;
    color: #FFFFFF;
}}
QLabel#BrandSub {{
    font-size: 7pt;
    color: #B7AEE3;
}}
QLabel#LogoMark {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 #8B5CF6, stop:0.55 #D946EF, stop:1 #22D3EE);
    border-radius: 19px;
    color: #FFFFFF;
    font-size: 17pt;
    font-weight: 700;
}}
QLabel#SectionCaption {{
    color: #777F9E;
    font-size: 7.5pt;
    font-weight: 600;
}}
QFrame#GlassCard {{
    background: rgba(9, 12, 25, 210);
    border: 1px solid rgba(255, 255, 255, 20);
    border-radius: 18px;
}}
QFrame#Divider {{
    background: rgba(255, 255, 255, 16);
    border: none;
    max-height: 1px;
}}
QFrame#TopBar {{
    background: #0A0C17;
    border: none;
    border-bottom: 1px solid rgba(255, 255, 255, 16);
}}
QMenu {{
    background: #121627;
    border: 1px solid #2A3150;
    padding: 6px;
    border-radius: 10px;
}}
QMenu::item {{
    padding: 7px 24px 7px 14px;
    border-radius: 6px;
    color: #D7DDF0;
}}
QMenu::item:selected {{
    background: rgba(139, 92, 246, 90);
    color: #FFFFFF;
}}
QMenu::separator {{
    height: 1px;
    background: rgba(255, 255, 255, 16);
    margin: 5px 8px;
}}
QTabWidget::pane {{
    border: none;
    background: transparent;
}}
QTabBar::tab {{
    background: transparent;
    color: #838BA9;
    padding: 5px 12px;
    margin-right: 4px;
    border-radius: 8px;
    font-size: 8pt;
    font-weight: 600;
}}
QTabBar::tab:hover {{
    color: #D8DDF0;
}}
QTabBar::tab:selected {{
    background: rgba(255, 255, 255, 18);
    color: #FFFFFF;
}}
QComboBox {{
    background: rgba(255, 255, 255, 9);
    border: 1px solid rgba(255, 255, 255, 20);
    border-radius: 8px;
    padding: 5px 10px;
    color: #E8ECFF;
}}
QComboBox:hover {{
    border-color: rgba(139, 92, 246, 140);
}}
QComboBox::drop-down {{
    border: none;
    width: 20px;
}}
QComboBox QAbstractItemView {{
    background: #141830;
    color: #E8ECFF;
    border: 1px solid #2B3152;
    selection-background-color: rgba(139, 92, 246, 150);
    outline: none;
    padding: 4px;
}}
QPushButton#GhostButton {{
    background: rgba(255, 255, 255, 8);
    border: 1px solid rgba(255, 255, 255, 16);
    border-radius: 8px;
    padding: 5px 9px;
    color: #AEB6D2;
    font-size: 8pt;
}}
QPushButton#GhostButton:hover {{
    background: rgba(255, 255, 255, 15);
    color: #FFFFFF;
}}
QPushButton#AccentButton {{
    background: rgba(139, 92, 246, 70);
    border: 1px solid rgba(167, 139, 250, 120);
    border-radius: 8px;
    padding: 6px 10px;
    color: #EDE9FE;
    font-size: 8.5pt;
    font-weight: 600;
}}
QPushButton#AccentButton:hover {{
    background: rgba(139, 92, 246, 110);
}}
QLabel#TrackTitle {{
    font-size: 10.5pt;
    font-weight: 600;
    color: #FFFFFF;
}}
QLabel#TrackArtist {{
    font-size: 8.5pt;
    color: #9BA4C4;
}}
QLabel#TimeLabel {{
    font-size: 7.5pt;
    color: #7F88A8;
}}
QLabel#EqStatus {{
    font-size: 8pt;
    color: #828BAB;
}}
QLabel#EqHint {{
    font-size: 7.5pt;
    color: #6F7899;
}}
QLabel#BandValue {{
    font-size: 7pt;
    color: #C8CFE7;
}}
QLabel#BandFreq {{
    font-size: 6.8pt;
    color: #737D9F;
}}
QLabel#SourceLabel {{
    font-size: 7pt;
    color: #737D9F;
}}
QLabel#SpectrumSource {{
    font-size: 7pt;
    color: #7E88A8;
}}
QSlider::groove:vertical {{
    background: #262C48;
    width: 4px;
    border-radius: 2px;
}}
QSlider::handle:vertical {{
    background: #E9ECFF;
    border: 2px solid #8B5CF6;
    width: 12px;
    height: 12px;
    margin: -5px -5px;
    border-radius: 7px;
}}
QSlider::handle:vertical:hover {{
    background: #FFFFFF;
    border-color: #C4B5FD;
}}
QSlider::sub-page:vertical {{
    background: #262C48;
    border-radius: 2px;
}}
QSlider::add-page:vertical {{
    background: #262C48;
    border-radius: 2px;
}}
QSlider::groove:horizontal {{
    background: #262C48;
    height: 4px;
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    background: #F3F5FF;
    border: 2px solid #8B5CF6;
    width: 11px;
    height: 11px;
    margin: -5px 0;
    border-radius: 7px;
}}
QSlider::handle:horizontal:hover {{
    border-color: #C4B5FD;
}}
QSlider#SeekSlider::groove:horizontal {{
    background: rgba(255, 255, 255, 26);
    height: 3px;
    border-radius: 2px;
}}
QSlider#SeekSlider::sub-page:horizontal {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8B5CF6, stop:1 #F472B6);
    height: 3px;
    border-radius: 2px;
}}
QSlider#SeekSlider::handle:horizontal {{
    background: #FFFFFF;
    border: 2px solid #A78BFA;
    width: 9px;
    height: 9px;
    margin: -5px 0;
    border-radius: 6px;
}}
QProgressBar#LoadProgress {{
    background: transparent;
    border: none;
    max-height: 2px;
    min-height: 2px;
}}
QProgressBar#LoadProgress::chunk {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #8B5CF6, stop:0.6 #F472B6, stop:1 #22D3EE);
    border-radius: 1px;
}}
"""


class ElidedLabel(QLabel):
    """A single-line label that never forces its parent wider."""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._full_text = ""
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802 (Qt API)
        self._full_text = text or ""
        self.setToolTip(self._full_text)
        self._apply_elided()

    def fullText(self) -> str:  # noqa: N802 (Qt style)
        return self._full_text

    def resizeEvent(self, event) -> None:  # noqa: N802 (Qt API)
        super().resizeEvent(event)
        self._apply_elided()

    def _apply_elided(self) -> None:
        width = max(0, self.width())
        elided = self.fontMetrics().elidedText(
            self._full_text, Qt.TextElideMode.ElideRight, width
        )
        super().setText(elided)


class AuroraPanel(QFrame):
    """Animated aurora gradient used as the sidebar background."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("AuroraPanel")
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self._started = time.monotonic()
        self._stars = self._make_stars()
        self._noise = self._make_noise()
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self.update)
        self._timer.start()

    @staticmethod
    def _make_stars() -> list[tuple[float, float, float, float]]:
        # Deterministic pseudo-random star field: x, y, size, phase.
        stars = []
        value = 42
        for _ in range(46):
            value = (value * 1103515245 + 12345) & 0x7FFFFFFF
            x = (value % 1000) / 1000
            value = (value * 1103515245 + 12345) & 0x7FFFFFFF
            y = (value % 1000) / 1000
            value = (value * 1103515245 + 12345) & 0x7FFFFFFF
            size = 0.6 + (value % 100) / 100 * 1.5
            value = (value * 1103515245 + 12345) & 0x7FFFFFFF
            phase = (value % 628) / 100
            stars.append((x, y, size, phase))
        return stars

    @staticmethod
    def _make_noise() -> QPixmap:
        image = QImage(96, 96, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        value = 7
        for y in range(96):
            for x in range(96):
                value = (value * 1103515245 + 12345) & 0x7FFFFFFF
                alpha = 10 + value % 22
                image.setPixelColor(x, y, QColor(255, 255, 255, alpha))
        return QPixmap.fromImage(image)

    def showEvent(self, event) -> None:  # noqa: N802 (Qt API)
        super().showEvent(event)
        if not self._timer.isActive():
            self._timer.start()

    def hideEvent(self, event) -> None:  # noqa: N802 (Qt API)
        self._timer.stop()
        super().hideEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt API)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        width = max(1, self.width())
        height = max(1, self.height())
        now = time.monotonic() - self._started

        base = QLinearGradient(0, 0, width * 0.6, height)
        base.setColorAt(0.0, QColor("#0D0F1F"))
        base.setColorAt(0.55, QColor("#090B17"))
        base.setColorAt(1.0, QColor("#070910"))
        painter.fillRect(self.rect(), base)

        blobs = (
            (QColor(124, 77, 255, 120), 0.18, 0.13, 0.10, 0.23, 1.0, 0.9),
            (QColor(244, 114, 182, 100), 0.86, 0.31, 0.14, 1.7, 0.8, 2.1),
            (QColor(34, 211, 238, 82), 0.46, 0.64, 0.20, 2.9, 0.65, 4.0),
            (QColor(96, 165, 250, 66), 0.16, 0.88, 0.26, 4.2, 0.55, 5.2),
        )
        painter.setPen(Qt.PenStyle.NoPen)
        for color, bx, by, radius, speed, scale, phase in blobs:
            cx = width * (bx + 0.16 * math.sin(now * 0.055 * speed + phase))
            cy = height * (by + 0.07 * math.cos(now * 0.048 * speed + phase * 1.3))
            r = max(width, height) * radius * scale
            gradient = QRadialGradient(QPointF(cx, cy), r)
            gradient.setColorAt(0.0, color)
            softer = QColor(color)
            softer.setAlpha(0)
            gradient.setColorAt(1.0, softer)
            painter.fillRect(self.rect(), gradient)

        # A slow diagonal shimmer.
        sweep = (math.sin(now * 0.12) + 1.0) / 2.0
        sheen = QLinearGradient(-width * 0.8 + sweep * width * 1.8, 0, width * 0.4 + sweep * width * 1.8, height)
        sheen.setColorAt(0.0, QColor(255, 255, 255, 0))
        sheen.setColorAt(0.48, QColor(255, 255, 255, 8))
        sheen.setColorAt(0.55, QColor(255, 255, 255, 20))
        sheen.setColorAt(0.62, QColor(255, 255, 255, 8))
        sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillRect(self.rect(), sheen)

        painter.setOpacity(0.55)
        for x, y, size, phase in self._stars:
            twinkle = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(now * 0.8 + phase))
            alpha = int(18 + 55 * twinkle)
            painter.setBrush(QColor(255, 255, 255, alpha))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QRectF(x * width, y * height, size, size))
        painter.setOpacity(1.0)

        painter.setOpacity(0.4)
        painter.drawTiledPixmap(self.rect(), self._noise)
        painter.setOpacity(1.0)

        vignette = QLinearGradient(0, height * 0.5, 0, height)
        vignette.setColorAt(0.0, QColor(4, 5, 11, 0))
        vignette.setColorAt(1.0, QColor(4, 5, 11, 150))
        painter.fillRect(self.rect(), vignette)


class VisualizerWidget(QWidget):
    """Smooth spectrum bars driven by the live Web Audio analyser."""

    BARS = 30

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(72)
        self.setMaximumHeight(88)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._current = [0.0] * self.BARS
        self._peaks = [0.0] * self.BARS
        self._target = [0.0] * self.BARS
        self._last_data = 0.0
        self._playing = False
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_playing(self, playing: bool) -> None:
        self._playing = playing

    def set_data(self, values: Iterable[float]) -> None:
        data = list(values)[: self.BARS]
        if not data:
            return
        while len(data) < self.BARS:
            data.append(0.0)
        self._target = [min(1.0, max(0.0, float(v))) for v in data]
        self._last_data = time.monotonic()

    def _tick(self) -> None:
        now = time.monotonic()
        if now - self._last_data > 0.9:
            # Idle: gentle breathing shimmer instead of a frozen bar chart.
            for i in range(self.BARS):
                wave = 0.5 + 0.5 * math.sin(now * 1.4 + i * 0.38)
                self._target[i] = 0.025 + 0.045 * wave
        for i in range(self.BARS):
            target = self._target[i]
            self._current[i] += (target - self._current[i]) * 0.34
            if self._current[i] > self._peaks[i]:
                self._peaks[i] = self._current[i]
            else:
                self._peaks[i] = max(0.0, self._peaks[i] - 0.012)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt API)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        width = self.width()
        height = self.height()
        if width < 20 or height < 20:
            return

        gap = 4.0
        bar_width = max(2.4, (width - gap * (self.BARS - 1)) / self.BARS)
        baseline = height - 6
        usable = height - 16

        glow = QLinearGradient(0, 0, 0, height)
        glow.setColorAt(0.0, QColor(244, 114, 182, 0))
        glow.setColorAt(0.55, QColor(139, 92, 246, 10))
        glow.setColorAt(1.0, QColor(34, 211, 238, 20))
        painter.fillRect(self.rect(), glow)

        for i in range(self.BARS):
            value = self._current[i]
            bar_height = max(2.0, usable * value)
            x = i * (bar_width + gap)
            top = baseline - bar_height
            rect = QRectF(x, top, bar_width, bar_height)
            gradient = QLinearGradient(0, baseline, 0, baseline - usable)
            gradient.setColorAt(0.0, QColor("#22D3EE"))
            gradient.setColorAt(0.45, QColor("#8B5CF6"))
            gradient.setColorAt(1.0, QColor("#F472B6"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(gradient)
            painter.drawRoundedRect(rect, min(2.5, bar_width / 2), min(2.5, bar_width / 2))

            peak_y = baseline - usable * self._peaks[i]
            if self._peaks[i] > 0.04:
                painter.setBrush(QColor(255, 255, 255, 175))
                painter.drawRoundedRect(
                    QRectF(x, max(1.0, peak_y - 1.5), bar_width, 2.0),
                    min(1.0, bar_width / 2),
                    1.0,
                )

        line = QLinearGradient(0, 0, width, 0)
        line.setColorAt(0.0, QColor(255, 255, 255, 0))
        line.setColorAt(0.5, QColor(255, 255, 255, 26))
        line.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.setPen(QPen(line, 1))
        painter.drawLine(0, height - 2, width, height - 2)


class NavButton(QAbstractButton):
    """Sidebar navigation button with a small accent indicator."""

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setText(text)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(38)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        font = self.font()
        font.setPointSizeF(9.5)
        self.setFont(font)

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt API)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        checked = self.isChecked()
        if checked:
            background = QColor(139, 92, 246, 46)
        elif self.underMouse():
            background = QColor(255, 255, 255, 16)
        else:
            background = QColor(255, 255, 255, 0)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(background)
        painter.drawRoundedRect(rect, 10, 10)

        if checked:
            accent = QLinearGradient(0, rect.top() + 8, 0, rect.bottom() - 8)
            accent.setColorAt(0.0, QColor("#22D3EE"))
            accent.setColorAt(0.5, QColor("#8B5CF6"))
            accent.setColorAt(1.0, QColor("#F472B6"))
            painter.setBrush(accent)
            painter.drawRoundedRect(QRectF(6, rect.top() + 9, 3, rect.height() - 18), 1.5, 1.5)

        painter.setPen(QColor("#FFFFFF") if checked else QColor("#A7AFCB"))
        font = self.font()
        font.setWeight(QFont.Weight.DemiBold if checked else QFont.Weight.Normal)
        painter.setFont(font)
        painter.drawText(
            QRectF(22, 0, self.width() - 30, self.height()),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            self.text(),
        )


class TransportButton(QAbstractButton):
    """Previous/next button drawn without emoji glyphs."""

    def __init__(self, direction: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.direction = direction
        self.setFixedSize(32, 32)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Предыдущий трек" if direction == "prev" else "Следующий трек")

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt API)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        color = QColor("#FFFFFF") if self.underMouse() else QColor("#B8C0DA")
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        w, h = self.width(), self.height()
        direction = -1 if self.direction == "prev" else 1
        cx = w / 2 + (2 * -direction)
        size = 8.0
        painter.setBrush(color)
        path = QPainterPath()
        path.moveTo(cx - direction * size / 2, h / 2 - size)
        path.lineTo(cx - direction * size / 2, h / 2 + size)
        path.lineTo(cx + direction * size / 2, h / 2)
        path.closeSubpath()
        painter.drawPath(path)
        bar_x = cx + direction * (size / 2 + 2.0)
        painter.drawRoundedRect(QRectF(bar_x - 1, h / 2 - size, 2.0, size * 2), 1, 1)


class PlayButton(QAbstractButton):
    """Large gradient play/pause button."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(46, 46)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Воспроизведение / пауза")
        self._playing = False
        self._hover = False

    def set_playing(self, playing: bool) -> None:
        if self._playing != playing:
            self._playing = playing
            self.update()

    def enterEvent(self, event) -> None:  # noqa: N802 (Qt API)
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802 (Qt API)
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt API)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(1, 1, self.width() - 2, self.height() - 2)
        gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
        if self._hover:
            gradient.setColorAt(0.0, QColor("#A78BFA"))
            gradient.setColorAt(1.0, QColor("#F9A8D4"))
        else:
            gradient.setColorAt(0.0, QColor("#8B5CF6"))
            gradient.setColorAt(1.0, QColor("#F472B6"))
        painter.setPen(QPen(QColor(255, 255, 255, 45), 1))
        painter.setBrush(gradient)
        painter.drawEllipse(rect)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#0A0C17"))
        center = rect.center()
        if self._playing:
            painter.drawRoundedRect(QRectF(center.x() - 7, center.y() - 8, 4.5, 16), 1.5, 1.5)
            painter.drawRoundedRect(QRectF(center.x() + 2.5, center.y() - 8, 4.5, 16), 1.5, 1.5)
        else:
            path = QPainterPath()
            path.moveTo(center.x() - 5, center.y() - 9)
            path.lineTo(center.x() + 10, center.y())
            path.lineTo(center.x() - 5, center.y() + 9)
            path.closeSubpath()
            painter.drawPath(path)


class ToggleSwitch(QAbstractButton):
    """Small animated iOS-style switch."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(44, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._offset = 0.0
        self._animation = QVariantAnimation(self)
        self._animation.setDuration(150)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animation.valueChanged.connect(self._set_offset)
        self.toggled.connect(self._animate)

    def _set_offset(self, value) -> None:
        self._offset = float(value)
        self.update()

    def _animate(self, checked: bool) -> None:
        self._animation.stop()
        self._animation.setStartValue(self._offset)
        self._animation.setEndValue(1.0 if checked else 0.0)
        self._animation.start()

    def setChecked(self, checked: bool) -> None:  # noqa: N802 (Qt API)
        super().setChecked(checked)
        self._offset = 1.0 if checked else 0.0
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt API)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        if self.isChecked() or self._offset > 0.01:
            gradient = QLinearGradient(rect.topLeft(), rect.topRight())
            gradient.setColorAt(0.0, QColor("#8B5CF6"))
            gradient.setColorAt(1.0, QColor("#F472B6"))
            painter.setBrush(gradient)
        else:
            painter.setBrush(QColor("#3A4060"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)

        knob_x = 3 + self._offset * (rect.width() - 22)
        painter.setBrush(QColor(255, 255, 255, 38))
        painter.drawEllipse(QRectF(knob_x + 1, 4.5, 17, 17))
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(QRectF(knob_x, 3.5, 17, 17))


class BandColumn(QWidget):
    """One vertical equalizer band with a value and a frequency label."""

    valueChanged = Signal(int, int)  # index, gain

    def __init__(self, index: int, gain: float, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.index = index
        self.setMinimumWidth(19)
        self.setMaximumWidth(28)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)

        self.value_label = QLabel(self)
        self.value_label.setObjectName("BandValue")
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.value_label.setFixedHeight(13)

        self.slider = QSlider(Qt.Orientation.Vertical, self)
        self.slider.setRange(-12, 12)
        self.slider.setValue(int(round(gain)))
        self.slider.setPageStep(1)
        self.slider.setSingleStep(1)
        self.slider.setFixedHeight(118)
        self.slider.setCursor(Qt.CursorShape.PointingHandCursor)

        self.freq_label = QLabel(FREQUENCY_LABELS[index], self)
        self.freq_label.setObjectName("BandFreq")
        self.freq_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(self.value_label)
        layout.addWidget(self.slider, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.freq_label)

        self.slider.valueChanged.connect(self._on_value)
        self._update_texts(self.slider.value())

    def _on_value(self, value: int) -> None:
        self._update_texts(value)
        self.valueChanged.emit(self.index, value)

    def _update_texts(self, value: int) -> None:
        text = "0" if value == 0 else f"{value:+d}"
        self.value_label.setText(text)
        self.slider.setToolTip(f"{FREQUENCY_LABELS[self.index]} Гц · {text} дБ")
        color = "#F3F5FF" if value else "#C8CFE7"
        self.value_label.setStyleSheet(f"color: {color};")

    def set_gain(self, value: float) -> None:
        self.slider.blockSignals(True)
        self.slider.setValue(int(round(value)))
        self.slider.blockSignals(False)
        self._update_texts(self.slider.value())


class SeekSlider(QSlider):
    """Horizontal slider that jumps to the clicked position."""

    def mousePressEvent(self, event) -> None:  # noqa: N802 (Qt API)
        if event.button() == Qt.MouseButton.LeftButton and self.width() > 0:
            ratio = min(1.0, max(0.0, event.position().x() / self.width()))
            self.setValue(round(self.minimum() + ratio * (self.maximum() - self.minimum())))
        super().mousePressEvent(event)


class LoadingSplash(QWidget):
    """Shown while the Yandex Music page is warming up."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Splash")
        self._dots = 0
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.background = AuroraPanel(self)
        outer.addWidget(self.background)

        layout = QVBoxLayout(self.background)
        layout.setContentsMargins(40, 40, 40, 40)
        layout.addStretch(1)

        mark = QLabel("Я", self.background)
        mark.setObjectName("LogoMark")
        mark.setFixedSize(64, 64)
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setStyleSheet(
            "background: qlineargradient(x1:0, y1:0, x2:1, y2:1,"
            " stop:0 #8B5CF6, stop:0.55 #D946EF, stop:1 #22D3EE);"
            " border-radius: 32px; color: #FFFFFF;"
            " font-size: 26pt; font-weight: 700;"
        )
        layout.addWidget(mark, 0, Qt.AlignmentFlag.AlignHCenter)

        title = QLabel("ЯНДЕКС МУЗЫКА", self.background)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 20pt; font-weight: 700; color: #FFFFFF;")
        layout.addSpacing(18)
        layout.addWidget(title)

        subtitle = QLabel("PYTHON EDITION · ВСТРАИВАЕМЫЙ ПЛЕЕР", self.background)
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("font-size: 8pt; color: #B5ADDD;")
        layout.addSpacing(8)
        layout.addWidget(subtitle)

        self.status = QLabel("Подключаемся к music.yandex.ru", self.background)
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status.setStyleSheet("font-size: 9.5pt; color: #8F98B8; margin-top: 26px;")
        layout.addWidget(self.status)
        layout.addStretch(1)

        hint = QLabel("Первый запуск может занять несколько секунд", self.background)
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint.setStyleSheet("font-size: 8pt; color: #646D8C;")
        layout.addWidget(hint)

        self._timer = QTimer(self)
        self._timer.setInterval(400)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def _tick(self) -> None:
        if not self.isVisible():
            return
        self._dots = (self._dots + 1) % 4
        self.status.setText(
            "Подключаемся к music.yandex.ru" + "." * self._dots
        )

    def set_progress(self, percent: int) -> None:
        self.status.setText(f"Загрузка Яндекс Музыки · {percent}%")
