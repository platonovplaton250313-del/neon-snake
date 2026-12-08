"""Static UI construction for YANDEX MUSIC PYTHON."""

from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QSlider,
    QStackedWidget,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app_settings import AppSettings, EQ_PRESETS
from widgets import (
    AuroraPanel,
    BandColumn,
    ElidedLabel,
    LoadingSplash,
    NavButton,
    PlayButton,
    SeekSlider,
    ToggleSwitch,
    TransportButton,
    VisualizerWidget,
)

TOOL_BUTTON_SIZE = 32


def tool_button(
    text: str,
    tooltip: str,
    *,
    checkable: bool = False,
    width: int = TOOL_BUTTON_SIZE,
    height: int = TOOL_BUTTON_SIZE,
    object_name: str = "ToolButton",
    parent: QWidget | None = None,
) -> QPushButton:
    button = QPushButton(text, parent)
    button.setObjectName(object_name)
    button.setFixedSize(width, height)
    button.setToolTip(tooltip)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setCheckable(checkable)
    button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    return button


@dataclass
class UiParts:
    sidebar: AuroraPanel
    topbar: QFrame
    progress: QProgressBar
    stack: QStackedWidget
    splash: LoadingSplash
    web_host: QWidget
    nav_buttons: dict[str, NavButton]
    nav_group: QButtonGroup
    tabs: QTabWidget
    visualizer: VisualizerWidget
    spectrum_source: QLabel
    track_title: ElidedLabel
    track_artist: ElidedLabel
    seek: SeekSlider
    time_current: QLabel
    time_total: QLabel
    play_button: PlayButton
    prev_button: TransportButton
    next_button: TransportButton
    demo_hint: QPushButton
    eq_switch: ToggleSwitch
    eq_status: ElidedLabel
    preset_combo: QComboBox
    reset_button: QPushButton
    band_columns: list[BandColumn] = field(default_factory=list)
    preamp_slider: QSlider | None = None
    preamp_value: QLabel | None = None
    restart_button: QPushButton | None = None
    eq_hint: QLabel | None = None
    search: QLineEdit | None = None
    sidebar_button: QPushButton | None = None
    back_button: QPushButton | None = None
    forward_button: QPushButton | None = None
    reload_button: QPushButton | None = None
    zoom_button: QPushButton | None = None
    pin_button: QPushButton | None = None
    external_button: QPushButton | None = None
    menu_button: QPushButton | None = None
    card: QFrame | None = None


def build_ui(window: QMainWindow, view: QWebEngineView, settings: AppSettings) -> UiParts:
    window.setMinimumSize(1060, 700)
    central = QWidget(window)
    central.setObjectName("Root")
    window.setCentralWidget(central)
    root = QHBoxLayout(central)
    root.setContentsMargins(0, 0, 0, 0)
    root.setSpacing(0)

    sidebar, nav_buttons, nav_group, eq_parts, card, menu_button = _build_sidebar(
        window, settings
    )
    root.addWidget(sidebar)

    content = QWidget(central)
    content.setObjectName("Content")
    content_layout = QVBoxLayout(content)
    content_layout.setContentsMargins(0, 0, 0, 0)
    content_layout.setSpacing(0)
    root.addWidget(content, 1)

    topbar = _build_topbar(window, settings)
    content_layout.addWidget(topbar)

    progress = QProgressBar(content)
    progress.setObjectName("LoadProgress")
    progress.setRange(0, 100)
    progress.setValue(0)
    progress.setTextVisible(False)
    progress.setFixedHeight(2)
    progress.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    progress.hide()
    content_layout.addWidget(progress)

    stack = QStackedWidget(content)
    splash = LoadingSplash(stack)
    web_host = QWidget(stack)
    web_layout = QVBoxLayout(web_host)
    web_layout.setContentsMargins(0, 0, 0, 0)
    web_layout.setSpacing(0)
    web_layout.addWidget(view)
    stack.addWidget(splash)
    stack.addWidget(web_host)
    stack.setCurrentWidget(splash)
    content_layout.addWidget(stack, 1)

    parts = UiParts(
        sidebar=sidebar,
        topbar=topbar,
        progress=progress,
        stack=stack,
        splash=splash,
        web_host=web_host,
        nav_buttons=nav_buttons,
        nav_group=nav_group,
        card=card,
        menu_button=menu_button,
        **eq_parts,
    )
    return parts


def _build_sidebar(window: QMainWindow, settings: AppSettings):
    sidebar = AuroraPanel(window)
    sidebar.setObjectName("AuroraPanel")
    sidebar.setFixedWidth(310)
    layout = QVBoxLayout(sidebar)
    layout.setContentsMargins(18, 16, 18, 12)
    layout.setSpacing(8)

    brand_row = QHBoxLayout()
    brand_row.setSpacing(10)
    mark = QLabel("Я", sidebar)
    mark.setObjectName("LogoMark")
    mark.setFixedSize(38, 38)
    mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
    brand_row.addWidget(mark)

    brand_text = QVBoxLayout()
    brand_text.setSpacing(0)
    name = QLabel("ЯНДЕКС МУЗЫКА", sidebar)
    name.setObjectName("BrandName")
    name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
    subtitle = QLabel("PYTHON EDITION", sidebar)
    subtitle.setObjectName("BrandSub")
    font = subtitle.font()
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.6)
    subtitle.setFont(font)
    brand_text.addWidget(name)
    brand_text.addWidget(subtitle)
    brand_row.addLayout(brand_text, 1)

    menu_button = tool_button("⚙", "Настройки приложения", width=30, height=30, parent=sidebar)
    brand_row.addWidget(menu_button, 0, Qt.AlignmentFlag.AlignTop)
    layout.addLayout(brand_row)
    layout.addSpacing(4)

    caption = QLabel("РАЗДЕЛЫ", sidebar)
    caption.setObjectName("SectionCaption")
    layout.addWidget(caption)

    nav_group = QButtonGroup(sidebar)
    nav_group.setExclusive(True)
    nav_buttons: dict[str, NavButton] = {}
    nav_layout = QVBoxLayout()
    nav_layout.setSpacing(3)
    for key, text in (
        ("home", "Главная"),
        ("collection", "Коллекция"),
        ("books", "Книги и подкасты"),
        ("demo", "Демо и эквалайзер"),
    ):
        button = NavButton(text, sidebar)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        nav_group.addButton(button)
        nav_layout.addWidget(button)
        nav_buttons[key] = button
    nav_buttons["home"].setChecked(True)
    layout.addLayout(nav_layout)
    layout.addStretch(1)

    card = QFrame(sidebar)
    card.setObjectName("GlassCard")
    card_layout = QVBoxLayout(card)
    card_layout.setContentsMargins(8, 6, 8, 8)
    card_layout.setSpacing(0)
    tabs = QTabWidget(card)
    tabs.setDocumentMode(True)
    tabs.setUsesScrollButtons(False)
    tabs.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    visualizer, spectrum_source, track_title, track_artist, seek, time_current, time_total, play_button, prev_button, next_button, demo_hint = _build_player_tab(tabs)
    eq_widget, eq_parts = _build_eq_tab(tabs, settings)
    tabs.addTab(_wrap(visualizer, spectrum_source, track_title, track_artist, seek, time_current, time_total, play_button, prev_button, next_button, demo_hint), "ПЛЕЕР")
    tabs.addTab(eq_widget, "ЭКВАЛАЙЗЕР")
    card_layout.addWidget(tabs)
    layout.addWidget(card)

    footer = QLabel("PySide 6 · Qt WebEngine · локальный профиль", sidebar)
    footer.setObjectName("SourceLabel")
    footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
    layout.addWidget(footer)

    eq_parts.update(
        {
            "tabs": tabs,
            "visualizer": visualizer,
            "spectrum_source": spectrum_source,
            "track_title": track_title,
            "track_artist": track_artist,
            "seek": seek,
            "time_current": time_current,
            "time_total": time_total,
            "play_button": play_button,
            "prev_button": prev_button,
            "next_button": next_button,
            "demo_hint": demo_hint,
        }
    )
    return sidebar, nav_buttons, nav_group, eq_parts, card, menu_button


def _wrap(*widgets) -> QWidget:
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(8, 8, 8, 8)
    layout.setSpacing(7)

    visualizer, spectrum_source, track_title, track_artist, seek, time_current, time_total, play_button, prev_button, next_button, demo_hint = widgets

    source_row = QHBoxLayout()
    source_row.setSpacing(4)
    caption = QLabel("СПЕКТР", page)
    caption.setObjectName("SectionCaption")
    source_row.addWidget(caption)
    source_row.addStretch(1)
    source_row.addWidget(spectrum_source)
    layout.addWidget(visualizer)
    layout.addLayout(source_row)
    layout.addWidget(track_title)
    layout.addWidget(track_artist)
    layout.addWidget(seek)

    times = QHBoxLayout()
    times.setContentsMargins(0, 0, 0, 0)
    times.addWidget(time_current)
    times.addStretch(1)
    times.addWidget(time_total)
    layout.addLayout(times)

    controls = QHBoxLayout()
    controls.setContentsMargins(0, 2, 0, 0)
    controls.setSpacing(12)
    controls.addStretch(1)
    controls.addWidget(prev_button)
    controls.addWidget(play_button)
    controls.addWidget(next_button)
    controls.addStretch(1)
    layout.addLayout(controls)
    layout.addWidget(demo_hint)
    return page


def _build_player_tab(parent: QWidget):
    visualizer = VisualizerWidget(parent)
    spectrum_source = QLabel("ожидание", parent)
    spectrum_source.setObjectName("SpectrumSource")
    spectrum_source.setToolTip("Источник данных визуализатора")

    track_title = ElidedLabel("Ничего не играет", parent)
    track_title.setObjectName("TrackTitle")
    track_artist = ElidedLabel("Откройте трек или демо-режим", parent)
    track_artist.setObjectName("TrackArtist")

    seek = SeekSlider(Qt.Orientation.Horizontal, parent)
    seek.setObjectName("SeekSlider")
    seek.setRange(0, 1000)
    seek.setValue(0)
    seek.setFixedHeight(16)
    seek.setEnabled(False)
    seek.setToolTip("Перемотка трека")

    time_current = QLabel("0:00", parent)
    time_current.setObjectName("TimeLabel")
    time_total = QLabel("0:00", parent)
    time_total.setObjectName("TimeLabel")

    play_button = PlayButton(parent)
    prev_button = TransportButton("prev", parent)
    next_button = TransportButton("next", parent)

    demo_hint = QPushButton("Включить демо-трек", parent)
    demo_hint.setObjectName("GhostButton")
    demo_hint.setCursor(Qt.CursorShape.PointingHandCursor)
    demo_hint.setFixedHeight(25)
    demo_hint.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    return (
        visualizer,
        spectrum_source,
        track_title,
        track_artist,
        seek,
        time_current,
        time_total,
        play_button,
        prev_button,
        next_button,
        demo_hint,
    )


def _build_eq_tab(parent: QWidget, settings: AppSettings):
    page = QWidget(parent)
    layout = QVBoxLayout(page)
    layout.setContentsMargins(8, 8, 8, 8)
    layout.setSpacing(6)

    top = QHBoxLayout()
    top.setSpacing(8)
    eq_switch = ToggleSwitch(page)
    eq_switch.blockSignals(True)
    eq_switch.setChecked(settings.eq_enabled)
    eq_switch.blockSignals(False)
    eq_switch.setToolTip("Включить реальную обработку звука")
    eq_status = ElidedLabel("Ожидание страницы", page)
    eq_status.setObjectName("EqStatus")
    eq_status.setToolTip("Состояние эквалайзера")
    top.addWidget(eq_switch, 0, Qt.AlignmentFlag.AlignTop)
    top.addWidget(eq_status, 1)
    layout.addLayout(top)

    preset_row = QHBoxLayout()
    preset_row.setSpacing(6)
    preset_combo = QComboBox(page)
    preset_combo.addItems(list(EQ_PRESETS.keys()) + ["Свой"])
    preset = settings.eq_preset if settings.eq_preset in EQ_PRESETS else "Свой"
    preset_combo.setCurrentText(preset)
    preset_combo.setFixedHeight(27)
    preset_combo.setToolTip("Готовые настройки эквалайзера")
    reset_button = QPushButton("СБРОС", page)
    reset_button.setObjectName("GhostButton")
    reset_button.setToolTip("Обнулить все полосы и предусиление")
    reset_button.setFixedHeight(27)
    reset_button.setCursor(Qt.CursorShape.PointingHandCursor)
    reset_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    preset_row.addWidget(preset_combo, 1)
    preset_row.addWidget(reset_button)
    layout.addLayout(preset_row)

    bands_row = QHBoxLayout()
    bands_row.setContentsMargins(2, 0, 2, 0)
    bands_row.setSpacing(2)
    band_columns: list[BandColumn] = []
    for index, gain in enumerate(settings.eq_gains):
        column = BandColumn(index, gain, page)
        band_columns.append(column)
        bands_row.addWidget(column, 1)
    layout.addLayout(bands_row)

    preamp_top = QHBoxLayout()
    preamp_caption = QLabel("ПРЕДУСИЛЕНИЕ", page)
    preamp_caption.setObjectName("SectionCaption")
    preamp_text = (
        "0.0 дБ"
        if abs(settings.eq_preamp) < 0.05
        else f"{settings.eq_preamp:+.1f} дБ"
    )
    preamp_value = QLabel(preamp_text, page)
    preamp_value.setObjectName("BandValue")
    preamp_top.addWidget(preamp_caption)
    preamp_top.addStretch(1)
    preamp_top.addWidget(preamp_value)
    layout.addLayout(preamp_top)

    preamp_slider = QSlider(Qt.Orientation.Horizontal, page)
    preamp_slider.setRange(-90, 90)
    preamp_slider.setValue(int(round(settings.eq_preamp * 10)))
    preamp_slider.setFixedHeight(14)
    preamp_slider.setToolTip("Компенсация усиления: от -9 до +9 дБ")
    layout.addWidget(preamp_slider)

    restart_button = QPushButton("Перезапустить трек с эквалайзером", page)
    restart_button.setObjectName("AccentButton")
    restart_button.setCursor(Qt.CursorShape.PointingHandCursor)
    restart_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    restart_button.hide()
    layout.addWidget(restart_button)

    eq_hint = QLabel(
        "Обрабатывает звук только внутри этого окна. Настройки сохраняются.",
        page,
    )
    eq_hint.setObjectName("EqHint")
    eq_hint.setWordWrap(True)
    layout.addWidget(eq_hint)

    parts = {
        "eq_switch": eq_switch,
        "eq_status": eq_status,
        "preset_combo": preset_combo,
        "reset_button": reset_button,
        "band_columns": band_columns,
        "preamp_slider": preamp_slider,
        "preamp_value": preamp_value,
        "restart_button": restart_button,
        "eq_hint": eq_hint,
    }
    return page, parts


def _build_topbar(window: QMainWindow, settings: AppSettings) -> QFrame:
    topbar = QFrame(window)
    topbar.setObjectName("TopBar")
    topbar.setFixedHeight(54)
    layout = QHBoxLayout(topbar)
    layout.setContentsMargins(12, 0, 12, 0)
    layout.setSpacing(7)

    # The buttons are wired in MainWindow after construction.
    return topbar


def populate_topbar(parts: UiParts, topbar: QFrame, parent: QMainWindow, settings: AppSettings) -> None:
    layout = topbar.layout()
    assert layout is not None
    sidebar_button = tool_button("☰", "Скрыть или показать боковую панель (Ctrl+B)", checkable=True, parent=topbar)
    back_button = tool_button("‹", "Назад (Alt+←)", parent=topbar)
    forward_button = tool_button("›", "Вперёд (Alt+→)", parent=topbar)
    reload_button = tool_button("⟳", "Обновить страницу (F5)", parent=topbar)

    search = QLineEdit(topbar)
    search.setObjectName("SearchField")
    search.setPlaceholderText("Поиск в Яндекс Музыке")
    search.setClearButtonEnabled(True)
    search.setMinimumWidth(180)
    search.setMaximumWidth(620)
    search.setFixedHeight(32)
    search.setToolTip("Введите запрос и нажмите Enter")

    zoom_button = tool_button("100%", "Сбросить масштаб (Ctrl+0)", width=52, height=30, object_name="GhostButton", parent=topbar)
    pin_button = tool_button("TOP", "Поверх всех окон", checkable=True, width=45, parent=topbar)
    external_button = tool_button("↗", "Открыть текущую страницу в браузере", parent=topbar)

    for button in (sidebar_button, back_button, forward_button, reload_button):
        layout.addWidget(button)
    layout.addWidget(search, 1)
    layout.addStretch(1)
    layout.addWidget(zoom_button)
    layout.addWidget(pin_button)
    layout.addWidget(external_button)

    parts.search = search
    parts.sidebar_button = sidebar_button
    parts.back_button = back_button
    parts.forward_button = forward_button
    parts.reload_button = reload_button
    parts.zoom_button = zoom_button
    parts.pin_button = pin_button
    parts.external_button = external_button
