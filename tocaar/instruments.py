"""Instrumentos virtuais: geometria das zonas, desenho e mapeamento de som.

Todos os instrumentos vivem em coordenadas da interface (1280x720) e são
desenhados sobre a imagem espelhada da câmera, como num espelho.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import cv2
import numpy as np

from . import config as cfg
from . import gfx
from .audio import hz_to_midi, midi_to_hz, midi_to_name, note_to_midi, pt_name

W, H, C = cfg.W, cfg.H, cfg.C


@dataclass
class Zone:
    id: str
    label: str
    sub: str
    shape: str              # "circle" | "rect"
    c: tuple                # centro (x, y)
    size: tuple             # (r,) para círculo | (w, h) para retângulo
    sound: str
    color: tuple
    black: bool = False     # tecla preta (desenho/prioridade)
    extra: dict = field(default_factory=dict)

    def contains(self, p, margin=1.0):
        if self.shape == "circle":
            return math.hypot(p[0] - self.c[0], p[1] - self.c[1]) <= self.size[0] * margin
        w, h = self.size
        return abs(p[0] - self.c[0]) <= w / 2 * margin and abs(p[1] - self.c[1]) <= h / 2 * margin

    @property
    def r(self):
        return self.size[0] if self.shape == "circle" else max(self.size) / 2


class Instrument:
    key = "base"
    name = "Instrumento"
    tagline = ""
    color = C["any"]
    detector = "hand"       # "hand" | "finger" | "continuous"
    margin = 1.15           # tolerância da zona de acerto
    fall_to = "top"         # notas caem até o topo (piano) ou a ponta (kalimba) da zona

    def __init__(self):
        self.zones: list[Zone] = []
        self.flash: dict[str, tuple[float, float, tuple]] = {}   # zona -> (t, intensidade, cor)
        self.build()

    def build(self):
        pass

    def zone(self, zid):
        for z in self.zones:
            if z.id == zid:
                return z
        return None

    def hit_test(self, p):
        # teclas pretas / zonas pequenas têm prioridade
        for z in sorted(self.zones, key=lambda z: (not z.black, z.r)):
            if z.contains(p, self.margin):
                return z
        return None

    def sound(self, z: Zone, intensity: float):
        return z.sound, 0.35 + 0.65 * intensity

    def trigger(self, z: Zone, intensity: float, t: float, color=None):
        self.flash[z.id] = (t, intensity, color or z.color)

    def _flash_k(self, zid, t, dur=0.25):
        f = self.flash.get(zid)
        if not f:
            return 0.0, None
        k = 1 - (t - f[0]) / dur
        return (max(0.0, k) * (0.5 + 0.5 * f[1]), f[2]) if k > 0 else (0.0, None)

    def draw(self, img, glow, t, guide: dict | None = None):
        """guide: {zona: (cor, força 0..1)} — zonas a destacar (próxima nota)."""
        raise NotImplementedError

    def note_label(self, zid):
        z = self.zone(zid)
        return z.label if z else zid


# ======================================================================= bongô
class Bongo(Instrument):
    key = "bongo"
    name = "Bongô"
    tagline = "Ritmo, alternância de mãos e acentos"
    color = C["wood"]

    def build(self):
        self.zones = [
            Zone("M", "MACHO", "agudo", "circle", (W * 0.385, H * 0.70), (118,), "bongo_macho", C["gold"], extra={"squash": 0.56}),
            Zone("H", "HEMBRA", "grave", "circle", (W * 0.625, H * 0.69), (148,), "bongo_hembra", C["wood"], extra={"squash": 0.56}),
        ]

    def draw(self, img, glow, t, guide=None):
        guide = guide or {}
        # barra de ligação entre os tambores
        a, b = self.zones
        cv2.line(img, (int(a.c[0] + a.r * 0.8), int(a.c[1] + 40)), (int(b.c[0] - b.r * 0.8), int(b.c[1] + 40)),
                 C["metal"], 10, cv2.LINE_AA)
        for z in self.zones:
            k, fc = self._flash_k(z.id, t)
            r = z.r * (1 - 0.04 * k)
            cx, cy = z.c
            # corpo de madeira (vista em perspectiva)
            gfx.ellipse(img, (cx, cy + 34), (r * 1.02, r * 0.5), C["wood_dark"], 0.95)
            cv2.rectangle(img, (int(cx - r * 1.02), int(cy)), (int(cx + r * 1.02), int(cy + 34)), C["wood_dark"], -1)
            gfx.ellipse(img, (cx, cy), (r * 1.06, r * 0.56), C["wood"], 1.0)
            # pele
            skin = gfx.lerp_color(C["skin"], (255, 255, 255), k)
            gfx.ellipse(img, (cx, cy - 4), (r * 0.94, r * 0.48), skin, 0.97)
            gfx.ellipse(img, (cx, cy - 4), (r * 0.94, r * 0.48), C["metal"], 1.0, thickness=4)
            # aros e tarraxas
            for i in range(6):
                ang = math.pi * (0.1 + 0.8 * i / 5)
                px, py = cx + math.cos(ang) * r * 1.0, cy + math.sin(ang) * r * 0.53
                cv2.rectangle(img, (int(px - 4), int(py)), (int(px + 4), int(py + 26)), C["metal"], -1)
            if z.id in guide:
                col, s = guide[z.id]
                gfx.ellipse(img, (cx, cy - 4), (r * 0.94, r * 0.48), col, 0.25 + 0.35 * s)
                glow.circle((cx, cy), r * 0.8, gfx.scale_color(col, 0.55 * s))
            if k > 0:
                glow.circle((cx, cy), r * (1 + 0.3 * k), gfx.scale_color(fc, 0.8 * k))
            gfx.text(img, z.label, (cx, cy - 12), 26, C["wood_dark"], "mm")
            gfx.text(img, z.sub, (cx, cy + 16), 18, C["wood_dark"], "mm", bold=False)


# ======================================================================= bateria
class Drums(Instrument):
    key = "drums"
    name = "Bateria (pads)"
    tagline = "Grooves, coordenação e independência"
    color = C["right"]

    def build(self):
        # disposição espelhada e sem cruzar braços: mão esquerda cuida do lado
        # esquerdo da tela (prato, caixa, tom 1), a direita do chimbal e do tom 2
        P = [("C", "PRATO", "crash", (0.16, 0.36), 82, "crash", "#FFC247"),
             ("S", "CAIXA", "snare", (0.27, 0.70), 95, "snare", "#FF3D9A"),
             ("T1", "TOM 1", "agudo", (0.42, 0.40), 80, "tom1", "#29D3FF"),
             ("K", "BUMBO", "kick", (0.47, 0.78), 100, "kick", "#FF7A3D"),
             ("T2", "TOM 2", "grave", (0.60, 0.40), 84, "tom2", "#8B5CF6"),
             ("H", "CHIMBAL", "hi-hat", (0.70, 0.70), 92, "hihat", "#5CF29A")]
        self.zones = [Zone(i, l, s, "circle", (W * x, H * y), (r,), snd, cfg.hex2bgr(col))
                      for i, l, s, (x, y), r, snd, col in P]

    def draw(self, img, glow, t, guide=None):
        guide = guide or {}
        for z in self.zones:
            k, fc = self._flash_k(z.id, t)
            cx, cy = z.c
            r = z.r
            gfx.circle(img, (cx, cy), r, C["panel"], 0.78)
            gfx.circle(img, (cx, cy), r * 0.72, gfx.scale_color(z.color, 0.25 + 0.6 * k), 0.85)
            gfx.circle(img, (cx, cy), r, z.color, 1.0, thickness=4)
            glow.circle((cx, cy), r, gfx.scale_color(z.color, 0.35 + 0.6 * k), thickness=10)
            if z.id in guide:
                col, s = guide[z.id]
                gfx.circle(img, (cx, cy), r * 0.72, col, 0.25 + 0.4 * s)
                glow.circle((cx, cy), r * 0.9, gfx.scale_color(col, 0.6 * s))
            if k > 0:
                glow.circle((cx, cy), r * (1 + 0.35 * k), gfx.scale_color(fc, 0.9 * k))
            gfx.text(img, z.label, (cx, cy - 8), 24, C["text"], "mm")
            gfx.text(img, z.sub, (cx, cy + 18), 16, C["muted"], "mm", bold=False)


# ======================================================================= piano
class Piano(Instrument):
    key = "piano"
    name = "Piano"
    tagline = "Notas, escalas e melodias"
    color = C["text"]
    detector = "finger"
    margin = 1.0

    def build(self):
        first, last = note_to_midi("C4"), note_to_midi("C6")
        whites = [m for m in range(first, last + 1) if midi_to_name(m)[1] != "#"]
        kw = (W - 80) / len(whites)
        top, bottom = H * 0.53, H * 0.95
        self.kb = (40, top, W - 80, bottom - top)
        xs = {}
        for i, m in enumerate(whites):
            n = midi_to_name(m)
            x = 40 + kw * i
            xs[m] = x
            self.zones.append(Zone(n, pt_name(n), n, "rect", (x + kw / 2, (top + bottom) / 2),
                                   (kw - 4, bottom - top), f"piano_{n}", C["text"]))
        for m in range(first, last):
            n = midi_to_name(m)
            if n[1] == "#":
                x = xs[m - 1] + kw * 0.68
                h = (bottom - top) * 0.58
                self.zones.append(Zone(n, pt_name(n), n, "rect", (x + kw * 0.32, top + h / 2),
                                       (kw * 0.62, h), f"piano_{n}", C["violet"], black=True))

    def draw(self, img, glow, t, guide=None):
        guide = guide or {}
        x, y, w, h = self.kb
        gfx.rrect(img, (x - 12, y - 22, w + 24, h + 34), C["panel"], 0.85, 16)
        gfx.rrect(img, (x - 12, y - 14, w + 24, 6), C["violet"], 0.9, 3)
        for z in [z for z in self.zones if not z.black] + [z for z in self.zones if z.black]:
            k, fc = self._flash_k(z.id, t)
            zx, zy = z.c[0] - z.size[0] / 2, z.c[1] - z.size[1] / 2
            if z.black:
                base = gfx.lerp_color((30, 24, 28), fc or C["violet"], k)
                gfx.rrect(img, (zx, zy, *z.size), base, 1.0, 6)
                gfx.rrect(img, (zx + 6, zy + 4, z.size[0] - 12, z.size[1] * 0.75), gfx.lerp_color((62, 54, 60), base, k), 1.0, 4)
            else:
                base = gfx.lerp_color((236, 232, 240), fc or C["text"], k)
                gfx.rrect(img, (zx, zy, *z.size), base, 0.88, 8)
            if z.id in guide:
                col, s = guide[z.id]
                gfx.rrect(img, (zx, zy, *z.size), col, 0.35 + 0.45 * s, 8)
                glow.rect((zx, zy, *z.size), gfx.scale_color(col, 0.7 * s))
            if k > 0:
                glow.rect((zx, zy, *z.size), gfx.scale_color(fc or z.color, 0.8 * k))
            if not z.black:
                gfx.text(img, z.label, (z.c[0], zy + z.size[1] - 34), 20, (70, 55, 80), "mm")
                gfx.text(img, z.id, (z.c[0], zy + z.size[1] - 14), 13, (130, 115, 140), "mm", bold=False)


# ======================================================================= kalimba
class Kalimba(Instrument):
    key = "kalimba"
    name = "Kalimba"
    tagline = "Dedilhado suave e melodias simples"
    color = C["gold"]
    detector = "finger"
    margin = 1.1
    fall_to = "bottom"

    NOTES = ["C4", "D4", "E4", "F4", "G4", "A4", "B4", "C5", "D5", "E5", "F5"]

    def build(self):
        n = len(self.NOTES)
        # disposição tradicional: grave no centro, alternando esquerda/direita
        order = [None] * n
        mid = n // 2
        for i, note in enumerate(self.NOTES):
            off = (i + 1) // 2
            pos = mid - off if i % 2 == 1 else mid + off
            order[pos] = note
        tw, gap = 62, 12
        total = n * tw + (n - 1) * gap
        x0 = (W - total) / 2
        top = H * 0.40
        self.board = (x0 - 50, top - 30, total + 100, H * 0.58)
        for i, note in enumerate(order):
            rank = self.NOTES.index(note)
            length = H * (0.46 - 0.022 * rank)
            cx = x0 + i * (tw + gap) + tw / 2
            self.zones.append(Zone(note, pt_name(note), note, "rect", (cx, top + length / 2), (tw, length),
                                   f"kalimba_{note}", C["metal"]))

    def draw(self, img, glow, t, guide=None):
        guide = guide or {}
        x, y, w, h = self.board
        gfx.rrect(img, (x, y, w, h), C["wood"], 0.92, 40)
        gfx.circle(img, (x + w / 2, y + h * 0.78), 46, C["wood_dark"], 0.95)   # boca de som
        cv2.line(img, (int(x + 20), int(y + 40)), (int(x + w - 20), int(y + 40)), C["metal"], 8, cv2.LINE_AA)
        for z in self.zones:
            k, fc = self._flash_k(z.id, t, 0.5)
            zx, zy = z.c[0] - z.size[0] / 2, z.c[1] - z.size[1] / 2
            shake = math.sin(t * 90) * 3 * k
            col = gfx.lerp_color(C["metal"], fc or C["gold"], k)
            gfx.rrect(img, (zx + shake, zy, z.size[0], z.size[1]), col, 0.95, 22)
            if z.id in guide:
                g, s = guide[z.id]
                gfx.rrect(img, (zx, zy, *z.size), g, 0.35 + 0.45 * s, 22)
                glow.rect((zx, zy, *z.size), gfx.scale_color(g, 0.7 * s))
            if k > 0:
                glow.rect((zx, zy, *z.size), gfx.scale_color(fc or C["gold"], 0.7 * k))
            gfx.text(img, z.label, (z.c[0], zy + z.size[1] - 40), 18, (60, 50, 50), "mm")
            gfx.text(img, z.id[:-1], (z.c[0], zy + z.size[1] - 18), 14, (90, 80, 80), "mm", bold=False)


# ======================================================================= teremim
class Theremin(Instrument):
    key = "theremin"
    name = "Teremim"
    tagline = "Afinação no ar, sem tocar em nada"
    color = C["violet"]
    detector = "continuous"

    LOW, HIGH = note_to_midi("C3"), note_to_midi("C6")
    X0, X1 = W * 0.10, W * 0.90
    RULER_Y = H * 0.245

    def __init__(self):
        super().__init__()
        self.quantize = False
        self.cur_midi = None
        self.cur_amp = 0.0
        self.trail = []

    def x_to_midi(self, x):
        k = np.clip((x - self.X0) / (self.X1 - self.X0), 0, 1)
        return self.LOW + k * (self.HIGH - self.LOW)

    def midi_to_x(self, m):
        return self.X0 + (m - self.LOW) / (self.HIGH - self.LOW) * (self.X1 - self.X0)

    def update(self, hands, audio, t):
        """Mão direita (indicador) → altura; mão esquerda (altura) → volume."""
        r, l = hands.get("D"), hands.get("E")
        if r is None:
            self.cur_midi = None
            self.cur_amp = 0.0
            audio.theremin(False)
            return
        m = self.x_to_midi(r.points["t8"][0])
        if self.quantize:
            scale = [0, 2, 4, 5, 7, 9, 11]
            base = int(m // 12) * 12
            cands = [base + s + o for o in (-12, 0, 12) for s in scale]
            m = min(cands, key=lambda c: abs(c - m))
        amp = 0.55 if l is None else float(np.clip(1.15 - l.points["palm"][1] / (H * 0.85), 0, 1))
        self.cur_midi, self.cur_amp = m, amp
        audio.theremin(True, midi_to_hz(m), amp)
        self.trail.append((t, r.points["t8"].copy()))
        self.trail = [p for p in self.trail if t - p[0] < 0.6]

    def draw(self, img, glow, t, guide=None):
        y = int(self.RULER_Y)
        gfx.rrect(img, (self.X0 - 30, y - 46, self.X1 - self.X0 + 60, 100), C["panel"], 0.8, 18)
        for m in range(self.LOW, self.HIGH + 1):
            x = int(self.midi_to_x(m))
            n = midi_to_name(m)
            white = "#" not in n
            cv2.line(img, (x, y - (18 if white else 8)), (x, y + (18 if white else 8)),
                     C["muted"] if white else C["line"], 2, cv2.LINE_AA)
            if white:
                gfx.text(img, pt_name(n), (x, y + 34), 13, C["muted"], "mm", bold=False)
            if n.startswith("C") and "#" not in n:
                gfx.text(img, n, (x, y - 30), 14, C["text"], "mm")
        # antena estilizada
        ax = int(W * 0.95)
        cv2.line(img, (ax, int(H * 0.25)), (ax, int(H * 0.92)), C["metal"], 6, cv2.LINE_AA)
        glow.line((ax, H * 0.25), (ax, H * 0.92), gfx.scale_color(C["violet"], 0.5 + self.cur_amp * 0.5), 14)
        # volume
        vx, vy, vh = 40, int(H * 0.30), int(H * 0.55)
        gfx.rrect(img, (vx, vy, 26, vh), C["panel"], 0.85, 13)
        fill = int(vh * self.cur_amp)
        gfx.rrect(img, (vx, vy + vh - fill, 26, fill), C["left"], 0.95, 13)
        gfx.text(img, "VOLUME", (vx + 13, vy - 18), 14, C["left"], "mm")
        gfx.text(img, "mão esq.", (vx + 13, vy + vh + 18), 13, C["muted"], "mm", bold=False)
        if self.cur_midi is not None:
            x = self.midi_to_x(self.cur_midi)
            gfx.circle(img, (x, y), 14, C["right"], 1.0)
            glow.circle((x, y), 30, gfx.scale_color(C["right"], 0.9))
            name = midi_to_name(int(round(self.cur_midi)))
            cents = int(round((self.cur_midi - round(self.cur_midi)) * 100))
            gfx.text(img, f"{pt_name(name)}  {name}  {cents:+d}¢", (x, y + 70), 22, C["text"], "mm")
            for i in range(1, len(self.trail)):
                a, b = self.trail[i - 1][1], self.trail[i][1]
                k = 1 - (t - self.trail[i][0]) / 0.6
                glow.line(a, b, gfx.scale_color(C["right"], k), 10)
        if guide:
            for zid, (col, s) in guide.items():
                if zid in ("*",):
                    continue
                x = self.midi_to_x(note_to_midi(zid))
                cv2.line(img, (int(x), y - 40), (int(x), int(H * 0.95)), col, 2, cv2.LINE_AA)
                gfx.rrect(img, (x - 50, y - 40, 100, 80), col, 0.18 + 0.25 * s, 14)
                glow.line((x, y - 40), (x, H * 0.95), gfx.scale_color(col, 0.5 * s), 10)

    def note_label(self, zid):
        return f"{pt_name(zid)} ({zid})"


INSTRUMENTS = [Bongo, Drums, Piano, Kalimba, Theremin]


def make(key: str) -> Instrument:
    for cls in INSTRUMENTS:
        if cls.key == key:
            return cls()
    raise KeyError(key)
