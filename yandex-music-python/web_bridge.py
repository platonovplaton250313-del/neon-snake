"""Qt WebEngine plumbing: the YANDEX MUSIC page, JS bridge and injection."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path

from PySide6.QtCore import QFile, QIODevice, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWebEngineCore import (
    QWebEnginePage,
    QWebEngineProfile,
    QWebEngineScript,
)
from PySide6.QtWebEngineWidgets import QWebEngineView

from app_settings import ASSETS_DIR

log = logging.getLogger("ymusic.web")

BRIDGE_NAME = "ymBridge"

APP_HOSTS = (
    "music.yandex.",
    "passport.yandex.",
    "sso.passport.yandex.",
    "oauth.yandex.",
    "captcha.yandex.",
    "captcha.yandexcloud.net",
    "smartcaptcha.yandexcloud.net",
    "id.yandex.",
)

LOCAL_HOSTS = ("127.0.0.1", "localhost", "")


def _is_app_host(host: str) -> bool:
    host = (host or "").lower()
    if host in LOCAL_HOSTS:
        return True
    return any(host.startswith(prefix) for prefix in APP_HOSTS)


class JsBridge(QObject):
    """Python side of the window.ymBridge object exposed via QWebChannel."""

    stateChanged = Signal(object)
    spectrumChanged = Signal(object)
    statusChanged = Signal(object)
    connected = Signal()
    uiAction = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)

    @staticmethod
    def _decode(raw: str, expected):
        try:
            value = json.loads(raw)
        except (TypeError, ValueError):
            return None
        return value if isinstance(value, expected) else None

    @Slot(str)
    def pushState(self, raw: str) -> None:  # noqa: N802 (JS API)
        value = self._decode(raw, dict)
        if value is not None:
            self.stateChanged.emit(value)

    @Slot(str)
    def pushSpectrum(self, raw: str) -> None:  # noqa: N802 (JS API)
        value = self._decode(raw, list)
        if value is None:
            return
        try:
            bars = [min(1.0, max(0.0, float(item))) for item in value[:30]]
        except (TypeError, ValueError):
            return
        if bars:
            self.spectrumChanged.emit(bars)

    @Slot(str)
    def pushStatus(self, raw: str) -> None:  # noqa: N802 (JS API)
        value = self._decode(raw, dict)
        if value is not None:
            self.statusChanged.emit(value)

    @Slot()
    def bridgeReady(self) -> None:  # noqa: N802 (JS API)
        self.connected.emit()

    @Slot(str)
    def action(self, name: str) -> None:  # noqa: N802 (JS API)
        self.uiAction.emit(name)


class MusicPage(QWebEnginePage):
    """Page that keeps Yandex navigation in-app and opens links externally."""

    popupRequested = Signal(object)

    def createWindow(self, window_type):  # noqa: N802 (Qt API)
        page = MusicPage(self.profile(), self)
        self.popupRequested.emit(page)
        return page

    def acceptNavigationRequest(  # noqa: N802 (Qt API)
        self, url: QUrl, nav_type, is_main_frame: bool
    ) -> bool:
        if not is_main_frame:
            return True
        scheme = url.scheme().lower()
        if scheme in ("about", "data", "blob", "file", "chrome-error"):
            return True
        if scheme in ("http", "https"):
            if _is_app_host(url.host()):
                return True
            QDesktopServices.openUrl(url)
            log.info("Opened external link in browser: %s", url.toString())
            return False
        QDesktopServices.openUrl(url)
        return False

    def javaScriptConsoleMessage(  # noqa: N802 (Qt API)
        self, level, message: str, line_number: int, source_id: str
    ) -> None:
        if "[YM]" in message:
            log.debug("js %s:%s %s", source_id, line_number, message)
        elif level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            log.debug("js error %s:%s %s", source_id, line_number, message)


def _webchannel_source() -> str:
    resource = QFile(":/qtwebchannel/qwebchannel.js")
    if not resource.exists() or not resource.open(QIODevice.OpenModeFlag.ReadOnly):
        raise RuntimeError("Qt WebChannel JavaScript resource is missing")
    try:
        return bytes(resource.readAll()).decode("utf-8")
    finally:
        resource.close()


def build_injection_source(assets_dir: Path = ASSETS_DIR) -> str:
    eq_path = assets_dir / "eq.js"
    if not eq_path.exists():
        raise FileNotFoundError(f"Missing {eq_path}")
    eq_source = eq_path.read_text(encoding="utf-8")
    return (
        "/* YANDEX MUSIC PYTHON: Qt WebChannel + audio bridge */\n"
        + _webchannel_source()
        + "\n;\n"
        + eq_source
    )


def install_injection(profile: QWebEngineProfile, assets_dir: Path = ASSETS_DIR) -> None:
    script = QWebEngineScript()
    script.setName("ymusic-bridge")
    script.setSourceCode(build_injection_source(assets_dir))
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    script.setRunsOnSubFrames(False)
    profile.scripts().insert(script)


def make_profile(parent: QObject, storage_dir: Path, cache_dir: Path) -> QWebEngineProfile:
    profile = QWebEngineProfile("ymusic-python", parent)
    profile.setPersistentStoragePath(str(storage_dir))
    profile.setCachePath(str(cache_dir))
    profile.setPersistentCookiesPolicy(
        QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies
    )
    profile.setHttpCacheType(QWebEngineProfile.HttpCacheType.DiskHttpCache)
    profile.setHttpCacheMaximumSize(512 * 1024 * 1024)
    profile.setHttpAcceptLanguage("ru-RU,ru;q=0.9,en-US;q=0.8,en;q=0.7")
    user_agent = profile.httpUserAgent()
    user_agent = re.sub(r"\s*QtWebEngine/\S+", "", user_agent).strip()
    profile.setHttpUserAgent(user_agent)
    install_injection(profile)
    log.info("WebEngine user agent: %s", user_agent)
    return profile


class MusicView(QWebEngineView):
    """The web view with a matching background."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setStyleSheet("background: #070912;")
