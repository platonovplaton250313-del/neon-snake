#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Открытка «С Днём Матери!» — анимированная визитка на pygame.

Всё рисуется кодом: акварельный фон, объёмное сердце, золотая рамка,
салют из сердечек. Внешние изображения не требуются.
"""
from __future__ import annotations

import argparse
import math
import os
import random
import sys
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame

# ----------------------------------------------------------------------------
# Константы
# ----------------------------------------------------------------------------
WIDTH, HEIGHT = 1600, 1120
FPS = 120
ROOT = Path(__file__).resolve().parent
FONT_DIR = ROOT / "assets" / "fonts"
POSTCARD_NAME = "mothers_day_otkrytka.png"

HEART_CY = 650
HEART_H = 452
HEART_ASPECT = 1.05
HEART_TOP = (245, 138, 152)
HEART_BOTTOM = (166, 34, 62)
GOLD = (186, 144, 82)
GOLD_LIGHT = (226, 190, 122)

# ----------------------------------------------------------------------------
# Утилиты
# ----------------------------------------------------------------------------


def clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def mix(a, b, t: float):
    t = clamp(t, 0.0, 1.0)
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def blit_center(target: pygame.Surface, surf: pygame.Surface, cx: float, cy: float) -> None:
    target.blit(surf, (round(cx - surf.get_width() / 2), round(cy - surf.get_height() / 2)))


def blur(surf: pygame.Surface, radius: float) -> pygame.Surface:
    radius = max(1, int(round(radius)))
    return pygame.transform.gaussian_blur(surf, radius)


def vertical_gradient(size, top, bottom) -> pygame.Surface:
    w, h = size
    surf = pygame.Surface((w, h))
    for y in range(h):
        pygame.draw.line(surf, mix(top, bottom, y / max(1, h - 1)), (0, y), (w, y))
    return surf


def load_font(name: str, size: int) -> pygame.font.Font:
    path = FONT_DIR / name
    if path.is_file():
        try:
            return pygame.font.Font(str(path), size)
        except pygame.error:
            pass
    return pygame.font.SysFont("georgia, constantia, cambria, serif", size)


def text_with_shadow(text: str, font, color, shadow=(104, 40, 58), alpha=80,
                     offset=(0, 3), blur_radius=2.0) -> pygame.Surface:
    label = font.render(text, True, color)
    pad = max(4, int(blur_radius * 3))
    canvas = pygame.Surface(
        (label.get_width() + pad * 2, label.get_height() + pad * 2), pygame.SRCALPHA
    )
    shadow_surf = font.render(text, True, shadow)
    shadow_surf.set_alpha(alpha)
    canvas.blit(shadow_surf, (pad, pad))
    if blur_radius:
        canvas = blur(canvas, blur_radius)
    canvas.blit(label, (pad + offset[0], pad + offset[1]))
    return canvas


def gradient_text(text: str, font, top, bottom) -> pygame.Surface:
    white = font.render(text, True, (255, 255, 255))
    grad = pygame.Surface(white.get_size(), pygame.SRCALPHA)
    grad.blit(vertical_gradient(white.get_size(), top, bottom), (0, 0))
    grad.blit(white, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return grad


# ----------------------------------------------------------------------------
# Форма сердца: две аккуратные доли и естественный кончик
# ----------------------------------------------------------------------------


def _cubic(p0, p1, p2, p3, steps=36):
    out = []
    for i in range(1, steps + 1):
        t = i / steps
        u = 1.0 - t
        out.append((
            u**3 * p0[0] + 3 * u*u*t * p1[0] + 3 * u*t*t * p2[0] + t**3 * p3[0],
            u**3 * p0[1] + 3 * u*u*t * p1[1] + 3 * u*t*t * p2[1] + t**3 * p3[1],
        ))
    return out


def heart_points(width: int, height: int, inset: float = 1.5):
    """Симметричный силуэт в пикселях: правые доли + зеркало, кончик внизу."""
    tip = (0.50, 0.985)
    segments = (
        ((0.74, 0.88), (1.00, 0.62), (0.985, 0.37)),
        ((0.975, 0.17), (0.88, 0.025), (0.73, 0.045)),
        ((0.63, 0.055), (0.55, 0.14), (0.50, 0.26)),
    )
    right = [tip]
    for c1, c2, end in segments:
        right += _cubic(right[-1], c1, c2, end)
    norm = right + [(1.0 - x, y) for x, y in reversed(right[:-1])]

    xs = [p[0] for p in norm]
    ys = [p[1] for p in norm]
    span_x = max(xs) - min(xs)
    span_y = max(ys) - min(ys)
    scale = min((width - 2 * inset) / span_x, (height - 2 * inset) / span_y)
    ox = (width - span_x * scale) / 2
    oy = (height - span_y * scale) / 2
    return [(round(ox + (x - min(xs)) * scale, 1), round(oy + (y - min(ys)) * scale, 1))
            for x, y in norm]


def heart_mask(width: int, height: int) -> pygame.Surface:
    ss = 2
    hi = pygame.Surface((width * ss, height * ss), pygame.SRCALPHA)
    hi.fill((255, 255, 255, 0))
    pygame.draw.polygon(hi, (255, 255, 255, 255), heart_points(width * ss, height * ss, 4.5))
    return pygame.transform.smoothscale(hi, (width, height))


def make_heart(height: int, top=HEART_TOP, bottom=HEART_BOTTOM) -> pygame.Surface:
    """Объёмное акварельное сердце: градиент, свет, тень и золотой контур."""
    height = max(10, int(height))
    width = max(12, round(height * HEART_ASPECT))
    mask = heart_mask(width, height)

    out = pygame.Surface((width, height), pygame.SRCALPHA)
    out.blit(vertical_gradient((width, height), top, bottom), (0, 0))

    # размытые слои считаем в низком разрешении — это намного быстрее
    def soft_shape(rect, color, radius):
        sw, sh = max(20, width // 3), max(20, height // 3)
        layer = pygame.Surface((sw, sh), pygame.SRCALPHA)
        small_rect = pygame.Rect(round(rect.x / 3), round(rect.y / 3),
                                 max(2, round(rect.width / 3)),
                                 max(2, round(rect.height / 3)))
        pygame.draw.ellipse(layer, color, small_rect)
        layer = blur(layer, radius / 3)
        return pygame.transform.smoothscale(layer, (width, height))

    # мягкий свет на верхней левой доле
    rect = pygame.Rect(round(width * 0.04), 0,
                       round(width * 0.52), round(height * 0.46))
    out.blit(soft_shape(rect, (255, 226, 208, 125), width * 0.075), (0, 0))

    # глубокий тон по нижней правой стороне
    rect = pygame.Rect(round(width * 0.40), round(height * 0.44),
                       round(width * 0.62), round(height * 0.58))
    out.blit(soft_shape(rect, (112, 18, 46, 105), width * 0.09), (0, 0))

    # небольшой блик
    rect = pygame.Rect(round(width * 0.18), round(height * 0.10),
                       round(width * 0.24), round(height * 0.17))
    out.blit(soft_shape(rect, (255, 246, 235, 95), width * 0.045), (0, 0))

    # бумажное зерно
    grain = pygame.Surface((max(24, width // 4), max(24, height // 4)))
    rng = random.Random(19)
    for y in range(grain.get_height()):
        for x in range(grain.get_width()):
            v = rng.randint(246, 255)
            grain.set_at((x, y), (v, v, v))
    out.blit(pygame.transform.smoothscale(grain, (width, height)), (0, 0),
             special_flags=pygame.BLEND_RGB_MULT)

    out.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

    contour = pygame.Surface((width, height), pygame.SRCALPHA)
    pygame.draw.lines(contour, (*GOLD_LIGHT, 155), True,
                      heart_points(width, height, 2.2), 2)
    out.blit(contour, (0, 0))
    return out


def heart_glow(height: int, color, alpha: int, radius: float) -> pygame.Surface:
    height = max(10, int(height))
    width = round(height * HEART_ASPECT)
    sw, sh = max(8, width // 2), max(8, height // 2)
    glow = pygame.Surface((sw, sh), pygame.SRCALPHA)
    glow.fill((*color, alpha))
    small_mask = pygame.transform.smoothscale(heart_mask(width, height), (sw, sh))
    glow.blit(small_mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    pad = max(2, round(radius / 2))
    canvas = pygame.Surface((sw + pad * 2, sh + pad * 2), pygame.SRCALPHA)
    canvas.blit(glow, (pad, pad))
    canvas = blur(canvas, radius / 2)
    return pygame.transform.smoothscale(canvas, ((sw + pad * 2) * 2, (sh + pad * 2) * 2))


# ----------------------------------------------------------------------------
# Фон открытки
# ----------------------------------------------------------------------------


def make_background() -> pygame.Surface:
    rng = random.Random(8123)
    bg = vertical_gradient((WIDTH, HEIGHT), (255, 251, 245), (246, 205, 211))

    # акварельные размывы в низком разрешении
    wash = pygame.Surface((WIDTH // 5, HEIGHT // 5), pygame.SRCALPHA)
    colors = ((246, 180, 190), (255, 222, 208), (232, 154, 170), (250, 236, 226))
    for _ in range(34):
        cx = rng.uniform(-0.1, 1.1) * wash.get_width()
        cy = rng.uniform(-0.1, 1.1) * wash.get_height()
        radius = rng.uniform(0.06, 0.22) * wash.get_width()
        pts = []
        for i in range(22):
            a = math.tau * i / 22
            r = radius * (0.75 + 0.35 * rng.random())
            pts.append((round(cx + math.cos(a) * r), round(cy + math.sin(a) * r)))
        pygame.draw.polygon(wash, (*rng.choice(colors), rng.randint(10, 24)), pts)
    bg.blit(pygame.transform.smoothscale(blur(wash, 5), (WIDTH, HEIGHT)), (0, 0))

    # тёплый свет за сердцем (низкое разрешение)
    warm = pygame.Surface((160, 112), pygame.SRCALPHA)
    pygame.draw.ellipse(warm, (255, 250, 242, 70),
                        pygame.Rect(37, 30, 86, 70))
    bg.blit(pygame.transform.smoothscale(blur(warm, 11), (WIDTH, HEIGHT)), (0, 0))

    # мягкие акварельные «букеты» в углах
    for cx, cy, col in ((140, HEIGHT - 120, (236, 158, 168)),
                        (WIDTH - 110, 150, (244, 186, 172))):
        corner = pygame.Surface((320, 224), pygame.SRCALPHA)
        for i in range(6):
            x = (cx + rng.uniform(-110, 110)) / 5
            y = (cy + rng.uniform(-90, 90)) / 5
            r = rng.uniform(50, 130) / 5
            pygame.draw.ellipse(corner, (*col, 16),
                                pygame.Rect(round(x - r), round(y - r * 0.8),
                                            round(r * 2), round(r * 1.6)))
        bg.blit(pygame.transform.smoothscale(blur(corner, 8), (WIDTH, HEIGHT)), (0, 0))

    # зерно бумаги
    grain = pygame.Surface((360, 250))
    for y in range(grain.get_height()):
        for x in range(grain.get_width()):
            v = rng.randint(0, 7)
            grain.set_at((x, y), (v, v, v))
    bg.blit(pygame.transform.smoothscale(grain, (WIDTH, HEIGHT)), (0, 0),
            special_flags=pygame.BLEND_RGB_ADD)

    # виньетка
    vignette = pygame.Surface((160, 112), pygame.SRCALPHA)
    for y in range(vignette.get_height()):
        for x in range(vignette.get_width()):
            dx = (x / (vignette.get_width() - 1) - 0.5) * 2
            dy = (y / (vignette.get_height() - 1) - 0.5) * 2
            d = math.sqrt(dx * dx * 0.9 + dy * dy)
            a = int(38 * clamp((d - 0.62) / 0.5, 0.0, 1.0) ** 2)
            if a:
                vignette.set_at((x, y), (104, 46, 62, a))
    bg.blit(pygame.transform.smoothscale(vignette, (WIDTH, HEIGHT)), (0, 0))

    # двойная золотая рамка с маленькими ромбиками по углам
    frame = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    pygame.draw.rect(frame, (*GOLD, 135), (28, 28, WIDTH - 56, HEIGHT - 56), 2,
                     border_radius=18)
    pygame.draw.rect(frame, (*GOLD, 80), (44, 44, WIDTH - 88, HEIGHT - 88), 1,
                     border_radius=12)
    for cx, cy in ((36, 36), (WIDTH - 36, 36), (36, HEIGHT - 36),
                   (WIDTH - 36, HEIGHT - 36), (WIDTH // 2, 36),
                   (WIDTH // 2, HEIGHT - 36)):
        pygame.draw.polygon(frame, (*GOLD_LIGHT, 175),
                            [(cx, cy - 5), (cx + 5, cy), (cx, cy + 5), (cx - 5, cy)])
    bg.blit(frame, (0, 0))

    # золотая пыль
    for _ in range(48):
        x = clamp(rng.gauss(WIDTH / 2, 420), 90, WIDTH - 90)
        y = clamp(rng.gauss(HEIGHT / 2, 320), 110, HEIGHT - 110)
        pygame.draw.circle(bg, (*GOLD_LIGHT, rng.randint(28, 85)),
                           (round(x), round(y)), rng.choice((1, 1, 2)))
    return bg


def make_divider() -> pygame.Surface:
    w, h = 620, 56
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    cy = h // 2
    for side in (-1, 1):
        for i in range(200):
            alpha = int(145 * (1 - i / 200) ** 0.8)
            x = w // 2 + side * (54 + i)
            pygame.draw.line(surf, (*GOLD, alpha), (x, cy), (x, cy))
        x = w // 2 + side * 256
        pygame.draw.polygon(surf, (*GOLD_LIGHT, 185),
                            [(x, cy - 4), (x + 4, cy), (x, cy + 4), (x - 4, cy)])
    heart = make_heart(38)
    surf.blit(heart, heart.get_rect(center=(w // 2, cy)))
    return surf


# ----------------------------------------------------------------------------
# Частицы
# ----------------------------------------------------------------------------


class FloatingHeart:
    def __init__(self, rng, height, color, alpha=110):
        self.surf = make_heart(height, color, mix(color, (120, 24, 50), 0.45))
        self.surf.set_alpha(alpha)
        self.x = rng.uniform(40, WIDTH - 40)
        self.y = rng.uniform(0, HEIGHT)
        self.speed = rng.uniform(8, 26)
        self.phase = rng.uniform(0, math.tau)
        self.drift = rng.uniform(8, 26)

    def update(self, dt, t):
        self.y -= self.speed * dt
        if self.y < -60:
            self.y = HEIGHT + 40
            self.x = random.uniform(40, WIDTH - 40)
        return t

    def draw(self, target, t):
        x = self.x + math.sin(t * 0.9 + self.phase) * self.drift
        blit_center(target, self.surf, x, self.y)


class Spark:
    _hearts: dict = {}

    @classmethod
    def heart_sprite(cls, size: int, color):
        key = (size, color)
        surf = cls._hearts.get(key)
        if surf is None:
            surf = make_heart(size, color, mix(color, (120, 20, 50), 0.5))
            cls._hearts[key] = surf
        return surf

    def __init__(self, x, y, rng, color, heart=False):
        self.x, self.y = x, y
        angle = rng.uniform(0, math.tau)
        speed = rng.uniform(120, 520)
        self.vx = math.cos(angle) * speed
        self.vy = math.sin(angle) * speed - 60
        self.life = rng.uniform(0.7, 1.5)
        self.max_life = self.life
        self.size = rng.uniform(2.0, 6.0)
        self.color = color
        self.heart = heart
        self.phase = rng.uniform(0, math.tau)

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 240 * dt
        self.vx *= 0.995
        self.life -= dt
        return self.life > 0

    def draw(self, layer, t):
        alpha = int(230 * clamp(self.life / self.max_life, 0.0, 1.0))
        if alpha < 4:
            return
        color = (*self.color, alpha)
        if self.heart:
            heart = self.heart_sprite(max(10, round(self.size * 5)), self.color).copy()
            heart.set_alpha(alpha)
            blit_center(layer, heart, self.x, self.y)
        else:
            r = max(1, round(self.size))
            pygame.draw.circle(layer, color, (round(self.x), round(self.y)), r)
            if self.size > 4:
                pygame.draw.line(layer, color,
                                 (round(self.x - r * 2), round(self.y)),
                                 (round(self.x + r * 2), round(self.y)), 1)
                pygame.draw.line(layer, color,
                                 (round(self.x), round(self.y - r * 2)),
                                 (round(self.x), round(self.y + r * 2)), 1)


# ----------------------------------------------------------------------------
# Сцена
# ----------------------------------------------------------------------------


class Scene:
    def __init__(self):
        self.t = 0.0
        self.rng = random.Random(2411)
        self.background = make_background()
        self.divider = make_divider()

        # кадры пульсации: одно каноническое сердце, остальные — масштабированием
        self.frames = []
        biggest = make_heart(HEART_H + 23)
        for h in range(HEART_H - 22, HEART_H + 24, 3):
            if h == HEART_H + 23:
                self.frames.append(biggest)
            else:
                self.frames.append(
                    pygame.transform.smoothscale(biggest, (round(h * HEART_ASPECT), h))
                )

        self.glow_outer = heart_glow(HEART_H + 80, (255, 244, 232), 78, 46)
        self.glow_inner = heart_glow(HEART_H + 8, (255, 216, 222), 58, 20)

        shadow = pygame.Surface((620, 230), pygame.SRCALPHA)
        for w, h, a in ((510, 100, 16), (430, 78, 20), (340, 58, 24)):
            rect = pygame.Rect(0, 0, w, h)
            rect.center = (310, 115)
            pygame.draw.ellipse(shadow, (112, 32, 52, a), rect)
        self.shadow = blur(shadow, 26)

        # тексты
        self.title = text_with_shadow(
            "С Днём Матери!", load_font("PlayfairDisplay-Bold.ttf", 92),
            (148, 32, 60), shadow=(96, 26, 44), alpha=48, offset=(0, 4), blur_radius=3,
        )
        self.kicker = gradient_text(
            "ДЛЯ ТЕБЯ, МАМА", load_font("PT_Serif-Web-Bold.ttf", 26),
            (190, 146, 86), (144, 102, 58),
        )
        self.subtitle = text_with_shadow(
            "самой любимой маме на свете", load_font("PT_Serif-Web-Italic.ttf", 38),
            (156, 82, 98), alpha=34, offset=(0, 2), blur_radius=2,
        )
        self.line1 = text_with_shadow(
            "Мама, я тебя очень люблю.", load_font("PT_Serif-Web-Bold.ttf", 44),
            (138, 44, 70), alpha=36, offset=(0, 3), blur_radius=2,
        )
        # тёплые фразы, которые плавно сменяют друг друга
        praise_font = load_font("PT_Serif-Web-Regular.ttf", 30)
        praise_lines = (
            "Пусть каждый день будет таким же тёплым, как твои объятия.",
            "Ты умеешь делать обычные дни праздником.",
            "В твоих руках — весь мой дом.",
            "Пусть в твоём сердце всегда будет светло.",
            "Спасибо, что ты есть.",
            "Ты — мой тихий свет и спокойствие.",
        )
        self.praises = [
            text_with_shadow(line, praise_font, (134, 76, 92),
                             alpha=26, offset=(0, 1), blur_radius=1)
            for line in praise_lines
        ]
        # короткие надписи по бокам от сердца
        note_font = load_font("MarckScript-Regular.ttf", 36)
        self.side_notes = [
            (text_with_shadow(text, note_font, (158, 86, 102),
                              alpha=24, offset=(0, 1), blur_radius=1), x, y)
            for text, x, y in (
                ("спасибо за тепло", 246, 590),
                ("ты — мой свет", 1354, 590),
                ("всегда рядом", 246, 744),
                ("моя родная", 1354, 744),
            )
        ]
        self.signature = text_with_shadow(
            "с любовью", load_font("MarckScript-Regular.ttf", 54),
            (140, 56, 78), alpha=36, offset=(0, 2), blur_radius=1,
        )

        self.floaters = [
            FloatingHeart(self.rng, self.rng.randint(24, 42),
                          self.rng.choice(((232, 142, 160), (246, 178, 172), (216, 104, 130))))
            for _ in range(12)
        ]
        self.sparks: list[Spark] = []
        self.fx = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.next_burst = 1.0

    def _draw_praises(self, target: pygame.Surface) -> None:
        """Плавно чередует тёплые фразы под главной надписью."""
        count = len(self.praises)
        period = 5.5
        pos = self.t / period
        index = int(pos) % count
        phase = pos - int(pos)
        fade = 0.14

        def put(surface, alpha):
            alpha = clamp(alpha, 0.0, 1.0)
            if alpha <= 0.01:
                return
            layer = surface.copy()
            layer.set_alpha(round(235 * alpha))
            blit_center(target, layer, WIDTH / 2, 990)

        if phase < fade:
            put(self.praises[(index - 1) % count], 1.0 - phase / fade)
            put(self.praises[index], phase / fade)
        elif phase > 1.0 - fade:
            put(self.praises[index], (1.0 - phase) / fade)
            put(self.praises[(index + 1) % count], (phase - (1.0 - fade)) / fade)
        else:
            put(self.praises[index], 1.0)

    def burst(self, x: float, y: float, strength: float = 1.0) -> None:
        rng = self.rng
        colors = ((255, 214, 222), (244, 156, 174), (226, 100, 128), (255, 232, 190))
        for _ in range(round(46 * strength)):
            self.sparks.append(Spark(x, y, rng, rng.choice(colors),
                                     heart=rng.random() < 0.45))

    def update(self, dt: float) -> None:
        dt = min(dt, 0.05)
        self.t += dt
        for f in self.floaters:
            f.update(dt, self.t)
        if self.t >= self.next_burst:
            self.burst(self.rng.uniform(220, WIDTH - 220),
                       self.rng.uniform(180, 480), 0.55)
            self.next_burst = self.t + self.rng.uniform(6.5, 9.0)
        for s in self.sparks[:]:
            if not s.update(dt):
                self.sparks.remove(s)

    def draw(self, target: pygame.Surface, show_hud=True, clean=False) -> None:
        target.blit(self.background, (0, 0))
        for f in self.floaters:
            f.draw(target, self.t)

        # двойной пульс сердца
        phase = (self.t * 1.05) % 1.0
        beat = math.exp(-(((phase - 0.10) / 0.05) ** 2))
        beat += 0.6 * math.exp(-(((phase - 0.27) / 0.062) ** 2))
        beat = clamp(beat, 0.0, 1.0)
        idx = min(len(self.frames) - 1, round(beat * (len(self.frames) - 1)))
        heart = self.frames[idx]

        cx = WIDTH / 2 + math.sin(self.t * 0.53) * 7
        cy = HEART_CY + math.sin(self.t * 1.08) * 10

        blit_center(target, self.glow_outer, cx, cy)
        blit_center(target, self.shadow, cx + 6, cy + 196)
        blit_center(target, self.glow_inner, cx, cy)
        blit_center(target, heart, cx, cy)

        self.fx.fill((0, 0, 0, 0))
        if not clean:
            for s in self.sparks:
                s.draw(self.fx, self.t)
        target.blit(self.fx, (0, 0))

        blit_center(target, self.kicker, WIDTH / 2, 96)
        blit_center(target, self.title, WIDTH / 2, 186)
        blit_center(target, self.divider, WIDTH / 2, 306)
        blit_center(target, self.subtitle, WIDTH / 2, 378)
        blit_center(target, self.line1, WIDTH / 2, 928)
        self._draw_praises(target)
        for note, x, y in self.side_notes:
            layer = note.copy()
            layer.set_alpha(round(185 + 28 * math.sin(self.t * 0.8 + x * 0.01)))
            blit_center(target, layer, x, y)
        blit_center(target, self.signature, WIDTH / 2, 1050)


# ----------------------------------------------------------------------------
# Приложение
# ----------------------------------------------------------------------------


class CardApp:
    def __init__(self, headless=False):
        self.headless = headless
        self.running = True
        self.fullscreen = False
        self.clock = pygame.time.Clock()
        self.scene = Scene()
        if headless:
            self.canvas = pygame.Surface((WIDTH, HEIGHT))
            self.window = None
            self.scale, self.ox, self.oy = 1.0, 0, 0
            return
        sizes = pygame.display.get_desktop_sizes()
        desk_w, desk_h = sizes[0] if sizes else (1600, 900)
        scale = min(desk_w * 0.9 / WIDTH, desk_h * 0.86 / HEIGHT)
        scale = clamp(scale, 0.34, 1.0)
        win = (max(640, round(WIDTH * scale)), max(448, round(HEIGHT * scale)))
        self.window = pygame.display.set_mode(win, pygame.RESIZABLE)
        pygame.display.set_caption("С Днём Матери!  •  ПРОБЕЛ — салют  •  F11 — полный экран")
        self.canvas = pygame.Surface((WIDTH, HEIGHT))
        self._fit()

    def _fit(self):
        w, h = self.window.get_size()
        self.scale = min(w / WIDTH, h / HEIGHT)
        size = (max(1, round(WIDTH * self.scale)), max(1, round(HEIGHT * self.scale)))
        self.ox = (w - size[0]) // 2
        self.oy = (h - size[1]) // 2
        self.size = size

    def present(self):
        scaled = pygame.transform.smoothscale(self.canvas, self.size)
        self.window.fill((34, 20, 26))
        self.window.blit(scaled, (self.ox, self.oy))
        pygame.draw.rect(self.window, (*GOLD, 110),
                         pygame.Rect(self.ox, self.oy, self.size[0], self.size[1]), 1)
        pygame.display.flip()

    def save(self):
        self.scene.draw(self.canvas, show_hud=False, clean=True)
        path = ROOT / POSTCARD_NAME
        try:
            pygame.image.save(self.canvas, str(path))
            print(f"Postcard saved: {path}")
        except (OSError, pygame.error) as exc:
            print(f"Could not save postcard: {exc}")

    def handle(self, event):
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.VIDEORESIZE:
            self._fit()
        elif event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.running = False
            elif event.key == pygame.K_F11:
                self.fullscreen = not self.fullscreen
                pygame.display.set_mode(
                    (WIDTH, HEIGHT) if self.fullscreen else (1440, 1008),
                    pygame.FULLSCREEN if self.fullscreen else pygame.RESIZABLE,
                )
                self._fit()
            elif event.key == pygame.K_SPACE:
                self.scene.burst(WIDTH / 2, HEART_CY - 120)
            elif event.key == pygame.K_s:
                self.save()
        elif event.type == pygame.MOUSEBUTTONDOWN and not self.headless:
            x = (event.pos[0] - self.ox) / self.scale
            y = (event.pos[1] - self.oy) / self.scale
            self.scene.burst(clamp(x, 0, WIDTH), clamp(y, 0, HEIGHT))

    def run(self):
        while self.running:
            self.clock.tick(FPS)
            for event in pygame.event.get():
                self.handle(event)
            if not self.running:
                break
            self.scene.update(self.clock.get_time() / 1000.0)
            self.scene.draw(self.canvas)
            self.present()

    def render_selftest(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        for _ in range(200):
            self.scene.update(1 / 60)
        self.scene.draw(self.canvas, show_hud=True)
        pygame.image.save(self.canvas, str(path))
        for _ in range(220):
            self.scene.update(1 / 60)
        poster = path.with_name(f"{path.stem}_poster{path.suffix}")
        self.scene.draw(self.canvas, show_hud=False, clean=True)
        pygame.image.save(self.canvas, str(poster))
        print(f"Preview saved: {path}")
        print(f"Poster saved:  {poster}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Анимированная открытка «С Днём Матери!»")
    parser.add_argument("--selftest", nargs="?", const=str(ROOT / "build" / "preview.png"))
    args = parser.parse_args(argv)
    if args.selftest:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    pygame.init()
    pygame.font.init()
    try:
        app = CardApp(headless=bool(args.selftest))
        if args.selftest:
            app.render_selftest(Path(args.selftest))
        else:
            app.run()
    finally:
        pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
