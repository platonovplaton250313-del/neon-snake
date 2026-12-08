# -*- coding: utf-8 -*-
"""NEON 2048 — простая игра 2048 на Python/tkinter.

Только стандартная библиотека. Запуск:

    python neon_2048.py

Управление: стрелки или WASD, R — новая игра, U — отменить ход.
"""

from __future__ import annotations

import json
import math
import os
import random
import time
import tkinter as tk

SIZE = 4
WIN_VALUE = 2048
HISTORY_LIMIT = 200

WINDOW_W = 520
WINDOW_H = 646
BOARD_X = 20
BOARD_Y = 146
BOARD_SIZE = 480
BOARD_INNER = 12
GAP = 10
CELL = (BOARD_SIZE - 2 * BOARD_INNER - GAP * (SIZE - 1)) / SIZE

BG = "#080b13"
PANEL = "#111a2c"
PANEL_OUTLINE = "#223556"
BOARD_BG = "#101726"
BOARD_OUTLINE = "#1d2b45"
EMPTY = "#1a2338"
TEXT = "#e8f1ff"
MUTED = "#7f8db0"
CYAN = "#7cf7ff"
GOLD = "#ffd93d"
RED = "#ff7b8a"

SLIDE_SECONDS = 0.11
POP_SECONDS = 0.11
FRAME_MS = 15

TILE_STYLES = {
    2: ("#233150", "#d9e6ff", "#35507d"),
    4: ("#2a3f68", "#e6f0ff", "#43699f"),
    8: ("#1e5f8c", "#eef9ff", "#35a9e0"),
    16: ("#2279b8", "#ffffff", "#4ec3f7"),
    32: ("#2c95d6", "#06131f", "#6fd8ff"),
    64: ("#39b9ec", "#04121c", "#8ceaff"),
    128: ("#6757f5", "#ffffff", "#9a8cff"),
    256: ("#8a5cf6", "#ffffff", "#b28fff"),
    512: ("#b44df0", "#ffffff", "#d58cff"),
    1024: ("#ef4db0", "#ffffff", "#ff8ad0"),
    2048: ("#ffd93d", "#1b1300", "#fff29a"),
    4096: ("#ff9f43", "#211200", "#ffc07a"),
}
DEFAULT_TILE_STYLE = ("#ff5f6d", "#ffffff", "#ff9aa2")

BEST_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "neon_2048_best.json"
)


# ---------------------------------------------------------------------------
# Логика игры (не зависит от tkinter — её легко проверить тестами)
# ---------------------------------------------------------------------------


def move_grid(grid, direction):
    """Сдвинуть поле в направлении ``left``/``right``/``up``/``down``.

    Возвращает ``(new_grid, movements, merged, gained)``:
      * ``new_grid``  — новое поле 4×4;
      * ``movements`` — список ``(sr, sc, dr, dc, value)`` для анимации;
      * ``merged``    — клетки ``(row, col)``, где произошло слияние;
      * ``gained``    — сколько очков принесло слияние.
    """
    if direction not in ("left", "right", "up", "down"):
        raise ValueError("unknown direction: %r" % (direction,))

    new_grid = [[0] * SIZE for _ in range(SIZE)]
    movements = []
    merged = []
    gained = 0

    horizontal = direction in ("left", "right")
    reverse = direction in ("right", "down")

    for line in range(SIZE):
        order = range(SIZE - 1, -1, -1) if reverse else range(SIZE)
        tiles = []
        for index in order:
            value = grid[line][index] if horizontal else grid[index][line]
            if value:
                tiles.append((index, value))

        # Сжимаем и сливаем пары; каждая плитка сливается не больше раза.
        result = []  # [value, [исходные индексы], уже_слита]
        for source, value in tiles:
            if result and result[-1][0] == value and not result[-1][2]:
                result[-1][0] = value * 2
                result[-1][1].append(source)
                result[-1][2] = True
                gained += result[-1][0]
            else:
                result.append([value, [source], False])

        for position, (value, sources, was_merged) in enumerate(result):
            if direction == "left":
                dest_row, dest_col = line, position
            elif direction == "right":
                dest_row, dest_col = line, SIZE - 1 - position
            elif direction == "up":
                dest_row, dest_col = position, line
            else:  # down
                dest_row, dest_col = SIZE - 1 - position, line

            new_grid[dest_row][dest_col] = value
            source_value = value // 2 if was_merged else value
            for source in sources:
                if horizontal:
                    src_row, src_col = line, source
                else:
                    src_row, src_col = source, line
                movements.append(
                    (src_row, src_col, dest_row, dest_col, source_value)
                )
            if was_merged:
                merged.append((dest_row, dest_col))

    return new_grid, movements, merged, gained


def can_move(grid):
    """Есть ли хотя бы один возможный ход (пустая клетка или пара рядом)."""
    for row in range(SIZE):
        for col in range(SIZE):
            value = grid[row][col]
            if value == 0:
                return True
            if col + 1 < SIZE and grid[row][col + 1] == value:
                return True
            if row + 1 < SIZE and grid[row + 1][col] == value:
                return True
    return False


def has_value(grid, value=WIN_VALUE):
    return any(value in row for row in grid)


def empty_grid():
    return [[0] * SIZE for _ in range(SIZE)]


# ---------------------------------------------------------------------------
# Вспомогательная графика
# ---------------------------------------------------------------------------


def blend(color_a, color_b, weight_a):
    """Смешать два цвета: weight_a = 1 → только color_a, 0 → только color_b."""
    a = color_a.lstrip("#")
    b = color_b.lstrip("#")
    weight_a = max(0.0, min(1.0, weight_a))
    parts = []
    for offset in (0, 2, 4):
        ca = int(a[offset:offset + 2], 16)
        cb = int(b[offset:offset + 2], 16)
        parts.append(int(round(ca * weight_a + cb * (1.0 - weight_a))))
    return "#%02x%02x%02x" % tuple(parts)


def rounded_rect(canvas, x1, y1, x2, y2, radius, **kwargs):
    """Нарисовать прямоугольник со скруглёнными углами."""
    if x2 < x1:
        x1, x2 = x2, x1
    if y2 < y1:
        y1, y2 = y2, y1
    radius = max(0.0, min(radius, (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    points = [
        x1 + radius, y1,
        x2 - radius, y1,
        x2, y1,
        x2, y1 + radius,
        x2, y2 - radius,
        x2, y2,
        x2 - radius, y2,
        x1 + radius, y2,
        x1, y2,
        x1, y2 - radius,
        x1, y1 + radius,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


def tile_style(value):
    return TILE_STYLES.get(value, DEFAULT_TILE_STYLE)


def tile_font_size(value):
    digits = len(str(value))
    if digits <= 2:
        return 42
    if digits == 3:
        return 36
    if digits == 4:
        return 30
    return 24


def ease_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


# ---------------------------------------------------------------------------
# Игра
# ---------------------------------------------------------------------------


class Neon2048:
    def __init__(self, root):
        self.root = root
        self.root.title("NEON 2048")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)

        self.canvas = tk.Canvas(
            root,
            width=WINDOW_W,
            height=WINDOW_H,
            bg=BG,
            highlightthickness=0,
        )
        self.canvas.pack()

        self.grid = empty_grid()
        self.score = 0
        self.best = self._load_best()
        self.history = []
        self.won_shown = False
        self.over = False
        self.overlay_kind = None

        self.animating = False
        self.anim_gen = 0
        self.anim_phase = "slide"
        self.anim_start = 0.0
        self.anim_movements = []
        self.anim_merged = set()
        self.anim_spawn = None

        self.button_seq = 0
        self.score_text = None
        self.best_text = None

        self._build_scene()
        self.new_game()

        self.root.bind_all("<KeyPress>", self._on_key)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._center_window()

    # -- окно ---------------------------------------------------------------

    def _center_window(self):
        self.root.update_idletasks()
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = max(0, (screen_w - WINDOW_W) // 2)
        y = max(0, (screen_h - WINDOW_H) // 2 - 20)
        self.root.geometry("%dx%d+%d+%d" % (WINDOW_W, WINDOW_H, x, y))

    def _on_close(self):
        self._save_best()
        self.root.destroy()

    # -- рекорд -------------------------------------------------------------

    def _load_best(self):
        try:
            with open(BEST_PATH, "r", encoding="utf-8") as file:
                data = json.load(file)
            value = int(data.get("best", 0))
            return max(0, value)
        except (OSError, ValueError, TypeError, AttributeError):
            return 0

    def _save_best(self):
        temp_path = BEST_PATH + ".tmp"
        try:
            with open(temp_path, "w", encoding="utf-8") as file:
                json.dump({"best": int(self.best)}, file)
            os.replace(temp_path, BEST_PATH)
        except OSError:
            try:
                if os.path.exists(temp_path):
                    os.remove(temp_path)
            except OSError:
                pass

    # -- отрисовка сцены ----------------------------------------------------

    def _build_scene(self):
        self.canvas.delete("all")

        self.canvas.create_text(
            20, 10, anchor="nw", text="NEON 2048",
            font=("Segoe UI", -36, "bold"), fill=CYAN,
        )
        self.canvas.create_text(
            22, 58, anchor="nw", text="Собери плитку 2048",
            font=("Segoe UI", -13), fill=MUTED,
        )

        # Панели счёта и рекорда.
        rounded_rect(
            self.canvas, 282, 10, 386, 68, 13,
            fill=PANEL, outline=PANEL_OUTLINE, width=1,
        )
        rounded_rect(
            self.canvas, 396, 10, 500, 68, 13,
            fill=PANEL, outline=PANEL_OUTLINE, width=1,
        )
        self.canvas.create_text(
            334, 29, text="СЧЁТ", font=("Segoe UI", -10, "bold"), fill=MUTED,
        )
        self.canvas.create_text(
            448, 29, text="РЕКОРД", font=("Segoe UI", -10, "bold"), fill=MUTED,
        )
        self.score_text = self.canvas.create_text(
            334, 51, text="0", font=("Segoe UI", -22, "bold"), fill=TEXT,
        )
        self.best_text = self.canvas.create_text(
            448, 51, text=str(self.best),
            font=("Segoe UI", -22, "bold"), fill=TEXT,
        )

        self._add_button(20, 92, 134, 38, "Новая игра", self.new_game,
                         primary=True)
        self._add_button(164, 92, 112, 38, "Отменить", self.undo)

        self.canvas.create_text(
            500, 111, anchor="e", text="Стрелки · WASD · R · U",
            font=("Segoe UI", -11), fill="#5f6f96",
        )

        # Поле и пустые клетки.
        rounded_rect(
            self.canvas, BOARD_X, BOARD_Y,
            BOARD_X + BOARD_SIZE, BOARD_Y + BOARD_SIZE, 18,
            fill=BOARD_BG, outline=BOARD_OUTLINE, width=2,
        )
        for row in range(SIZE):
            for col in range(SIZE):
                x1, y1 = self._cell_origin(row, col)
                rounded_rect(
                    self.canvas, x1, y1, x1 + CELL, y1 + CELL, 11,
                    fill=EMPTY, outline="",
                )

    def _add_button(self, x, y, width, height, label, command,
                    primary=False, extra_tags=()):
        tag = "button%d" % self.button_seq
        self.button_seq += 1
        tags = (tag,) + tuple(extra_tags)

        base = "#13405a" if primary else "#17223b"
        hover = "#1b597b" if primary else "#213252"
        outline = "#2bb8e6" if primary else "#2a3d63"
        ink = "#8ceaff" if primary else "#cfe0ff"

        rect = rounded_rect(
            self.canvas, x, y, x + width, y + height, 12,
            fill=base, outline=outline, width=1, tags=tags,
        )
        self.canvas.create_text(
            x + width / 2.0, y + height / 2.0, text=label,
            font=("Segoe UI", -13, "bold"), fill=ink, tags=tags,
        )

        self.canvas.tag_bind(tag, "<Button-1>", lambda event: command())
        self.canvas.tag_bind(
            tag, "<Enter>",
            lambda event: (
                self.canvas.itemconfigure(rect, fill=hover),
                self.canvas.configure(cursor="hand2"),
            ),
        )
        self.canvas.tag_bind(
            tag, "<Leave>",
            lambda event: (
                self.canvas.itemconfigure(rect, fill=base),
                self.canvas.configure(cursor=""),
            ),
        )

    def _cell_origin(self, row, col):
        x = BOARD_X + BOARD_INNER + col * (CELL + GAP)
        y = BOARD_Y + BOARD_INNER + row * (CELL + GAP)
        return x, y

    def _cell_center(self, row, col):
        x, y = self._cell_origin(row, col)
        return x + CELL / 2.0, y + CELL / 2.0

    def _draw_tile(self, cx, cy, value, scale=1.0):
        half = CELL * scale / 2.0
        if half < 0.8:
            return
        x1, y1 = cx - half, cy - half
        x2, y2 = cx + half, cy + half
        fill, ink, accent = tile_style(value)
        tags = ("tile",)

        if value >= 128 and scale > 0.9:
            pad = 6.0 * scale
            rounded_rect(
                self.canvas, x1 - pad, y1 - pad, x2 + pad, y2 + pad, 17,
                fill=blend(accent, BOARD_BG, 0.28), outline="", tags=tags,
            )

        rounded_rect(
            self.canvas, x1, y1 + 3, x2, y2 + 3, 12,
            fill="#060910", outline="", tags=tags,
        )
        rounded_rect(
            self.canvas, x1, y1, x2, y2, 12,
            fill=fill, outline=accent if value >= 8 else "", width=1,
            tags=tags,
        )
        font_size = max(6, int(round(tile_font_size(value) * max(0.45, scale))))
        self.canvas.create_text(
            cx, cy + 2 * scale, text=str(value), fill=ink,
            font=("Segoe UI", -font_size, "bold"), tags=tags,
        )

    def _draw_tiles(self):
        self.canvas.delete("tile")
        for row in range(SIZE):
            for col in range(SIZE):
                value = self.grid[row][col]
                if value:
                    cx, cy = self._cell_center(row, col)
                    self._draw_tile(cx, cy, value)

    def _draw_slide(self, movements, progress):
        self.canvas.delete("tile")
        for src_row, src_col, dst_row, dst_col, value in movements:
            x1, y1 = self._cell_center(src_row, src_col)
            x2, y2 = self._cell_center(dst_row, dst_col)
            cx = x1 + (x2 - x1) * progress
            cy = y1 + (y2 - y1) * progress
            self._draw_tile(cx, cy, value)

    def _draw_pop(self, progress):
        self.canvas.delete("tile")
        for row in range(SIZE):
            for col in range(SIZE):
                value = self.grid[row][col]
                if not value:
                    continue
                scale = 1.0
                if (row, col) in self.anim_merged:
                    scale = 1.0 + 0.13 * math.sin(math.pi * progress)
                if self.anim_spawn == (row, col):
                    scale = 0.25 + 0.75 * ease_out_cubic(progress)
                cx, cy = self._cell_center(row, col)
                self._draw_tile(cx, cy, value, scale)

    def _update_hud(self, flash=False):
        self.canvas.itemconfigure(self.score_text, text=str(self.score))
        self.canvas.itemconfigure(self.best_text, text=str(self.best))
        if flash:
            self.canvas.itemconfigure(self.score_text, fill=CYAN)
            self.root.after(
                170,
                lambda: self.canvas.itemconfigure(self.score_text, fill=TEXT),
            )

    # -- игровой цикл -------------------------------------------------------

    def new_game(self):
        self.anim_gen += 1
        self.animating = False
        self.anim_spawn = None
        self._hide_overlay()

        self.grid = empty_grid()
        self.score = 0
        self.history = []
        self.won_shown = False
        self.over = False

        self._spawn_tile()
        self._spawn_tile()
        self._draw_tiles()
        self._update_hud()

    def _spawn_tile(self):
        empties = [
            (row, col)
            for row in range(SIZE)
            for col in range(SIZE)
            if self.grid[row][col] == 0
        ]
        if not empties:
            return None
        row, col = random.choice(empties)
        self.grid[row][col] = 4 if random.random() < 0.1 else 2
        return row, col

    def _start_animation(self, movements, merged):
        self.anim_movements = movements
        self.anim_merged = set(merged)
        self.anim_spawn = None
        self.anim_phase = "slide"
        self.anim_start = time.perf_counter()
        self.animating = True
        self.anim_gen += 1
        self._anim_tick(self.anim_gen)

    def _anim_tick(self, generation):
        if generation != self.anim_gen or not self.animating:
            return

        elapsed = time.perf_counter() - self.anim_start

        if self.anim_phase == "slide":
            progress = min(1.0, elapsed / SLIDE_SECONDS)
            self._draw_slide(self.anim_movements, ease_out_cubic(progress))
            if progress >= 1.0:
                self.anim_spawn = self._spawn_tile()
                self.anim_phase = "pop"
                self.anim_start = time.perf_counter()
                self._draw_pop(0.0)
            self.root.after(FRAME_MS, lambda: self._anim_tick(generation))
            return

        progress = min(1.0, elapsed / POP_SECONDS)
        self._draw_pop(progress)
        if progress < 1.0:
            self.root.after(FRAME_MS, lambda: self._anim_tick(generation))
            return

        self.animating = False
        self.anim_gen += 1
        self._draw_tiles()
        self._after_move()

    def finish_animation(self):
        """Мгновенно завершить анимацию (нужно при быстром вводе)."""
        if not self.animating:
            return
        self.anim_gen += 1
        self.animating = False
        if self.anim_spawn is None:
            self.anim_spawn = self._spawn_tile()
        self._draw_tiles()
        self._after_move()

    def _after_move(self):
        self._update_hud()
        if self.overlay_kind is not None:
            return
        if has_value(self.grid) and not self.won_shown:
            self.won_shown = True
            self._show_overlay("win")
        elif not can_move(self.grid):
            self.over = True
            self._show_overlay("over")

    def handle_move(self, direction):
        self.finish_animation()
        if self.overlay_kind is not None:
            return

        old_grid = [row[:] for row in self.grid]
        new_grid, movements, merged, gained = move_grid(old_grid, direction)
        if new_grid == old_grid:
            return

        self.history.append({"grid": old_grid, "score": self.score})
        if len(self.history) > HISTORY_LIMIT:
            self.history.pop(0)

        self.grid = new_grid
        self.score += gained
        if self.score > self.best:
            self.best = self.score
            self._save_best()

        self._update_hud(flash=gained > 0)
        self._start_animation(movements, merged)

    def undo(self):
        self.finish_animation()
        if not self.history:
            return
        state = self.history.pop()
        self.grid = [row[:] for row in state["grid"]]
        self.score = state["score"]
        self.over = False
        self._hide_overlay()
        self._draw_tiles()
        self._update_hud()

    # -- оверлеи ------------------------------------------------------------

    def _show_overlay(self, kind):
        self.overlay_kind = kind
        self.canvas.delete("overlay")

        rounded_rect(
            self.canvas, BOARD_X, BOARD_Y,
            BOARD_X + BOARD_SIZE, BOARD_Y + BOARD_SIZE, 18,
            fill="#060a12", outline=BOARD_OUTLINE, width=2,
            tags=("overlay",),
        )

        center_x = BOARD_X + BOARD_SIZE / 2.0
        center_y = BOARD_Y + BOARD_SIZE / 2.0
        panel_w, panel_h = 380, 224
        rounded_rect(
            self.canvas,
            center_x - panel_w / 2.0, center_y - panel_h / 2.0,
            center_x + panel_w / 2.0, center_y + panel_h / 2.0,
            18, fill="#121c30", outline="#2d4a7a", width=2,
            tags=("overlay",),
        )

        if kind == "win":
            title = "2048!"
            title_color = GOLD
            subtitle = "Плитка собрана. Продолжаем?"
            buttons = [
                ("Продолжить", self._continue, True),
                ("Заново", self.new_game, False),
            ]
        else:
            title = "Игра окончена"
            title_color = RED
            subtitle = "Счёт: %d   ·   Рекорд: %d" % (self.score, self.best)
            buttons = [("Заново", self.new_game, True)]
            if self.history:
                buttons.append(("Отменить ход", self.undo, False))

        self.canvas.create_text(
            center_x, center_y - 58, text=title,
            font=("Segoe UI", -30, "bold"), fill=title_color,
            tags=("overlay",),
        )
        self.canvas.create_text(
            center_x, center_y - 14, text=subtitle,
            font=("Segoe UI", -13), fill=TEXT, tags=("overlay",),
        )

        button_w, button_h, gap = 158, 44, 12
        total = len(buttons) * button_w + (len(buttons) - 1) * gap
        x = center_x - total / 2.0
        y = center_y + 34
        for label, command, primary in buttons:
            self._add_button(
                x, y, button_w, button_h, label, command,
                primary=primary, extra_tags=("overlay",),
            )
            x += button_w + gap

    def _hide_overlay(self):
        self.overlay_kind = None
        self.canvas.delete("overlay")
        self.canvas.configure(cursor="")

    def _continue(self):
        self._hide_overlay()
        if not can_move(self.grid):
            self.over = True
            self._show_overlay("over")

    # -- ввод ---------------------------------------------------------------

    def _on_key(self, event):
        key = event.keysym.lower()
        char = (event.char or "").lower()
        ctrl = bool(event.state & 0x0004)

        if ctrl and (char in ("z", "я") or char == "\x1a" or key == "z"):
            self.undo()
            return "break"

        direction = None
        if key in ("left", "right", "up", "down"):
            direction = key
        elif char in ("a", "ф"):
            direction = "left"
        elif char in ("d", "в"):
            direction = "right"
        elif char in ("w", "ц"):
            direction = "up"
        elif char in ("s", "ы"):
            direction = "down"

        if direction is not None:
            self.handle_move(direction)
            return "break"

        if char in ("r", "к"):
            self.new_game()
            return "break"

        if char in ("u", "г"):
            self.undo()
            return "break"

        if key in ("return", "kp_enter", "space"):
            if self.overlay_kind == "win":
                self._continue()
            elif self.overlay_kind == "over":
                self.new_game()
            return "break"

        return None


def main():
    root = tk.Tk()
    Neon2048(root)
    root.mainloop()


if __name__ == "__main__":
    main()
