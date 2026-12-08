"""Main window of YANDEX MUSIC PYTHON."""

from __future__ import annotations

import json
import logging
from urllib.parse import quote

from PySide6.QtCore import QByteArray, QTimer, QUrl, QUrlQuery, Qt
from PySide6.QtGui import QColor, QDesktopServices, QGuiApplication, QIcon, QKeySequence, QShortcut
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEngineSettings
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from app_settings import (
    APP_NAME,
    ASSETS_DIR,
    DATA_DIR,
    EQ_BANDS,
    EQ_PRESETS,
    WEB_CACHE_DIR,
    WEB_PROFILE_DIR,
    WINDOW_TITLE,
    YANDEX_URL,
    AppSettings,
)
from demo_server import DemoServer
from web_bridge import BRIDGE_NAME, JsBridge, MusicPage, MusicView, make_profile
from widgets import (
    APP_STYLESHEET,
    GREEN,
    MUTED,
    RED,
)
from ui_parts import build_ui, populate_topbar

log = logging.getLogger("ymusic.window")

SEARCH_URL = "https://music.yandex.ru/search"
COLLECTION_URL = "https://music.yandex.ru/collection"
BOOKS_URL = "https://music.yandex.ru/non-music"
ICON_PATH = ASSETS_DIR / "ymusic.ico"

ERROR_PAGE = """<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8"><title>Нет подключения</title>
<style>
  html,body{height:100%;margin:0;background:radial-gradient(60% 60% at 20% 10%,rgba(139,92,246,.35),transparent),#070912;
  color:#f3f5ff;font-family:'Segoe UI',sans-serif;display:grid;place-items:center}
  .card{max-width:470px;margin:24px;padding:36px;border:1px solid rgba(255,255,255,.1);border-radius:22px;
  background:rgba(17,21,39,.74);text-align:center;box-shadow:0 30px 80px rgba(0,0,0,.4)}
  .mark{width:58px;height:58px;line-height:58px;margin:0 auto 18px;border-radius:19px;font-size:26px;font-weight:700;
  background:linear-gradient(135deg,#8b5cf6,#f472b6,#22d3ee);color:#0a0c17}
  h1{margin:0 0 10px;font-size:24px;letter-spacing:-.02em}
  p{margin:0 0 22px;color:#98a1c2;font-size:14px;line-height:1.6}
  a{display:inline-block;padding:11px 20px;border-radius:10px;text-decoration:none;color:#fff;
  background:linear-gradient(135deg,#8b5cf6,#d946ef);font-weight:600;font-size:13px}
  .hint{margin-top:18px;color:#697291;font-size:11px}
</style></head><body>
<div class="card">
  <div class="mark">Я</div>
  <h1>Нет подключения</h1>
  <p>Не удалось загрузить Яндекс Музыку. Проверьте интернет и попробуйте ещё раз.</p>
  <a href="https://music.yandex.ru/">Повторить</a>
  <div class="hint">Если сеть работает, проверьте настройки прокси или VPN.</div>
</div>
</body></html>"""


def fmt_time(seconds: float) -> str:
    try:
        total = int(max(0.0, float(seconds)))
    except (TypeError, ValueError):
        total = 0
    return f"{total // 60}:{total % 60:02d}"


class PopupWindow(QMainWindow):
    """In-app window for Yandex Passport and other popup pages."""

    def __init__(self, page: MusicPage, owner: "MainWindow") -> None:
        super().__init__(owner)
        self.owner = owner
        self._auth_seen = False
        self._finished = False
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setWindowTitle("Вход в Яндекс Музыку")
        if ICON_PATH.exists():
            self.setWindowIcon(QIcon(str(ICON_PATH)))
        self.resize(980, 760)
        self.setMinimumSize(620, 480)

        view = MusicView(self)
        view.setPage(page)
        _configure_view(view)
        page.setBackgroundColor(QColor("#070912"))
        page.popupRequested.connect(owner.open_popup)
        page.windowCloseRequested.connect(self.close)
        page.urlChanged.connect(self._on_url)
        page.titleChanged.connect(self._on_title)
        page.loadFinished.connect(lambda ok: log.debug("Popup load: %s %s", ok, page.url().toString()))

        container = QWidget(self)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(view)
        self.setCentralWidget(container)
        self.view = view
        self.page = page

        # Each popup gets its own bridge so it cannot overwrite the player state.
        self.channel = QWebChannel(self)
        self.bridge = JsBridge(self)
        self.channel.registerObject(BRIDGE_NAME, self.bridge)
        page.setWebChannel(self.channel)

    def _on_title(self, title: str) -> None:
        if title:
            self.setWindowTitle(f"{title} · {WINDOW_TITLE}")

    def _on_url(self, url: QUrl) -> None:
        host = (url.host() or "").lower()
        if any(token in host for token in ("passport", "sso", "oauth", "captcha", "id.yandex")):
            self._auth_seen = True
        elif self._auth_seen and host.startswith("music.yandex."):
            QTimer.singleShot(700, self._complete)

    def _complete(self) -> None:
        if self._finished:
            return
        self._finished = True
        self.owner.reload_after_login()
        self.close()

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt API)
        if self._auth_seen and not self._finished:
            self._finished = True
            QTimer.singleShot(450, self.owner.reload_after_login)
        super().closeEvent(event)


def _configure_view(view: MusicView) -> None:
    settings = view.settings()
    settings.setAttribute(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False)
    settings.setAttribute(QWebEngineSettings.WebAttribute.FullScreenSupportEnabled, True)
    settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptCanOpenWindows, True)
    settings.setAttribute(QWebEngineSettings.WebAttribute.ScrollAnimatorEnabled, True)
    settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
    settings.setAttribute(QWebEngineSettings.WebAttribute.DnsPrefetchEnabled, True)


class MainWindow(QMainWindow):
    def __init__(
        self,
        settings: AppSettings | None = None,
        start_demo: bool = False,
        start_url: str | None = None,
    ) -> None:
        super().__init__()
        app = QApplication.instance()
        if app is not None and not app.styleSheet():
            app.setStyleSheet(APP_STYLESHEET)
        self.settings = settings or AppSettings.load()
        self._start_demo_requested = start_demo or bool(self.settings.demo_on_start)
        self._start_url = start_url
        self._first_load = True
        self._bridge_ready = False
        self._seeking = False
        self._duration = 0.0
        self._position = 0.0
        self._last_state: dict = {}
        self._showing_error = False
        self._titlebar_styled = False
        self._fullscreen_restore: tuple[bool, bool] | None = None
        self._popups: set[PopupWindow] = set()
        self._closing = False
        self._demo_url = ""
        self._last_eq_code = ""
        self._last_page_for_save = ""

        self.setWindowTitle(WINDOW_TITLE)
        if ICON_PATH.exists():
            self.setWindowIcon(QIcon(str(ICON_PATH)))

        self.profile = make_profile(self, WEB_PROFILE_DIR, WEB_CACHE_DIR)
        self.page = MusicPage(self.profile, self)
        self.channel = QWebChannel(self)
        self.bridge = JsBridge(self)
        self.channel.registerObject(BRIDGE_NAME, self.bridge)
        self.page.setWebChannel(self.channel)
        self.page.setBackgroundColor(QColor("#070912"))

        self.view = MusicView(self)
        self.view.setPage(self.page)
        _configure_view(self.view)
        self.demo_server = DemoServer()

        self.ui = build_ui(self, self.view, self.settings)
        populate_topbar(self.ui, self.ui.topbar, self, self.settings)
        self._apply_initial_ui_state()
        self._restore_window_geometry()
        self._connect_signals()
        self._create_shortcuts()

        saved_zoom = min(1.6, max(0.6, float(self.settings.zoom or 1.0)))
        self.view.setZoomFactor(saved_zoom)

        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(650)
        self._save_timer.timeout.connect(self._quiet_save)

        QTimer.singleShot(50, self._initial_load)

    # ------------------------------------------------------------------ UI
    def _apply_initial_ui_state(self) -> None:
        ui = self.ui
        assert ui.search is not None and ui.pin_button is not None
        assert ui.sidebar_button is not None and ui.zoom_button is not None

        ui.search.setPlaceholderText("Поиск в Яндекс Музыке")
        ui.sidebar_button.setChecked(self.settings.sidebar_visible)
        ui.sidebar.setVisible(self.settings.sidebar_visible)
        ui.pin_button.blockSignals(True)
        ui.pin_button.setChecked(self.settings.topmost)
        ui.pin_button.blockSignals(False)
        ui.zoom_button.setText(f"{round(self.settings.zoom * 100)}%")
        ui.eq_status.setText("Ожидание страницы")
        self._style_eq_status(MUTED)
        ui.preamp_value.setText(self._preamp_text(self.settings.eq_preamp))
        ui.restart_button.hide()
        ui.demo_hint.show()
        ui.seek.setEnabled(False)
        self._update_nav_for_url(QUrl(YANDEX_URL))
        self.ui.back_button.setEnabled(False)
        self.ui.forward_button.setEnabled(False)

    def _restore_window_geometry(self) -> None:
        restored = False
        if self.settings.geometry:
            try:
                data = QByteArray.fromBase64(self.settings.geometry.encode("ascii"))
                restored = self.restoreGeometry(data)
            except Exception:
                restored = False
        if not restored:
            screen = QGuiApplication.primaryScreen()
            if screen is not None:
                available = screen.availableGeometry()
                width = min(1440, max(1060, available.width() - 100))
                height = min(920, max(700, available.height() - 80))
                self.resize(width, height)
                frame = self.frameGeometry()
                frame.moveCenter(available.center())
                self.move(frame.topLeft())
            else:
                self.resize(1440, 900)
        if self.settings.maximized:
            self.showMaximized()

    def _connect_signals(self) -> None:
        ui, bridge, page = self.ui, self.bridge, self.page
        bridge.stateChanged.connect(self.on_state)
        bridge.spectrumChanged.connect(self.on_spectrum)
        bridge.statusChanged.connect(self.on_eq_status)
        bridge.connected.connect(self.on_bridge_ready)
        bridge.uiAction.connect(self.on_ui_action)

        page.popupRequested.connect(self.open_popup)
        page.loadStarted.connect(self.on_load_started)
        page.loadProgress.connect(self.on_load_progress)
        page.loadFinished.connect(self.on_load_finished)
        page.urlChanged.connect(self.on_url_changed)
        page.fullScreenRequested.connect(self.on_fullscreen_request)
        page.renderProcessTerminated.connect(self.on_render_terminated)

        ui.play_button.clicked.connect(self.toggle_playback)
        ui.prev_button.clicked.connect(self.previous_track)
        ui.next_button.clicked.connect(self.next_track)
        ui.demo_hint.clicked.connect(self.show_demo)
        ui.seek.sliderPressed.connect(self.on_seek_pressed)
        ui.seek.sliderReleased.connect(self.on_seek_released)
        ui.seek.valueChanged.connect(self.on_seek_value)

        ui.eq_switch.toggled.connect(self.on_eq_toggled)
        ui.preset_combo.currentTextChanged.connect(self.on_preset_changed)
        ui.reset_button.clicked.connect(self.reset_eq)
        ui.preamp_slider.valueChanged.connect(self.on_preamp_changed)
        ui.restart_button.clicked.connect(self.restart_eq)
        for column in ui.band_columns:
            column.valueChanged.connect(self.on_band_changed)

        assert ui.search is not None and ui.back_button is not None
        assert ui.forward_button is not None and ui.reload_button is not None
        assert ui.external_button is not None and ui.zoom_button is not None
        assert ui.pin_button is not None and ui.sidebar_button is not None
        assert ui.menu_button is not None
        ui.search.returnPressed.connect(self.search_now)
        ui.back_button.clicked.connect(self.view.back)
        ui.forward_button.clicked.connect(self.view.forward)
        ui.reload_button.clicked.connect(self.view.reload)
        ui.zoom_button.clicked.connect(self.reset_zoom)
        ui.pin_button.toggled.connect(self.set_pinned)
        ui.external_button.clicked.connect(self.open_in_browser)
        ui.sidebar_button.toggled.connect(self.set_sidebar_visible)
        ui.menu_button.clicked.connect(self.show_app_menu)
        for key, button in ui.nav_buttons.items():
            button.clicked.connect(lambda _checked=False, k=key: self.navigate_section(k))

    def _create_shortcuts(self) -> None:
        bindings = (
            ("F5", self.view.reload),
            ("Ctrl+R", self.view.reload),
            ("Alt+Left", self.view.back),
            ("Alt+Right", self.view.forward),
            ("Ctrl+K", self.focus_search),
            ("Ctrl+L", self.focus_search),
            ("Ctrl+B", self.toggle_sidebar_shortcut),
            ("Ctrl+=", lambda: self.change_zoom(1.1)),
            ("Ctrl++", lambda: self.change_zoom(1.1)),
            ("Ctrl+-", lambda: self.change_zoom(1 / 1.1)),
            ("Ctrl+0", self.reset_zoom),
            ("Ctrl+Q", self.close),
        )
        for keys, handler in bindings:
            shortcut = QShortcut(QKeySequence(keys), self)
            shortcut.activated.connect(handler)

    # ---------------------------------------------------------------- boot
    def _initial_load(self) -> None:
        if self._start_url:
            self.load_url(self._start_url)
        elif self._start_demo_requested:
            self.show_demo()
        elif self.settings.last_page.startswith("https://music.yandex."):
            self.load_url(self.settings.last_page)
        else:
            self.load_url(YANDEX_URL)

    # ------------------------------------------------------------- window
    def showEvent(self, event) -> None:  # noqa: N802 (Qt API)
        super().showEvent(event)
        if not self._titlebar_styled:
            from win32_utils import style_titlebar

            style_titlebar(int(self.winId()))
            self._titlebar_styled = True
        if self.settings.topmost:
            from win32_utils import set_topmost

            set_topmost(int(self.winId()), True)

    def closeEvent(self, event) -> None:  # noqa: N802 (Qt API)
        if self._closing:
            event.accept()
            return
        self._closing = True
        self._remember_state()
        self.settings.save()
        for popup in list(self._popups):
            popup.close()
        self.demo_server.stop()
        log.info("Application closing")
        super().closeEvent(event)

    def shutdown(self) -> None:
        self.demo_server.stop()
        for popup in list(self._popups):
            popup.close()

    def _remember_state(self) -> None:
        try:
            self.settings.geometry = bytes(self.saveGeometry().toBase64()).decode("ascii")
            self.settings.maximized = self.isMaximized()
            self.settings.zoom = round(float(self.view.zoomFactor()), 2)
            if self._fullscreen_restore is None:
                self.settings.sidebar_visible = self.ui.sidebar.isVisible()
            current = self.page.url()
            if current.scheme() in ("http", "https") and current.host().startswith(
                "music.yandex."
            ):
                self.settings.last_page = current.toString()
        except Exception:
            log.exception("Could not collect window state")

    def _schedule_save(self) -> None:
        self._save_timer.start()

    def _quiet_save(self) -> None:
        try:
            self.settings.save()
        except Exception:
            log.exception("Could not save settings")

    # ---------------------------------------------------------- navigation
    def load_url(self, url: str | QUrl) -> None:
        target = QUrl(url) if isinstance(url, str) else url
        if target.isEmpty() or not target.isValid():
            log.warning("Ignoring invalid URL: %r", url)
            return
        self.ui.progress.setValue(0)
        self.ui.progress.show()
        self.page.load(target)

    def _is_demo_url(self, url: QUrl) -> bool:
        return bool(
            self._demo_url
            and url.host() in ("127.0.0.1", "localhost")
            and url.port() == QUrl(self._demo_url).port()
        )

    def show_demo(self) -> None:
        try:
            if not self._demo_url:
                self._demo_url = self.demo_server.start()
            self.load_url(self._demo_url)
            self.ui.tabs.setCurrentIndex(0)
        except Exception as exc:
            log.exception("Demo server failed")
            QMessageBox.warning(
                self,
                APP_NAME,
                "Не удалось запустить демо-режим.\n\n"
                f"{exc}\n\nПроверьте, что файлы demo.html и demo.wav есть в папке assets.",
            )

    def navigate_section(self, key: str) -> None:
        if key == "home":
            self.load_url(YANDEX_URL)
        elif key == "collection":
            self.load_url(COLLECTION_URL)
        elif key == "books":
            self.load_url(BOOKS_URL)
        elif key == "demo":
            self.show_demo()
        self._set_active_nav(key)

    def _set_active_nav(self, key: str) -> None:
        for name, button in self.ui.nav_buttons.items():
            button.setChecked(name == key)

    def _update_nav_for_url(self, url: QUrl) -> None:
        host = (url.host() or "").lower()
        path = url.path() or "/"
        if self._is_demo_url(url) or host in ("127.0.0.1", "localhost"):
            self._set_active_nav("demo")
        elif host.startswith("music.yandex."):
            if path.startswith("/collection"):
                self._set_active_nav("collection")
            elif path.startswith("/non-music"):
                self._set_active_nav("books")
            else:
                self._set_active_nav("home")
        elif host.startswith(("passport", "sso", "oauth")):
            self._set_active_nav("home")

    def focus_search(self) -> None:
        if self.ui.search is not None:
            self.ui.search.setFocus(Qt.FocusReason.ShortcutFocusReason)
            self.ui.search.selectAll()

    def search_now(self) -> None:
        assert self.ui.search is not None
        text = self.ui.search.text().strip()
        if not text:
            self.ui.search.setFocus()
            return
        if text.startswith(("http://", "https://")):
            self.load_url(text)
        else:
            self.load_url(f"{SEARCH_URL}?text={quote(text)}")
        self.ui.search.clearFocus()

    def toggle_sidebar_shortcut(self) -> None:
        assert self.ui.sidebar_button is not None
        self.ui.sidebar_button.setChecked(not self.ui.sidebar_button.isChecked())

    def set_sidebar_visible(self, visible: bool) -> None:
        self.ui.sidebar.setVisible(visible)
        if self.ui.sidebar_button.isChecked() != visible:
            self.ui.sidebar_button.blockSignals(True)
            self.ui.sidebar_button.setChecked(visible)
            self.ui.sidebar_button.blockSignals(False)
        self.settings.sidebar_visible = visible
        self._schedule_save()

    def set_pinned(self, enabled: bool) -> None:
        from win32_utils import set_topmost

        self.settings.topmost = enabled
        set_topmost(int(self.winId()), enabled)
        self._schedule_save()

    def change_zoom(self, factor: float) -> None:
        current = float(self.view.zoomFactor())
        target = min(1.6, max(0.6, round(current * factor, 3)))
        self.view.setZoomFactor(target)
        self.settings.zoom = round(target, 2)
        self.ui.zoom_button.setText(f"{round(target * 100)}%")
        self._schedule_save()

    def reset_zoom(self) -> None:
        self.view.setZoomFactor(1.0)
        self.settings.zoom = 1.0
        self.ui.zoom_button.setText("100%")
        self._schedule_save()

    def open_in_browser(self) -> None:
        url = self.page.url()
        if url.scheme() not in ("http", "https"):
            url = QUrl(YANDEX_URL)
        QDesktopServices.openUrl(url)

    def open_data_folder(self) -> None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(DATA_DIR)))

    # ----------------------------------------------------------- page state
    def on_url_changed(self, url: QUrl) -> None:
        self._update_nav_for_url(url)
        self._update_history_buttons()
        if url.scheme() in ("http", "https") and url.host().startswith(
            "music.yandex."
        ):
            self.settings.last_page = url.toString()
            self._schedule_save()
        assert self.ui.search is not None
        if url.path().startswith("/search") and not self.ui.search.hasFocus():
            from urllib.parse import unquote

            value = QUrlQuery(url).queryItemValue("text")
            self.ui.search.setText(unquote(value)[:200] if value else "")

    def _update_history_buttons(self) -> None:
        try:
            history = self.page.history()
            self.ui.back_button.setEnabled(history.canGoBack())
            self.ui.forward_button.setEnabled(history.canGoForward())
        except Exception:
            pass

    def on_load_started(self) -> None:
        self.ui.progress.setValue(0)
        self.ui.progress.show()
        self._update_history_buttons()

    def on_load_progress(self, value: int) -> None:
        if value < 100:
            self.ui.progress.show()
        self.ui.progress.setValue(value)
        if self._first_load:
            self.ui.splash.set_progress(value)

    def on_load_finished(self, ok: bool) -> None:
        self.ui.progress.setValue(100)
        QTimer.singleShot(350, self.ui.progress.hide)
        self._update_history_buttons()
        if self._showing_error:
            self._showing_error = False
            self.ui.stack.setCurrentWidget(self.ui.web_host)
            return
        if ok:
            self._first_load = False
            if self.ui.stack.currentWidget() is not self.ui.web_host:
                self.ui.stack.setCurrentWidget(self.ui.web_host)
            QTimer.singleShot(700, self.sync_eq_to_page)
            log.info("Page loaded: %s", self.page.url().toString())
        else:
            log.warning("Page failed to load: %s", self.page.url().toString())
            if self._first_load:
                self._show_error_page()

    def _show_error_page(self) -> None:
        if self._showing_error:
            return
        self._showing_error = True
        self.page.setHtml(ERROR_PAGE, QUrl(YANDEX_URL))
        self.ui.stack.setCurrentWidget(self.ui.web_host)

    def on_fullscreen_request(self, request) -> None:
        try:
            request.accept()
            enabled = bool(request.toggleOn())
        except Exception:
            log.exception("Fullscreen request failed")
            return
        log.info("Fullscreen request: %s", "enter" if enabled else "exit")
        if enabled:
            if self._fullscreen_restore is None:
                self._fullscreen_restore = (self.ui.sidebar.isVisible(), self.isMaximized())
            self.ui.sidebar.hide()
            self.ui.topbar.hide()
            self.ui.progress.hide()
            self.showFullScreen()
        else:
            restore = self._fullscreen_restore
            self._fullscreen_restore = None
            self.showNormal()
            visible = self.settings.sidebar_visible
            self.ui.sidebar.setVisible(visible)
            if self.ui.sidebar_button is not None:
                self.ui.sidebar_button.blockSignals(True)
                self.ui.sidebar_button.setChecked(visible)
                self.ui.sidebar_button.blockSignals(False)
            self.ui.topbar.show()
            if restore is not None and restore[1]:
                self.showMaximized()

    def on_render_terminated(self, status, exit_code: int) -> None:
        log.error("Web render process terminated: %s (%s)", status, exit_code)
        QMessageBox.critical(
            self,
            APP_NAME,
            "Веб-движок неожиданно остановился.\n\n"
            "Приложение попробует перезагрузить страницу. "
            "Если это повторяется, перезапустите программу.",
        )
        QTimer.singleShot(200, self.view.reload)

    # --------------------------------------------------------------- popups
    def open_popup(self, page: MusicPage) -> None:
        popup = PopupWindow(page, self)
        self._popups.add(popup)
        popup.destroyed.connect(lambda *_: self._popups.discard(popup))
        popup.show()
        popup.raise_()
        popup.activateWindow()

    def reload_after_login(self) -> None:
        log.info("Reloading the main page after sign-in")
        self.page.reload()

    # ----------------------------------------------------------------- menu
    def show_app_menu(self) -> None:
        from PySide6.QtCore import QPoint
        from PySide6.QtWidgets import QMenu

        assert self.ui.menu_button is not None
        menu = QMenu(self)
        menu.addAction("Демо-режим", self.show_demo)
        menu.addAction("Открыть в браузере", self.open_in_browser)
        menu.addAction("Открыть папку данных", self.open_data_folder)
        menu.addSeparator()
        menu.addAction("Сбросить масштаб", self.reset_zoom)
        menu.addAction("Горячие клавиши", self.show_hotkeys)
        menu.addAction("О программе", self.show_about)
        menu.addSeparator()
        menu.addAction("Выход", self.close)
        below = self.ui.menu_button.mapToGlobal(
            QPoint(0, self.ui.menu_button.height() + 6)
        )
        menu.exec(below)

    def show_hotkeys(self) -> None:
        QMessageBox.information(
            self,
            "Горячие клавиши",
            "<b>F5 / Ctrl+R</b> — обновить страницу<br>"
            "<b>Alt+← / Alt+→</b> — назад / вперёд<br>"
            "<b>Ctrl+K / Ctrl+L</b> — поиск<br>"
            "<b>Ctrl+B</b> — скрыть или показать панель<br>"
            "<b>Ctrl+= / Ctrl+- / Ctrl+0</b> — масштаб<br>"
            "<b>Пробел</b> — пауза, когда фокус на странице<br>"
            "<b>Ctrl+← / Ctrl+→</b> — предыдущий / следующий трек<br>"
            "<b>Ctrl+Q</b> — выход",
        )

    def show_about(self) -> None:
        QMessageBox.about(
            self,
            "О программе",
            f"<h3>{APP_NAME}</h3>"
            "<p>Полноценный веб-плеер Яндекс Музыки в отдельном окне "
            "с анимированным интерфейсом, настоящим десятиполосным "
            "эквалайзером и живым спектром.</p>"
            "<p>Приложение использует официальный веб-сервис "
            "music.yandex.ru и не является продуктом Яндекса.</p>"
            "<p style='color:#8b93b5'>PySide6 · Qt WebEngine · Python<br>"
            "Демо-трек и эквалайзер работают локально.</p>",
        )

    # ------------------------------------------------------------- playback
    @staticmethod
    def _fmt_time(seconds: float) -> str:
        return fmt_time(seconds)

    def _run_js(self, script: str, callback=None) -> None:
        try:
            if callback is None:
                self.page.runJavaScript(script)
            else:
                self.page.runJavaScript(script, callback)
        except Exception:
            log.exception("runJavaScript failed: %s", script[:160])

    def toggle_playback(self) -> None:
        self._run_js("if (window.__ymEq) { window.__ymEq.playPause(); }")

    def previous_track(self) -> None:
        from win32_utils import media_previous

        def fallback(result=None) -> None:
            if not result:
                media_previous()

        self._run_js(
            "window.__ymEq ? !!window.__ymEq.prevTrack() : false;", fallback
        )

    def next_track(self) -> None:
        from win32_utils import media_next

        def fallback(result=None) -> None:
            if not result:
                media_next()

        self._run_js(
            "window.__ymEq ? !!window.__ymEq.nextTrack() : false;", fallback
        )

    def on_ui_action(self, name: str) -> None:
        if name == "next":
            self.next_track()
        elif name == "prev":
            self.previous_track()

    def on_seek_pressed(self) -> None:
        self._seeking = True

    def on_seek_value(self, value: int) -> None:
        if self._seeking and self._duration > 0:
            self.ui.time_current.setText(
                self._fmt_time(self._duration * value / 1000.0)
            )

    def on_seek_released(self) -> None:
        self._seeking = False
        if self._duration <= 0:
            return
        seconds = max(0.0, min(self._duration, self._duration * self.ui.seek.value() / 1000.0))
        self._run_js(f"if (window.__ymEq) {{ window.__ymEq.seek({seconds:.3f}); }}")
        self.ui.time_current.setText(self._fmt_time(seconds))

    def on_state(self, state: dict) -> None:
        if not isinstance(state, dict):
            return
        self._last_state = state
        ui = self.ui
        playing = bool(state.get("playing"))
        has_media = bool(state.get("hasMedia")) or bool(state.get("title"))
        title = str(state.get("title") or "").strip()
        artist = str(state.get("artist") or "").strip()
        if title:
            ui.track_title.setText(title)
        elif has_media:
            ui.track_title.setText("Воспроизведение")
        else:
            ui.track_title.setText("Ничего не играет")
        if state.get("demo"):
            if not artist:
                artist = "Демо-трек"
            elif "demo" not in artist.lower() and "демо" not in artist.lower():
                artist = f"{artist} · демо"
        if artist:
            ui.track_artist.setText(artist)
        elif has_media:
            ui.track_artist.setText("Яндекс Музыка")
        else:
            ui.track_artist.setText("Откройте трек или демо-режим")

        ui.play_button.set_playing(playing)
        ui.visualizer.set_playing(playing)
        ui.demo_hint.setVisible(not has_media)
        try:
            duration = float(state.get("duration") or 0.0)
        except (TypeError, ValueError):
            duration = 0.0
        try:
            position = float(state.get("position") or 0.0)
        except (TypeError, ValueError):
            position = 0.0
        self._duration = duration
        self._position = position
        if not self._seeking:
            ui.seek.blockSignals(True)
            if duration > 1.0:
                ui.seek.setValue(int(round(position / duration * 1000)))
            else:
                ui.seek.setValue(0)
            ui.seek.blockSignals(False)
            ui.time_current.setText(self._fmt_time(position))
        ui.time_total.setText(self._fmt_time(duration) if duration > 0 else "0:00")
        ui.seek.setEnabled(duration > 1.0)
        if has_media:
            source = str(state.get("spectrumSource") or "")
            if source == "eq":
                ui.spectrum_source.setText("живой спектр · EQ")
            elif source == "capture":
                ui.spectrum_source.setText("живой спектр")
            else:
                ui.spectrum_source.setText("анимация")
        else:
            ui.spectrum_source.setText("ожидание")

    def on_spectrum(self, bars: list) -> None:
        if isinstance(bars, list):
            self.ui.visualizer.set_data(bars)

    # ------------------------------------------------------------------ EQ
    def _style_eq_status(self, color: str) -> None:
        self.ui.eq_status.setStyleSheet(f"color: {color};")

    def _eq_status(self, text: str, color: str = MUTED) -> None:
        self.ui.eq_status.setText(text)
        self._style_eq_status(color)

    def sync_eq_to_page(self) -> None:
        gains = json.dumps([float(v) for v in self.settings.eq_gains])
        preamp = float(self.settings.eq_preamp)
        self._run_js(
            "if (window.__ymEq) {"
            f" window.__ymEq.setGains({gains});"
            f" window.__ymEq.setPreamp({preamp:.2f});"
            " }"
        )
        if self.settings.eq_enabled:
            self._run_js("if (window.__ymEq) { window.__ymEq.setEnabled(true); }")

    def _send_gains(self) -> None:
        gains = json.dumps([float(v) for v in self.settings.eq_gains])
        self._run_js(f"if (window.__ymEq) {{ window.__ymEq.setGains({gains}); }}")

    def on_bridge_ready(self) -> None:
        self._bridge_ready = True
        log.info("JS bridge connected")
        self.sync_eq_to_page()
        if self.settings.eq_enabled:
            self._eq_status("Готовим эквалайзер…", MUTED)
        else:
            self._eq_status("Обработка выключена", MUTED)

    def on_eq_toggled(self, enabled: bool) -> None:
        self.settings.eq_enabled = enabled
        self._schedule_save()
        self.ui.restart_button.hide()
        if enabled:
            self._eq_status("Включаем обработку…", "#FBBF24")
            self._run_js("if (window.__ymEq) { window.__ymEq.setEnabled(true); }")
        else:
            self._eq_status("Выключен", MUTED)
            self._run_js("if (window.__ymEq) { window.__ymEq.setEnabled(false); }")

    def on_preset_changed(self, name: str) -> None:
        if name == "Свой":
            self.settings.eq_preset = "Свой"
            self._schedule_save()
            return
        preset = EQ_PRESETS.get(name)
        if preset is None:
            return
        gains = [float(round(value)) for value in preset]
        self.settings.eq_gains = gains
        self.settings.eq_preset = name
        for column, value in zip(self.ui.band_columns, gains):
            column.set_gain(value)
        self._send_gains()
        self._schedule_save()

    def on_band_changed(self, index: int, value: int) -> None:
        if not 0 <= index < len(self.settings.eq_gains):
            return
        self.settings.eq_gains[index] = float(value)
        if self.settings.eq_preset != "Свой":
            self.settings.eq_preset = "Свой"
            self.ui.preset_combo.blockSignals(True)
            self.ui.preset_combo.setCurrentText("Свой")
            self.ui.preset_combo.blockSignals(False)
        self._run_js(
            f"if (window.__ymEq) {{ window.__ymEq.setBand({index}, {float(value):.1f}); }}"
        )
        self._schedule_save()

    @staticmethod
    def _preamp_text(value: float) -> str:
        return "0.0 дБ" if abs(value) < 0.05 else f"{value:+.1f} дБ"

    def on_preamp_changed(self, value: int) -> None:
        db = round(value / 10.0, 1)
        self.settings.eq_preamp = db
        self.ui.preamp_value.setText(self._preamp_text(db))
        self._run_js(f"if (window.__ymEq) {{ window.__ymEq.setPreamp({db:.2f}); }}")
        self._schedule_save()

    def reset_eq(self) -> None:
        self.settings.eq_gains = [0.0] * len(EQ_BANDS)
        self.settings.eq_preamp = 0.0
        self.settings.eq_preset = "Ровно"
        for column in self.ui.band_columns:
            column.set_gain(0)
        self.ui.preset_combo.blockSignals(True)
        self.ui.preset_combo.setCurrentText("Ровно")
        self.ui.preset_combo.blockSignals(False)
        self.ui.preamp_slider.blockSignals(True)
        self.ui.preamp_slider.setValue(0)
        self.ui.preamp_slider.blockSignals(False)
        self.ui.preamp_value.setText("0.0 дБ")
        self._send_gains()
        self._run_js("if (window.__ymEq) { window.__ymEq.setPreamp(0); }")
        self._schedule_save()

    def restart_eq(self) -> None:
        self.ui.restart_button.hide()
        self._eq_status("Перезапускаем трек…", "#FBBF24")
        self._run_js("if (window.__ymEq) { window.__ymEq.restart(); }")

    def on_eq_status(self, status: dict) -> None:
        if not isinstance(status, dict):
            return
        code = str(status.get("code") or "")
        message = str(status.get("message") or "")
        self._last_eq_code = code
        restart_visible = False
        if code == "hooked":
            text, color = "Активен · реальный эквалайзер", GREEN
        elif code == "off":
            text, color = "Выключен", MUTED
        elif code == "ready":
            text = "Готов · включите обработку" if not self.settings.eq_enabled else "Готов"
            color = MUTED
        elif code == "no-media":
            text, color = "Включите трек", "#FBBF24"
        elif code == "hooking":
            text, color = message or "Подключаем эквалайзер…", "#FBBF24"
        elif code == "needs-restart":
            text, color = "Нужен перезапуск трека", "#FBBF24"
            restart_visible = True
        elif code == "blocked":
            text = "Источник не разрешает обработку"
            color = RED
        elif code == "error":
            text = message or "Ошибка обработки звука"
            color = RED
            restart_visible = True
        else:
            text = message or "Готов"
            color = MUTED
        self._eq_status(text, color)
        tooltip = message or text
        if self._last_state.get("demo"):
            tooltip += "\nДемо-режим: локальный трек"
        self.ui.eq_status.setToolTip(tooltip)
        self.ui.restart_button.setVisible(restart_visible and self.settings.eq_enabled)
