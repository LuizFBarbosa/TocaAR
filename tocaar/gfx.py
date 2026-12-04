"""Primitivas gráficas sobre OpenCV: texto com fontes TrueType (Pillow, com
cache), formas translúcidas, brilho neon e partículas."""
from __future__ import annotations

import math
import random
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import config as cfg

_FONT_CANDIDATES = {
    True: ["C:/Windows/Fonts/bahnschrift.ttf", "C:/Windows/Fonts/segoeuib.ttf",
           "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
           "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"],
    False: ["C:/Windows/Fonts/bahnschrift.ttf", "C:/Windows/Fonts/segoeui.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
}


@lru_cache(maxsize=64)
def font(size: int, bold: bool = True):
    for path in _FONT_CANDIDATES[bold]:
        try:
            f = ImageFont.truetype(path, size)
            if "bahnschrift" in path:
                try:
                    f.set_variation_by_name("Bold" if bold else "SemiLight")
                except Exception:
                    pass
            return f
        except OSError:
            continue
    return ImageFont.load_default()


@lru_cache(maxsize=2048)
def _sprite(s: str, size: int, color: tuple, bold: bool):
    f = font(size, bold)
    l, t, r, b = f.getbbox(s or " ")
    w, h = max(1, r - l + 4), max(1, b - t + 4)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    bgr = color
    d.text((2 - l, 2 - t), s, font=f, fill=(bgr[2], bgr[1], bgr[0], 255))
    arr = np.asarray(im)
    rgb = arr[..., :3][..., ::-1].astype(np.float32)   # -> BGR
    a = arr[..., 3:4].astype(np.float32) / 255.0
    return rgb, a


def text_size(s: str, size: int, bold: bool = True):
    rgb, _ = _sprite(s, size, (255, 255, 255), bold)
    return rgb.shape[1], rgb.shape[0]


def text(img, s, pos, size=24, color=cfg.C["text"], anchor="lt", bold=True, alpha=1.0):
    """anchor: dois caracteres — horizontal (l/m/r) + vertical (t/m/b)."""
    if not s:
        return (0, 0)
    rgb, a = _sprite(str(s), int(size), tuple(int(c) for c in color), bold)
    h, w = a.shape[:2]
    x, y = int(pos[0]), int(pos[1])
    if anchor[0] == "m":
        x -= w // 2
    elif anchor[0] == "r":
        x -= w
    if anchor[1] == "m":
        y -= h // 2
    elif anchor[1] == "b":
        y -= h
    _blit(img, rgb, a * alpha, x, y)
    return (w, h)


def _blit(img, rgb, a, x, y):
    H, W = img.shape[:2]
    h, w = a.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x0 >= x1 or y0 >= y1:
        return
    sx, sy = x0 - x, y0 - y
    roi = img[y0:y1, x0:x1].astype(np.float32)
    aa = a[sy:sy + (y1 - y0), sx:sx + (x1 - x0)]
    roi = roi * (1 - aa) + rgb[sy:sy + (y1 - y0), sx:sx + (x1 - x0)] * aa
    img[y0:y1, x0:x1] = roi.astype(np.uint8)


def wrap(s: str, size: int, max_w: int, bold=False):
    words, lines, cur = s.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if text_size(test, size, bold)[0] > max_w and cur:
            lines.append(cur)
            cur = w
        else:
            cur = test
    if cur:
        lines.append(cur)
    return lines


# ----------------------------------------------------------------- formas
def _roi(img, x0, y0, x1, y1, pad=0):
    H, W = img.shape[:2]
    return max(int(x0) - pad, 0), max(int(y0) - pad, 0), min(int(x1) + pad, W), min(int(y1) + pad, H)


def rrect(img, rect, color, alpha=1.0, radius=14, thickness=-1):
    """Retângulo arredondado (preenchido se thickness=-1), com transparência."""
    x, y, w, h = [int(v) for v in rect]
    r = int(max(0, min(radius, w // 2, h // 2)))
    x0, y0, x1, y1 = _roi(img, x, y, x + w, y + h, pad=abs(thickness) + 2)
    if x0 >= x1 or y0 >= y1:
        return
    roi = img[y0:y1, x0:x1]
    over = roi.copy()
    ox, oy = x - x0, y - y0
    t = thickness
    if t < 0:
        cv2.rectangle(over, (ox + r, oy), (ox + w - r, oy + h), color, -1, cv2.LINE_AA)
        cv2.rectangle(over, (ox, oy + r), (ox + w, oy + h - r), color, -1, cv2.LINE_AA)
        for cx, cy in ((ox + r, oy + r), (ox + w - r, oy + r), (ox + r, oy + h - r), (ox + w - r, oy + h - r)):
            cv2.circle(over, (cx, cy), r, color, -1, cv2.LINE_AA)
    else:
        cv2.line(over, (ox + r, oy), (ox + w - r, oy), color, t, cv2.LINE_AA)
        cv2.line(over, (ox + r, oy + h), (ox + w - r, oy + h), color, t, cv2.LINE_AA)
        cv2.line(over, (ox, oy + r), (ox, oy + h - r), color, t, cv2.LINE_AA)
        cv2.line(over, (ox + w, oy + r), (ox + w, oy + h - r), color, t, cv2.LINE_AA)
        for (cx, cy), a0 in (((ox + r, oy + r), 180), ((ox + w - r, oy + r), 270),
                             ((ox + w - r, oy + h - r), 0), ((ox + r, oy + h - r), 90)):
            cv2.ellipse(over, (cx, cy), (r, r), 0, a0, a0 + 90, color, t, cv2.LINE_AA)
    if alpha >= 1:
        roi[:] = over
    else:
        cv2.addWeighted(over, alpha, roi, 1 - alpha, 0, dst=roi)


def circle(img, c, r, color, alpha=1.0, thickness=-1):
    r = int(max(r, 1))
    x0, y0, x1, y1 = _roi(img, c[0] - r, c[1] - r, c[0] + r, c[1] + r, pad=abs(thickness) + 2)
    if x0 >= x1 or y0 >= y1:
        return
    roi = img[y0:y1, x0:x1]
    over = roi.copy()
    cv2.circle(over, (int(c[0]) - x0, int(c[1]) - y0), r, color, thickness, cv2.LINE_AA)
    if alpha >= 1:
        roi[:] = over
    else:
        cv2.addWeighted(over, alpha, roi, 1 - alpha, 0, dst=roi)


def ellipse(img, c, axes, color, alpha=1.0, thickness=-1, angle=0):
    ax, ay = int(max(axes[0], 1)), int(max(axes[1], 1))
    m = max(ax, ay)
    x0, y0, x1, y1 = _roi(img, c[0] - m, c[1] - m, c[0] + m, c[1] + m, pad=abs(thickness) + 2)
    if x0 >= x1 or y0 >= y1:
        return
    roi = img[y0:y1, x0:x1]
    over = roi.copy()
    cv2.ellipse(over, (int(c[0]) - x0, int(c[1]) - y0), (ax, ay), angle, 0, 360, color, thickness, cv2.LINE_AA)
    if alpha >= 1:
        roi[:] = over
    else:
        cv2.addWeighted(over, alpha, roi, 1 - alpha, 0, dst=roi)


def arc(img, c, r, frac, color, thickness=6, start=-90):
    if frac <= 0:
        return
    cv2.ellipse(img, (int(c[0]), int(c[1])), (int(r), int(r)), 0, start, start + 360 * min(frac, 1),
                color, thickness, cv2.LINE_AA)


def lerp_color(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def scale_color(c, k):
    return tuple(int(min(255, v * k)) for v in c)


def gradient_v(h, w, top, bottom):
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    a, b = np.array(top, np.float32), np.array(bottom, np.float32)
    return np.broadcast_to(a + (b - a) * t, (h, w, 3)).astype(np.uint8)


# ----------------------------------------------------------------- brilho
class Glow:
    """Camada de brilho neon em 1/4 da resolução (borrada e somada ao quadro).
    Desenhar e borrar em baixa resolução custa ~16x menos e o brilho é difuso
    de qualquer forma."""

    F = 4

    def __init__(self, w=cfg.W, h=cfg.H):
        self.w, self.h = w // self.F, h // self.F
        self.layer = np.zeros((self.h, self.w, 3), np.uint8)
        self.dirty = False

    def _p(self, p):
        return int(p[0] / self.F), int(p[1] / self.F)

    def circle(self, c, r, color, thickness=-1):
        cv2.circle(self.layer, self._p(c), max(1, int(r / self.F)), color,
                   thickness if thickness < 0 else max(1, thickness // self.F))
        self.dirty = True

    def line(self, a, b, color, thickness=4):
        cv2.line(self.layer, self._p(a), self._p(b), color, max(1, thickness // self.F))
        self.dirty = True

    def rect(self, rect, color, thickness=-1):
        x, y, w, h = rect
        cv2.rectangle(self.layer, self._p((x, y)), self._p((x + w, y + h)), color,
                      thickness if thickness < 0 else max(1, thickness // self.F))
        self.dirty = True

    def apply(self, img, strength=1.0):
        if not self.dirty:
            return
        g = cv2.GaussianBlur(self.layer, (0, 0), 4.5)
        g = cv2.resize(g, (img.shape[1], img.shape[0]))
        cv2.addWeighted(img, 1.0, g, strength, 0, dst=img)
        self.layer[:] = 0
        self.dirty = False


# ----------------------------------------------------------------- partículas
class Particles:
    def __init__(self):
        self.p = []   # [x, y, vx, vy, life, max_life, color, size]

    def burst(self, pos, color, n=18, speed=380, size=5):
        for _ in range(n):
            a = random.uniform(0, 2 * math.pi)
            s = random.uniform(0.3, 1.0) * speed
            life = random.uniform(0.35, 0.8)
            self.p.append([pos[0], pos[1], math.cos(a) * s, math.sin(a) * s - 120, life, life, color,
                           random.uniform(0.6, 1.2) * size])

    def update_draw(self, img, glow: Glow, dt):
        alive = []
        for q in self.p:
            q[4] -= dt
            if q[4] <= 0:
                continue
            q[0] += q[2] * dt
            q[1] += q[3] * dt
            q[3] += 520 * dt
            q[2] *= 0.98
            k = q[4] / q[5]
            r = max(1, int(q[7] * k))
            cv2.circle(img, (int(q[0]), int(q[1])), r, q[6], -1)
            if r > 3:
                glow.circle((q[0], q[1]), r * 2.5, scale_color(q[6], 0.6 * k))
            alive.append(q)
        self.p = alive


class Ripples:
    def __init__(self):
        self.r = []  # [x, y, r0, life, max, color]

    def add(self, pos, r0, color, life=0.45, squash=1.0):
        self.r.append([pos[0], pos[1], r0, life, life, color, squash])

    def update_draw(self, img, dt):
        alive = []
        for q in self.r:
            q[3] -= dt
            if q[3] <= 0:
                continue
            k = 1 - q[3] / q[4]
            r = q[2] * (1 + 0.7 * k)
            ellipse(img, (q[0], q[1]), (r, r * q[6]), q[5], alpha=0.9 * (1 - k), thickness=3)
            alive.append(q)
        self.r = alive
