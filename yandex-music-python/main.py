"""Entry point for YANDEX MUSIC PYTHON.

Run with:
    python main.py --demo
or through ymusic.cmd (recommended).
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
import traceback
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

log = logging.getLogger("ymusic")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Яндекс Музыка в отдельном окне на Python",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="открыть демо-режим для проверки эквалайзера",
    )
    parser.add_argument(
        "--url",
        metavar="URL",
        help="открыть указанный адрес вместо последней страницы",
    )
    parser.add_argument(
        "--console",
        action="store_true",
        help="показывать журнал в консоли",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="проверить зависимости и окружение",
    )
    parser.add_argument(
        "--multi",
        action="store_true",
        help="разрешить несколько экземпляров приложения",
    )
    return parser.parse_args(argv)


def check_environment() -> int:
    from app_settings import ASSETS_DIR, DATA_DIR, LOG_PATH, WEB_PROFILE_DIR

    print("YANDEX MUSIC PYTHON - environment check")
    print(f"Python: {sys.version.split()[0]} ({sys.executable})")
    try:
        import PySide6
        from PySide6 import QtCore

        print(f"PySide6: {PySide6.__version__}")
        print(f"Qt: {QtCore.qVersion()}")
    except Exception as exc:
        print(f"PySide6: MISSING ({exc})")
        print("Install it with: python -m pip install PySide6")
        return 1
    try:
        from PySide6.QtWebChannel import QWebChannel  # noqa: F401
        from PySide6.QtWebEngineWidgets import QWebEngineView  # noqa: F401

        print("Qt WebEngine: ok")
    except Exception as exc:
        print(f"Qt WebEngine: MISSING ({exc})")
        print("Reinstall PySide6 with: python -m pip install --force-reinstall PySide6")
        return 1
    print(f"Project: {BASE_DIR}")
    print(f"Data folder: {DATA_DIR}")
    print(f"Web profile: {WEB_PROFILE_DIR}")
    print(f"Log: {LOG_PATH}")
    for name in ("eq.js", "demo.html", "demo.wav", "ymusic.ico"):
        path = ASSETS_DIR / name
        print(f"Asset {name}: {'ok' if path.exists() else 'MISSING'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.check:
        return check_environment()

    from app_settings import (
        APP_ID,
        APP_NAME,
        APP_VERSION,
        ASSETS_DIR,
        LOG_PATH,
        WINDOW_TITLE,
        AppSettings,
        configure_logging,
    )
    from win32_utils import (
        close_handle,
        create_single_instance,
        find_window,
        restore_window,
        set_app_user_model_id,
    )

    set_app_user_model_id(APP_ID)
    log = configure_logging(console=args.console)
    log.info("Starting %s %s", APP_NAME, APP_VERSION)

    mutex = None
    already = False
    if not args.multi:
        mutex, already = create_single_instance("Local\\YandexMusicPython.SingleInstance")
    if already:
        for _ in range(20):
            handle = find_window(WINDOW_TITLE)
            if handle:
                restore_window(handle)
                print("Yandex Music Python is already running. Window restored.")
                close_handle(mutex)
                return 0
            time.sleep(0.1)
        print("Yandex Music Python is already starting.")
        close_handle(mutex)
        return 0

    from PySide6.QtCore import QCoreApplication, Qt
    from PySide6.QtGui import QFont, QIcon
    from PySide6.QtWidgets import QApplication, QMessageBox

    QCoreApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)

    app = QApplication([sys.argv[0]])
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(WINDOW_TITLE)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName("YandexMusicPython")
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 9))
    if (ASSETS_DIR / "ymusic.ico").exists():
        app.setWindowIcon(QIcon(str(ASSETS_DIR / "ymusic.ico")))

    from widgets import APP_STYLESHEET

    app.setStyleSheet(APP_STYLESHEET)

    dialog_shown = {"value": False}

    def exception_hook(exc_type, exc_value, exc_tb):
        log.critical(
            "Unhandled exception",
            exc_info=(exc_type, exc_value, exc_tb),
        )
        traceback.print_exception(exc_type, exc_value, exc_tb)
        if not dialog_shown["value"]:
            dialog_shown["value"] = True
            try:
                QMessageBox.critical(
                    None,
                    APP_NAME,
                    "Произошла непредвиденная ошибка.\n\n"
                    f"{exc_value}\n\nПодробности записаны в {LOG_PATH}",
                )
            except Exception:
                pass

    sys.excepthook = exception_hook

    from main_window import MainWindow

    settings = AppSettings.load()
    window = MainWindow(
        settings=settings,
        start_demo=args.demo,
        start_url=args.url,
    )
    app.aboutToQuit.connect(window.shutdown)
    window.show()
    window.raise_()
    window.activateWindow()

    try:
        code = app.exec()
    finally:
        try:
            window.shutdown()
        except Exception:
            log.exception("Shutdown failed")
        close_handle(mutex)
        logging.shutdown()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
