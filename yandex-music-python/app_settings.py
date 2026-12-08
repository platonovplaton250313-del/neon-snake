"""Settings and constants for YANDEX MUSIC PYTHON."""

from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

APP_NAME = "YANDEX MUSIC PYTHON"
WINDOW_TITLE = "Яндекс Музыка · Python"
APP_VERSION = "1.0.0"
APP_ID = "Platonov.YandexMusicPython"
YANDEX_URL = "https://music.yandex.ru/"
DEMO_URL = "http://ymusic.demo/"

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"

DATA_DIR = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "YandexMusicPython"
SETTINGS_PATH = DATA_DIR / "settings.json"
LOG_PATH = DATA_DIR / "ymusic.log"
WEB_PROFILE_DIR = DATA_DIR / "web-profile"
WEB_CACHE_DIR = DATA_DIR / "web-cache"
ART_CACHE_DIR = DATA_DIR / "artwork"

EQ_BANDS = (32, 64, 125, 250, 500, 1000, 2000, 4000, 8000, 16000)
EQ_MIN = -12.0
EQ_MAX = 12.0
PREAMP_MIN = -9.0
PREAMP_MAX = 9.0
DEFAULT_SIDEBAR_WIDTH = 310

EQ_PRESETS: dict[str, list[float]] = {
    "Ровно": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    "Тёплый": [3.0, 2.5, 2.0, 1.0, 0.0, 0.0, 1.0, 2.0, 2.0, 1.0],
    "Бас": [8.0, 7.0, 5.0, 3.0, 0.5, 0.0, -1.0, -1.0, 0.0, 0.0],
    "Вокал": [-2.0, -1.5, 0.0, 2.0, 4.0, 4.0, 3.0, 1.0, 0.0, -1.0],
    "Рок": [5.0, 4.0, 2.0, 0.0, -1.0, 0.0, 2.0, 4.0, 5.0, 4.0],
    "Электро": [6.0, 5.0, 2.0, 0.0, -1.0, 1.0, 2.0, 4.0, 5.0, 6.0],
}
DEFAULT_PRESET = "Ровно"


def clamp_gain(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    if number < EQ_MIN:
        return EQ_MIN
    if number > EQ_MAX:
        return EQ_MAX
    return round(number, 1)


def clamp_preamp(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return 0.0
    if number < PREAMP_MIN:
        return PREAMP_MIN
    if number > PREAMP_MAX:
        return PREAMP_MAX
    return round(number, 1)


def normalize_gains(values: Any) -> list[float]:
    if not isinstance(values, (list, tuple)):
        return [0.0] * len(EQ_BANDS)
    result = [clamp_gain(v) for v in values[: len(EQ_BANDS)]]
    while len(result) < len(EQ_BANDS):
        result.append(0.0)
    return result


@dataclass
class AppSettings:
    geometry: str = ""
    maximized: bool = False
    topmost: bool = False
    eq_enabled: bool = False
    eq_gains: list[float] = field(default_factory=lambda: [0.0] * len(EQ_BANDS))
    eq_preamp: float = 0.0
    eq_preset: str = DEFAULT_PRESET
    zoom: float = 1.0
    volume: float = 1.0
    sidebar_visible: bool = True
    last_page: str = ""
    demo_on_start: bool = False

    @classmethod
    def load(cls, path: Path = SETTINGS_PATH) -> "AppSettings":
        settings = cls()
        if not path.exists():
            return settings
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return settings
            for name in (
                "geometry",
                "maximized",
                "topmost",
                "eq_enabled",
                "eq_preset",
                "zoom",
                "volume",
                "sidebar_visible",
                "last_page",
                "demo_on_start",
            ):
                if name in data:
                    setattr(settings, name, data[name])
            settings.eq_gains = normalize_gains(data.get("eq_gains"))
            settings.eq_preamp = clamp_preamp(data.get("eq_preamp"))
            settings.zoom = min(1.6, max(0.6, float(settings.zoom or 1.0)))
            settings.volume = min(1.0, max(0.0, float(settings.volume or 1.0)))
            if settings.eq_preset not in EQ_PRESETS and settings.eq_preset != "Свой":
                settings.eq_preset = DEFAULT_PRESET
        except Exception as exc:  # settings must never prevent startup
            logging.getLogger(__name__).warning("Could not read settings: %s", exc)
        return settings

    def save(self, path: Path = SETTINGS_PATH) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = asdict(self)
        payload["eq_gains"] = normalize_gains(self.eq_gains)
        payload["eq_preamp"] = clamp_preamp(self.eq_preamp)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        tmp.replace(path)


def ensure_directories() -> None:
    for directory in (DATA_DIR, WEB_PROFILE_DIR, WEB_CACHE_DIR, ART_CACHE_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def configure_logging(console: bool = False) -> logging.Logger:
    ensure_directories()
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    for handler in list(root.handlers):
        root.removeHandler(handler)

    formatter = logging.Formatter("[%(asctime)s] %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S")
    file_handler = logging.FileHandler(LOG_PATH, encoding="utf-8")
    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)

    if console:
        stream = logging.StreamHandler()
        stream.setFormatter(formatter)
        root.addHandler(stream)

    return logging.getLogger("ymusic")
