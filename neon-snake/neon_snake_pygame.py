#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""NEON SNAKE — Pygame-версия.

Окно, ввод и вся отрисовка выполняются через Pygame/SDL. Игровая логика,
шесть режимов, магазин, читы, сохранения, LAN и онлайн-комнаты используются
из neon_snake.py, поэтому паритет с tkinter-версией сохраняется полностью.

Запуск:
    python neon_snake_pygame.py
"""

import heapq
import math
import os
import queue
import sys
import threading
import time
import traceback

import pygame

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import neon_snake as engine
from neon_snake import (BG_TOP, CHEAT_BY_ID, MUTED, PROMO_CODES, SKIN_BY_ID,
                        WIN_H, WIN_W, Game)

# ------------------------------------------------------------------ шрифты


_FONT_CACHE = {}
_FONT_FAMILIES = {
    "Bahnschrift SemiBold": "bahnschrift,segoe ui,arial",
    "Bahnschrift": "bahnschrift,segoe ui,arial",
    "Segoe UI": "segoe ui,arial",
}
# Эти символы отсутствуют в Bahnschrift и Segoe UI, но есть в Segoe UI Symbol.
_SYMBOL_CHARS = frozenset("◆◈↺★▌")


def _font_px(size):
    """Tk задаёт размер в пунктах, Pygame — в пикселях (96 DPI)."""
    return max(8, int(round(float(size) * 96.0 / 72.0)))


def _font(family, size, bold=False):
    px = _font_px(size)
    key = (family, px, bool(bold))
    font = _FONT_CACHE.get(key)
    if font is None:
        names = _FONT_FAMILIES.get(family, family)
        font = pygame.font.SysFont(names, px, bold=bool(bold))
        _FONT_CACHE[key] = font
    return font


def _symbol_font(size):
    px = _font_px(size)
    key = ("<symbols>", px, False)
    font = _FONT_CACHE.get(key)
    if font is None:
        font = pygame.font.SysFont("segoe ui symbol,segoeuisymbol,arial", px)
        _FONT_CACHE[key] = font
    return font


def _render_mixed_text(family, size, bold, text, color):
    """Рисует строку с подменой шрифта для отсутствующих символов."""
    primary = _font(family, size, bold)
    if not any(ch in _SYMBOL_CHARS for ch in text):
        return primary.render(text, True, color)

    runs = []
    buf = []
    buf_font = None
    for ch in text:
        font = _symbol_font(size) if ch in _SYMBOL_CHARS else primary
        if buf and font is not buf_font:
            runs.append((buf_font, "".join(buf)))
            buf = []
        buf_font = font
        buf.append(ch)
    if buf:
        runs.append((buf_font, "".join(buf)))

    widths = [font.size(run)[0] for font, run in runs]
    ascent = max(font.get_ascent() for font, _ in runs)
    height = max(font.get_height() for font, _ in runs)
    image = pygame.Surface((max(1, sum(widths)), max(1, height)),
                           pygame.SRCALPHA)
    x = 0
    for (font, run), width in zip(runs, widths):
        part = font.render(run, True, color)
        image.blit(part, (x, ascent - font.get_ascent()))
        x += width
    return image


def _hex_color(value):
    if not value:
        return None
    text = str(value).strip()
    if not text:
        return None
    if text[0] == "#":
        text = text[1:]
        if len(text) == 3:
            text = "".join(ch * 2 for ch in text)
        try:
            return (int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16))
        except (ValueError, IndexError):
            return None
    named = {
        "black": (0, 0, 0), "white": (255, 255, 255),
        "red": (255, 0, 0), "green": (0, 128, 0), "blue": (0, 0, 255),
    }
    return named.get(text.lower())


def _num(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _points(args):
    """Преобразует плоский список координат в [(x, y), ...]."""
    flat = []
    for value in args:
        if isinstance(value, (list, tuple)):
            flat.extend(_num(v) for v in value)
        else:
            flat.append(_num(value))
    return [(flat[i], flat[i + 1]) for i in range(0, len(flat) - 1, 2)]


# ------------------------------------------------------------------ canvas
class _Item:
    __slots__ = ("kind", "data", "fill", "outline", "width", "tags", "z",
                 "order")

    def __init__(self, kind, data, fill, outline, width, tags, z, order):
        self.kind = kind
        self.data = data
        self.fill = fill
        self.outline = outline
        self.width = width
        self.tags = tags
        self.z = z
        self.order = order


class PygameCanvas:
    """Мини-совместимость tk.Canvas: примитивы рисуются через Pygame."""

    def __init__(self, master, width=WIN_W, height=WIN_H, **kwargs):
        self.master = master
        self.surface = master.screen
        self.width = int(width)
        self.height = int(height)
        self.items = {}
        self._order = 0
        self._next_id = 1
        self._text_cache = {}
        self._wrap_cache = {}

    # ---- служебные методы, которые вызывает Game ----
    def pack(self, *args, **kwargs):
        return None

    def focus_set(self, *args, **kwargs):
        return None

    def delete(self, *targets):
        if not targets:
            self.items.clear()
            return
        for target in targets:
            if isinstance(target, str):
                names = set(target.split())
                remove = [iid for iid, item in self.items.items()
                          if item.tags & names]
            elif isinstance(target, (tuple, list, set)):
                names = set()
                for name in target:
                    names.update(str(name).split())
                remove = [iid for iid, item in self.items.items()
                          if item.tags & names]
            else:
                remove = [target] if target in self.items else []
            for iid in remove:
                self.items.pop(iid, None)

    def itemconfigure(self, item_id, **kwargs):
        item = self.items.get(item_id)
        if item is None:
            return
        for key, value in kwargs.items():
            if key == "fill":
                item.fill = _hex_color(value)
            elif key == "outline":
                item.outline = _hex_color(value)
            elif key == "width":
                item.width = max(0, int(round(_num(value, 1))))

    # ---- создание примитивов ----
    def _add(self, kind, data, kwargs, tags_key="tags"):
        tags = kwargs.get(tags_key, "")
        if isinstance(tags, (tuple, list, set)):
            tag_set = set()
            for tag in tags:
                tag_set.update(str(tag).split())
        else:
            tag_set = set(str(tags).split())
        if "prompt" in tag_set:
            z = 3
        elif "dyn" in tag_set:
            z = 2
        elif "staticgrid" in tag_set:
            z = 1
        else:
            z = 0
        self._order += 1
        iid = self._next_id
        self._next_id += 1
        self.items[iid] = _Item(
            kind, data,
            _hex_color(kwargs.get("fill")),
            _hex_color(kwargs.get("outline")),
            max(0, int(round(_num(kwargs.get("width"), 1)))),
            tag_set, z, self._order)
        return iid

    def create_line(self, *args, **kwargs):
        return self._add("line", _points(args), kwargs)

    def create_polygon(self, *args, **kwargs):
        return self._add("polygon", _points(args), kwargs)

    def create_rectangle(self, x0, y0, x1, y1, **kwargs):
        return self._add("rect", (min(x0, x1), min(y0, y1),
                                  max(x0, x1), max(y0, y1)), kwargs)

    def create_oval(self, x0, y0, x1, y1, **kwargs):
        return self._add("oval", (min(x0, x1), min(y0, y1),
                                  max(x0, x1), max(y0, y1)), kwargs)

    def create_arc(self, x0, y0, x1, y1, **kwargs):
        data = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1),
                _num(kwargs.get("start"), 0.0), _num(kwargs.get("extent"), 0.0))
        return self._add("arc", data, kwargs)

    def create_text(self, x, y, **kwargs):
        data = (_num(x), _num(y), str(kwargs.get("text", "")),
                kwargs.get("font"), str(kwargs.get("anchor", "center")))
        return self._add("text", data, kwargs)

    # ---- перенос строк, как у tk.Canvas(width=...) ----
    def _wrap_text(self, text, family, size, bold, width):
        key = (family, size, bool(bold), width, text)
        cached = self._wrap_cache.get(key)
        if cached is not None:
            return cached
        font = _font(family, size, bold)
        lines = []
        for paragraph in str(text).split("\n"):
            if not width or width <= 0:
                lines.append(paragraph)
                continue
            current = ""
            for word in paragraph.split(" "):
                candidate = word if not current else current + " " + word
                if not current or font.size(candidate)[0] <= width:
                    current = candidate
                else:
                    lines.append(current)
                    current = word
            lines.append(current)
        if len(self._wrap_cache) > 500:
            self._wrap_cache.clear()
        self._wrap_cache[key] = lines
        return lines

    # ---- отрисовка ----
    def draw(self):
        surf = self.surface
        surf.fill(_hex_color(BG_TOP) or (4, 7, 15))
        for item in sorted(self.items.values(), key=lambda it: (it.z, it.order)):
            try:
                self._draw_item(surf, item)
            except (pygame.error, ValueError, TypeError):
                continue

    def _draw_item(self, surf, item):
        kind = item.kind
        if kind == "line":
            pts = [(int(round(x)), int(round(y))) for x, y in item.data]
            if len(pts) < 2 or item.fill is None:
                return
            width = max(1, item.width)
            if width > 1:
                pygame.draw.lines(surf, item.fill, False, pts, width)
                radius = width // 2
                for point in (pts[0], pts[-1]):
                    pygame.draw.circle(surf, item.fill, point, radius)
            else:
                pygame.draw.lines(surf, item.fill, False, pts, 1)

        elif kind == "polygon":
            pts = [(int(round(x)), int(round(y))) for x, y in item.data]
            if len(pts) < 3:
                return
            if item.fill is not None:
                pygame.draw.polygon(surf, item.fill, pts)
            if item.outline is not None and item.width > 0:
                width = max(1, item.width)
                pygame.draw.polygon(surf, item.outline, pts, width)

        elif kind in ("rect", "oval"):
            x0, y0, x1, y1 = item.data
            rect = pygame.Rect(int(round(x0)), int(round(y0)),
                               max(1, int(round(x1 - x0))),
                               max(1, int(round(y1 - y0))))
            draw = pygame.draw.rect if kind == "rect" else pygame.draw.ellipse
            if item.fill is not None:
                draw(surf, item.fill, rect)
            if item.outline is not None and item.width > 0:
                draw(surf, item.outline, rect, max(1, item.width))

        elif kind == "arc":
            x0, y0, x1, y1, start, extent = item.data
            rect = pygame.Rect(int(round(x0)), int(round(y0)),
                               max(1, int(round(x1 - x0))),
                               max(1, int(round(y1 - y0))))
            if item.outline is None or item.width <= 0:
                return
            width = max(1, item.width)
            if abs(extent) >= 359.9:
                pygame.draw.ellipse(surf, item.outline, rect, width)
                return
            a0 = math.radians(start)
            a1 = math.radians(start + extent)
            pygame.draw.arc(surf, item.outline, rect, min(a0, a1),
                            max(a0, a1), width)

        elif kind == "text":
            x, y, text, font_spec, anchor = item.data
            if item.fill is None or not text:
                return
            if isinstance(font_spec, (tuple, list)) and font_spec:
                family = font_spec[0]
                size = font_spec[1] if len(font_spec) > 1 else 10
                bold = len(font_spec) > 2 and "bold" in font_spec[2]
            else:
                family, size, bold = "Segoe UI", 10, False
            key = (family, size, bold, item.width, text, item.fill)
            images = self._text_cache.get(key)
            if images is None:
                if len(self._text_cache) > 700:
                    self._text_cache.clear()
                lines = self._wrap_text(text, family, size, bold, item.width)
                images = [_render_mixed_text(family, size, bold, line,
                                             item.fill) for line in lines]
                self._text_cache[key] = images
            line_h = max(image.get_height() for image in images)
            total_h = line_h * len(images)
            anchor = anchor.lower()
            top = (y if anchor in ("nw", "n", "ne") else
                   y - total_h if anchor in ("sw", "s", "se") else
                   y - total_h / 2.0)
            for index, image in enumerate(images):
                w, h = image.get_size()
                if anchor in ("nw", "w", "sw"):
                    px = x
                elif anchor in ("ne", "e", "se"):
                    px = x - w
                else:
                    px = x - w / 2.0
                py = top + index * line_h
                surf.blit(image, (int(round(px)), int(round(py))))


# ------------------------------------------------------------------ root
class _KeyEvent:
    __slots__ = ("keysym", "char")

    def __init__(self, keysym, char=""):
        self.keysym = keysym
        self.char = char


_SPECIAL_KEYS = {
    pygame.K_LEFT: "left",
    pygame.K_RIGHT: "right",
    pygame.K_UP: "up",
    pygame.K_DOWN: "down",
    pygame.K_SPACE: "space",
    pygame.K_RETURN: "return",
    pygame.K_KP_ENTER: "return",
    pygame.K_ESCAPE: "escape",
    pygame.K_BACKSPACE: "backspace",
    pygame.K_TAB: "tab",
    pygame.K_DELETE: "delete",
    pygame.K_HOME: "home",
    pygame.K_END: "end",
    pygame.K_PAGEUP: "prior",
    pygame.K_PAGEDOWN: "next",
}


def _event_keysym(event):
    keysym = _SPECIAL_KEYS.get(event.key)
    if keysym:
        return keysym
    char = getattr(event, "unicode", "") or ""
    if char and char.isprintable():
        return char.lower()
    return pygame.key.name(event.key).lower()


class PygameRoot:
    """Заменитель tk.Tk: окно, события, таймер after и цикл кадров."""

    def __init__(self, width=WIN_W, height=WIN_H):
        pygame.init()
        pygame.display.set_caption("NEON SNAKE")
        self.screen = pygame.display.set_mode((int(width), int(height)))
        icon_path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "assets", "neon_snake.ico")
        if os.path.isfile(icon_path):
            try:
                pygame.display.set_icon(pygame.image.load(icon_path))
            except pygame.error:
                pass
        pygame.key.set_repeat(280, 45)
        self.width = int(width)
        self.height = int(height)
        self.running = False
        self.closed = False
        self._after = []
        self._after_seq = 0
        self._key_callback = None
        self._blur_callback = None
        self._close_callback = None
        self.canvas = None
        self.clock = pygame.time.Clock()

    # ---- tk-совместимость ----
    def title(self, *args, **kwargs):
        return None

    def configure(self, *args, **kwargs):
        return None

    def resizable(self, *args, **kwargs):
        return None

    def bind(self, sequence, callback=None, add=None):
        if sequence == "<KeyPress>":
            self._key_callback = callback
        elif sequence == "<FocusOut>":
            self._blur_callback = callback
        return None

    def protocol(self, name, callback=None):
        if name == "WM_DELETE_WINDOW":
            self._close_callback = callback
        return None

    def focus_force(self):
        return None

    def update_idletasks(self):
        return None

    def winfo_screenwidth(self):
        try:
            return pygame.display.Info().current_w
        except pygame.error:
            return self.width

    def winfo_screenheight(self):
        try:
            return pygame.display.Info().current_h
        except pygame.error:
            return self.height

    def geometry(self, value):
        return None

    def destroy(self):
        self.closed = True
        self.running = False

    def after(self, delay_ms, callback):
        self._after_seq += 1
        due = time.perf_counter() + max(0, _num(delay_ms, 0)) / 1000.0
        heapq.heappush(self._after, (due, self._after_seq, callback))
        return self._after_seq

    # ---- цикл ----
    def _run_after(self, now):
        for _ in range(8):
            if not self._after or self._after[0][0] > now:
                return
            _, _, callback = heapq.heappop(self._after)
            callback()

    def _handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self._request_close()
            elif event.type == pygame.KEYDOWN:
                if self._key_callback is not None:
                    self._key_callback(_KeyEvent(_event_keysym(event),
                                                 getattr(event, "unicode", "")))
            elif event.type == pygame.WINDOWFOCUSLOST:
                if self._blur_callback is not None:
                    self._blur_callback(None)

    def _request_close(self):
        callback = self._close_callback
        if callback is not None:
            try:
                callback()
            except Exception:
                pass
        self.closed = True
        self.running = False

    def run(self, game=None):
        self.running = True
        self.canvas = game.canvas if game is not None else self.canvas
        frames = 0
        limit = int(os.environ.get("NEON_SNAKE_TEST_FRAMES", "0") or 0)
        shot = os.environ.get("NEON_SNAKE_SCREENSHOT", "")
        self.last = time.perf_counter()
        last_frame = self.last
        try:
            while self.running:
                now = time.perf_counter()
                # Движок игры (Game.loop) считает dt по self.root.last.
                # В Pygame-режиме after-цикла нет, поэтому двигаем last сами.
                self.last = now
                dt = min(0.05, now - last_frame)
                last_frame = now
                self._run_after(now)
                if not self.running:
                    break
                self._handle_events()
                if not self.running:
                    break
                # Игра обновляется здесь, как в оригинальном tkinter loop().
                if game is not None and getattr(game, "running", True):
                    game.update(dt)
                    game.render()
                if self.canvas is not None:
                    self.canvas.draw()
                pygame.display.flip()
                frames += 1
                if limit and frames >= limit:
                    self.running = False
                if shot and game is not None and frames >= 20:
                    try:
                        pygame.image.save(self.screen, shot)
                    except pygame.error:
                        pass
                    shot = ""
                if getattr(game, "running", True) is False:
                    self.running = False
                self.clock.tick(60)
        except Exception:
            try:
                engine._write_error(traceback.format_exc())
            except Exception:
                pass
            raise
        finally:
            pygame.quit()


# ------------------------------------------------------------------ игра
class PygameGame(Game):
    """Game с модальными окнами ввода, нарисованными средствами Pygame."""

    def loop(self):
        # PygameRoot.run() сам вызывает update/render. Tk-цепочка after()
        # здесь не нужна и дала бы двойное обновление.
        return

    def __init__(self, root):
        self.prompt_active = False
        self.prompt_kind = "promo"
        self.prompt_title = "ПРОМОКОД"
        self.prompt_hint = "СЕКРЕТНЫЙ КОД ИЛИ ПОДАРОК"
        self.prompt_placeholder = "______"
        self.prompt_footer = "ENTER — АКТИВИРОВАТЬ      ESC — ОТМЕНА"
        self.prompt_text = ""
        self.prompt_fresh = False
        self.prompt_status = ""
        self.prompt_status_color = MUTED
        super().__init__(root)

    # ---- общее модальное окно ввода ----
    def _open_prompt(self, kind, title, hint, placeholder, footer,
                     initial="", status=""):
        self.prompt_active = True
        self.prompt_kind = kind
        self.prompt_title = title
        self.prompt_hint = hint
        self.prompt_placeholder = placeholder
        self.prompt_footer = footer
        self.prompt_text = initial
        self.prompt_fresh = bool(initial)
        self.prompt_status = status
        self.prompt_status_color = MUTED
        self.play_sound("menu")

    def _prompt_code(self):
        self._open_prompt("promo", "ПРОМОКОД",
                          "СЕКРЕТНЫЙ КОД ИЛИ ПОДАРОК", "______",
                          "ENTER — АКТИВИРОВАТЬ      ESC — ОТМЕНА",
                          status="ВВЕДИТЕ ПРОМОКОД")

    def join_online(self):
        self._open_prompt("online", "ОНЛАЙН-ИГРА",
                          "КОД КОМНАТЫ (5 СИМВОЛОВ)", "A1B2C",
                          "ENTER — ПОДКЛЮЧИТЬСЯ      ESC — ОТМЕНА",
                          initial=self.net_room,
                          status="ВВЕДИТЕ КОД КОМНАТЫ")

    def join_net(self):
        self._open_prompt("ip", "ЛОКАЛЬНАЯ СЕТЬ",
                          "IP-АДРЕС ХОСТА (МОЖНО ДОБАВИТЬ :ПОРТ)",
                          "192.168.0.1",
                          "ENTER — ПОДКЛЮЧИТЬСЯ      ESC — ОТМЕНА",
                          initial=self.net_ip,
                          status="ВВЕДИТЕ IP-АДРЕС")

    def _close_prompt(self):
        self.prompt_active = False
        self.prompt_text = ""
        self.prompt_fresh = False
        self.prompt_status = ""
        self.canvas.delete("prompt")

    def on_key(self, event):
        if self.prompt_active:
            self._prompt_key(event)
            return
        super().on_key(event)

    def _prompt_key(self, event):
        ks = event.keysym.lower()
        if ks == "escape":
            self._close_prompt()
            return
        if ks == "return":
            if self.prompt_kind == "promo":
                self._apply_promo_code(self.prompt_text)
            elif self.prompt_kind == "online":
                self._submit_online_code()
            elif self.prompt_kind == "broker":
                self._submit_custom_broker()
            else:
                self._submit_lan_ip()
            return
        if ks == "backspace":
            self.prompt_fresh = False
            self.prompt_text = self.prompt_text[:-1]
            return
        if len(ks) != 1:
            return
        if self.prompt_fresh:
            self.prompt_fresh = False
            self.prompt_text = ""
        if self.prompt_kind == "ip":
            if ks in "0123456789.:" and len(self.prompt_text) < 21:
                self.prompt_text += ks
            return
        if self.prompt_kind == "broker":
            # WSS URL: разрешаем латиницу, цифры и символы адреса
            if ks in "0123456789abcdefghijklmnopqrstuvwxyz.-:/_%" and len(self.prompt_text) < 64:
                self.prompt_text += ks
            return
        limit = 5 if self.prompt_kind == "online" else 24
        ch = ks.upper()
        is_ascii = ("A" <= ch <= "Z") or ("0" <= ch <= "9")
        if is_ascii and len(self.prompt_text) < limit:
            self.prompt_text += ch

    def _submit_online_code(self):
        code = engine.sanitize_room(self.prompt_text)
        if len(code) != 5:
            self._set_prompt_status("КОД ДОЛЖЕН БЫТЬ ИЗ 5 СИМВОЛОВ",
                                    engine.MAGENTA)
            return
        self._close_prompt()
        self.join_online_code(code)

    def _submit_lan_ip(self):
        value = self.prompt_text.strip()
        if not value:
            self._set_prompt_status("ВВЕДИТЕ IP-АДРЕС", engine.MAGENTA)
            return
        host, port = value, engine.NET_PORT
        if ":" in value:
            host, tail = value.rsplit(":", 1)
            try:
                port = int(tail)
                if not 1 <= port <= 65535:
                    port = engine.NET_PORT
            except ValueError:
                port = engine.NET_PORT
        self.net_ip = host or "127.0.0.1"
        self.net_port = port
        self._close_prompt()
        self.stop_net()
        self.net_role = "client"
        self.net_events = queue.Queue()
        threading.Thread(target=engine._net_connect,
                         args=(self.net_ip, port, self.net_events),
                         daemon=True).start()
        self.state = "netconnect"
        self.play_sound("menu")

    def _set_prompt_status(self, text, color=None):
        self.prompt_status = text
        self.prompt_status_color = color or MUTED

    def _apply_promo_code(self, value):
        code = "".join(ch for ch in str(value).upper() if ch.isalnum())[:24]
        if len(code) < 3:
            self._set_prompt_status("ВВЕДИТЕ КОД", engine.MAGENTA)
            return
        if code in self.eco["usedCodes"]:
            self._set_prompt_status("ЭТОТ КОД УЖЕ ИСПОЛЬЗОВАН", engine.MAGENTA)
            return
        promo = PROMO_CODES.get(code)
        if not promo:
            self._set_prompt_status("НЕВЕРНЫЙ КОД: " + code, engine.MAGENTA)
            self.play_sound("die")
            return
        rewards = []
        coins_gain = int(promo.get("coins", 0))
        skin_id = promo.get("skin")
        if skin_id and skin_id in SKIN_BY_ID:
            skin = SKIN_BY_ID[skin_id]
            if skin_id in self.eco["skins"]:
                extra = max(50, skin["price"] // 2)
                coins_gain += extra
                rewards.append("КОМПЕНСАЦИЯ %d ◆" % extra)
            else:
                self.eco["skins"].append(skin_id)
                rewards.append("СКИН " + skin["name"])
        cheat_id = promo.get("cheat")
        if cheat_id and cheat_id in CHEAT_BY_ID:
            cheat = CHEAT_BY_ID[cheat_id]
            if cheat_id in self.eco["ownedCheats"]:
                extra = max(50, cheat["price"] // 2)
                coins_gain += extra
                rewards.append("КОМПЕНСАЦИЯ %d ◆" % extra)
            else:
                self.eco["ownedCheats"].append(cheat_id)
                self.eco["cheats"][cheat_id] = True
                rewards.append("ЧИТ " + cheat["name"])
        if coins_gain:
            self.eco["coins"] += coins_gain
            rewards.insert(0, "+%d ◆" % coins_gain)
        self.eco["usedCodes"].append(code)
        self.save_game()
        self._shop_note("КОД АКТИВИРОВАН: " + " · ".join(rewards), engine.GOLD)
        self.play_sound("special")
        self._close_prompt()

    def render(self):
        super().render()
        if not self.prompt_active:
            return
        c = self.canvas
        c.delete("prompt")
        x0, y0, x1, y1 = 180, 236, 620, 464
        c.create_rectangle(0, 0, WIN_W, WIN_H, fill="#02050c", outline="",
                           tags="prompt")
        c.create_polygon(*engine.rr_pts(x0, y0, x1, y1, 22),
                         fill="#060d1a", outline=engine.CYAN, width=2,
                         smooth=True, tags="prompt")
        c.create_text(WIN_W / 2, y0 + 38, text=self.prompt_title,
                      font=(engine.F_TITLE, 22, "bold"), fill=engine.CYAN,
                      tags="prompt")
        c.create_text(WIN_W / 2, y0 + 72,
                      text=self.prompt_hint,
                      font=(engine.F_UI, 8, "bold"), fill=MUTED,
                      tags="prompt")
        cursor = "▌" if math.sin(self.time * 6.0) > -0.2 else " "
        shown = self.prompt_text or self.prompt_placeholder
        text_size = 20 if self.prompt_kind == "ip" else 24
        c.create_text(WIN_W / 2, y0 + 124, text=shown + cursor,
                      font=(engine.F_TITLE, text_size, "bold"),
                      fill=engine.TEXT if self.prompt_text else
                      engine.mix(engine.TEXT, BG_TOP, 0.55),
                      tags="prompt")
        c.create_text(WIN_W / 2, y0 + 170, text=self.prompt_status,
                      font=(engine.F_UI, 9, "bold"),
                      fill=self.prompt_status_color, tags="prompt")
        c.create_text(WIN_W / 2, y1 - 28,
                      text=self.prompt_footer,
                      font=(engine.F_UI, 8), fill="#42526f", tags="prompt")


# ------------------------------------------------------------------ запуск
def main():
    # Канвас игры создаётся внутри Game.__init__; подменяем tk.Canvas.
    engine.tk.Canvas = PygameCanvas
    root = PygameRoot(WIN_W, WIN_H)
    game = PygameGame(root)
    try:
        root.run(game)
    finally:
        try:
            game.save_game()
        except Exception:
            pass


if __name__ == "__main__":
    main()
