"""Telas do TocaAR: menu, hub do instrumento, sessão de prática e resultados."""
from __future__ import annotations

import math
import random

import cv2
import numpy as np

from . import config as cfg
from . import gfx
from .audio import midi_to_hz, note_to_midi
from .gestures import FingerStrikes, HandStrikes, Strike
from .instruments import INSTRUMENTS, make
from .lessons import CALIBRATION, for_instrument
from .scoring import GRADE_COLOR, Judge, Note

W, H, C = cfg.W, cfg.H, cfg.C
HC = cfg.HAND_COLOR

KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT = 2490368, 2621440, 2424832, 2555904
KEY_ENTER, KEY_ESC, KEY_SPACE = 13, 27, 32
TEST_KEYS = "asdfghjklzxcvbn"


# ===================================================================== base
class Scene:
    show_hands_over = True

    def __init__(self, app):
        self.app = app
        self.buttons: list[tuple[str, tuple]] = []   # (id, rect) para seleção por dedo
        self.t0 = app.now

    def update(self, t, dt, hands):
        pass

    def draw_world(self, img, glow, t):
        pass

    def draw_hud(self, img, t):
        pass

    def on_key(self, k):
        pass

    def on_click(self, bid):
        pass

    def hit_button(self, p):
        for bid, (x, y, w, h) in self.buttons:
            if x <= p[0] <= x + w and y <= p[1] <= y + h:
                return bid
        return None


def button(img, rect, label, sub="", color=C["any"], hover=0.0, selected=False, glow=None, size=26):
    x, y, w, h = rect
    gfx.rrect(img, rect, C["panel"], 0.82, 18)
    if selected or hover > 0:
        gfx.rrect(img, rect, color, 0.18 + 0.25 * hover, 18)
    gfx.rrect(img, rect, color if (selected or hover > 0) else C["line"], 1.0, 18, thickness=3)
    if hover > 0:
        gfx.rrect(img, (x + 8, y + h - 10, (w - 16) * hover, 4), color, 1.0, 2)
    if sub:
        gfx.text(img, label, (x + w / 2, y + h / 2 - 11), size, C["text"], "mm")
        gfx.text(img, sub, (x + w / 2, y + h / 2 + 17), 15, C["muted"], "mm", bold=False)
    else:
        gfx.text(img, label, (x + w / 2, y + h / 2), size, C["text"], "mm")


def star(img, c, r, color, filled=True):
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((c[0] + math.cos(a) * rr, c[1] + math.sin(a) * rr))
    pts = np.array(pts, np.int32)
    if filled:
        cv2.fillPoly(img, [pts], color, cv2.LINE_AA)
    else:
        cv2.polylines(img, [pts], True, color, 2, cv2.LINE_AA)


def icon(img, key, c, s, color):
    x, y = c
    if key == "bongo":
        for dx, r in ((-0.32, 0.3), (0.34, 0.38)):
            gfx.ellipse(img, (x + dx * s, y + 0.12 * s), (r * s, r * 0.5 * s), C["wood_dark"])
            gfx.ellipse(img, (x + dx * s, y), (r * s, r * 0.5 * s), C["skin"])
            gfx.ellipse(img, (x + dx * s, y), (r * s, r * 0.5 * s), C["wood"], thickness=3)
    elif key == "drums":
        for (dx, dy, r, col) in ((-0.35, 0.15, 0.25, C["right"]), (0.3, 0.2, 0.28, cfg.hex2bgr("#FF7A3D")),
                                 (-0.05, -0.25, 0.22, C["left"]), (0.38, -0.3, 0.18, C["gold"])):
            gfx.circle(img, (x + dx * s, y + dy * s), r * s, col, thickness=4)
    elif key == "piano":
        for i in range(7):
            gfx.rrect(img, (x - 0.56 * s + i * 0.16 * s, y - 0.35 * s, 0.15 * s, 0.7 * s), C["text"], 1, 3)
        for i in (0, 1, 3, 4, 5):
            gfx.rrect(img, (x - 0.46 * s + i * 0.16 * s, y - 0.35 * s, 0.1 * s, 0.42 * s), (30, 24, 28), 1, 3)
    elif key == "kalimba":
        gfx.rrect(img, (x - 0.55 * s, y - 0.45 * s, 1.1 * s, 0.9 * s), C["wood"], 1, int(0.2 * s))
        for i in range(7):
            ln = 0.6 - abs(i - 3) * 0.08
            gfx.rrect(img, (x - 0.45 * s + i * 0.13 * s, y - 0.35 * s, 0.09 * s, ln * s), C["metal"], 1, 5)
    elif key == "theremin":
        pts = [(x - 0.6 * s + i * 1.2 * s / 40, y + math.sin(i / 40 * 4 * math.pi) * 0.25 * s * (i / 40))
               for i in range(41)]
        cv2.polylines(img, [np.array(pts, np.int32)], False, color, 4, cv2.LINE_AA)
        cv2.line(img, (int(x + 0.62 * s), int(y - 0.5 * s)), (int(x + 0.62 * s), int(y + 0.5 * s)), C["metal"], 4)


def background_title(img, t, title, subtitle):
    gfx.text(img, title, (W / 2, 70), 60, C["text"], "mm")
    gfx.text(img, subtitle, (W / 2, 118), 20, C["muted"], "mm", bold=False)


def equalizer(img, glow, t, y=H - 22):
    """Barrinhas de equalizador decorativas no rodapé."""
    n = 64
    bw = W / n
    for i in range(n):
        v = 0.5 + 0.5 * math.sin(t * 2.3 + i * 0.45) * math.sin(t * 1.1 + i * 0.13)
        h = 6 + 26 * v
        col = gfx.lerp_color(C["left"], C["right"], i / n)
        cv2.rectangle(img, (int(i * bw + 2), int(y - h)), (int((i + 1) * bw - 2), int(y)), col, -1)
        glow.rect((i * bw, y - h, bw, h), gfx.scale_color(col, 0.35))


# ===================================================================== menu
class MenuScene(Scene):
    def __init__(self, app):
        super().__init__(app)
        self.sel = 0
        cw, ch, gap = 216, 270, 22
        x0 = (W - (5 * cw + 4 * gap)) / 2
        self.cards = []
        for i, cls in enumerate(INSTRUMENTS):
            r = (x0 + i * (cw + gap), 190, cw, ch)
            self.cards.append((cls, r))
            self.buttons.append((cls.key, r))
        self.buttons.append(("calib", (W / 2 - 330, 500, 310, 64)))
        self.buttons.append(("quit", (W / 2 + 20, 500, 310, 64)))

    def draw_hud(self, img, t):
        app = self.app
        glow = app.glow
        title = "TocaAR"
        gfx.text(img, title, (W / 2 + 3, 78), 84, C["violet"], "mm")
        gfx.text(img, title, (W / 2, 75), 84, C["text"], "mm")
        gfx.text(img, "instrumento virtual guiado  •  aprenda tocando no ar", (W / 2, 140), 22, C["muted"], "mm",
                 bold=False)
        for i, (cls, r) in enumerate(self.cards):
            x, y, w, h = r
            hov = app.dwell_progress if app.dwell_target == cls.key else 0.0
            sel = i == self.sel
            gfx.rrect(img, r, C["panel"], 0.86, 22)
            col = cls.color if cls.key != "piano" else C["left"]
            if sel or hov:
                gfx.rrect(img, r, col, 0.12 + 0.25 * hov, 22)
            gfx.rrect(img, r, col if (sel or hov) else C["line"], 1, 22, thickness=3)
            icon(img, cls.key, (x + w / 2, y + 80), 120, col)
            gfx.text(img, f"{i + 1}", (x + 18, y + 16), 18, C["muted"], "lt")
            gfx.text(img, cls.name, (x + w / 2, y + 160), 26, C["text"], "mm")
            for j, line in enumerate(gfx.wrap(cls.tagline, 15, w - 30)):
                gfx.text(img, line, (x + w / 2, y + 190 + j * 19), 15, C["muted"], "mm", bold=False)
            lessons = for_instrument(cls.key)
            got = sum(app.progress.lesson(l.id)["stars"] for l in lessons)
            star(img, (x + w / 2 - 34, y + h - 28), 11, C["gold"])
            gfx.text(img, f"{got}/{len(lessons) * 3}", (x + w / 2 - 16, y + h - 28), 18, C["gold"], "lm")
            if hov:
                gfx.rrect(img, (x + 14, y + h - 8, (w - 28) * hov, 4), col, 1, 2)
        button(img, self.buttons[-2][1], "Calibrar latência", f"atual: {self.app.progress.latency_ms} ms",
               C["left"], app.dwell_progress if app.dwell_target == "calib" else 0)
        button(img, self.buttons[-1][1], "Sair", "Esc", C["bad"],
               app.dwell_progress if app.dwell_target == "quit" else 0)
        hint = ("Aponte o indicador para um cartão e segure  •  ou use as teclas 1-5, setas e Enter"
                if app.has_camera else "Sem câmera: use o teclado (1-5, setas, Enter)  •  teclas A S D F... tocam as zonas")
        gfx.text(img, hint, (W / 2, 600), 17, C["muted"], "mm", bold=False)
        equalizer(img, glow, t)

    def on_key(self, k):
        if k in (KEY_LEFT, ord("a")):
            self.sel = (self.sel - 1) % 5
        elif k in (KEY_RIGHT, ord("d")):
            self.sel = (self.sel + 1) % 5
        elif k in (KEY_ENTER, KEY_SPACE):
            self.on_click(INSTRUMENTS[self.sel].key)
        elif ord("1") <= k <= ord("5"):
            self.on_click(INSTRUMENTS[k - ord("1")].key)
        elif k in (ord("c"), ord("C")):
            self.on_click("calib")
        elif k == KEY_ESC:
            self.on_click("quit")

    def on_click(self, bid):
        self.app.audio.play("ui_select")
        if bid == "quit":
            self.app.running = False
        elif bid == "calib":
            self.app.push(PlayScene(self.app, "bongo", CALIBRATION, "calib"))
        else:
            self.app.push(HubScene(self.app, bid))


# ===================================================================== hub
MODES = [("aula", "AULA", "guiada, com professor", C["good"]),
         ("demo", "DEMONSTRAÇÃO", "veja e ouça primeiro", C["left"]),
         ("jogo", "JOGO", "acelera a cada volta", C["right"]),
         ("livre", "LIVRE", "toque sem regras", C["gold"])]


class HubScene(Scene):
    def __init__(self, app, key):
        super().__init__(app)
        self.key = key
        self.inst = make(key)
        self.lessons = for_instrument(key)
        self.sel = 0
        for i in range(len(self.lessons)):
            if app.progress.unlocked(self.lessons, i):
                self.sel = i
        for i, (mid, *_rest) in enumerate(MODES):
            self.buttons.append((mid, (60, 200 + i * 92, 330, 78)))
        self.buttons.append(("back", (60, 200 + 4 * 92 + 10, 330, 56)))
        for i, l in enumerate(self.lessons):
            self.buttons.append((f"L{i}", (440, 176 + i * 72, 780, 62)))

    def update(self, t, dt, hands):
        tgt = self.app.dwell_target
        if tgt and tgt.startswith("L"):
            i = int(tgt[1:])
            if self.app.progress.unlocked(self.lessons, i):
                self.sel = i

    def draw_hud(self, img, t):
        app = self.app
        gfx.rrect(img, (0, 0, W, H), C["bg"], 0.55, 0)
        icon(img, self.key, (110, 95), 90, self.inst.color)
        gfx.text(img, self.inst.name, (190, 78), 44, C["text"], "lm")
        gfx.text(img, self.inst.tagline, (190, 118), 19, C["muted"], "lm", bold=False)
        gfx.text(img, "MODO", (60, 172), 15, C["muted"], "lb")
        for mid, label, sub, col in MODES:
            r = dict(self.buttons)[mid]
            button(img, r, label, sub, col, app.dwell_progress if app.dwell_target == mid else 0)
        button(img, dict(self.buttons)["back"], "Voltar", "", C["line"],
               app.dwell_progress if app.dwell_target == "back" else 0, size=22)
        gfx.text(img, "EXERCÍCIOS  (o dedo seleciona; segure para começar a AULA)", (440, 160), 15, C["muted"], "lb")
        for i, l in enumerate(self.lessons):
            bid, (x, y, w, h) = f"L{i}", dict(self.buttons)[f"L{i}"]
            unlocked = app.progress.unlocked(self.lessons, i)
            pr = app.progress.lesson(l.id)
            sel = i == self.sel
            hov = app.dwell_progress if app.dwell_target == bid and unlocked else 0
            gfx.rrect(img, (x, y, w, h), C["panel2"] if sel else C["panel"], 0.9, 16)
            if sel:
                gfx.rrect(img, (x, y, w, h), C["good"], 1, 16, thickness=3)
            if hov:
                gfx.rrect(img, (x + 10, y + h - 8, (w - 20) * hov, 4), C["good"], 1, 2)
            gfx.circle(img, (x + 36, y + h / 2), 20, C["violet"] if unlocked else C["line"])
            gfx.text(img, str(i + 1) if unlocked else "×", (x + 36, y + h / 2), 20, C["text"], "mm")
            col = C["text"] if unlocked else C["muted"]
            gfx.text(img, l.title, (x + 72, y + 20), 22, col, "lm")
            gfx.text(img, f"{l.goal}  •  {l.bpm} BPM", (x + 72, y + 44), 15, C["muted"], "lm", bold=False)
            for s in range(3):
                star(img, (x + w - 100 + s * 30, y + h / 2), 11, C["gold"], filled=s < pr["stars"])
            if pr["plays"]:
                gfx.text(img, f"{int(pr['best'] * 100)}%", (x + w - 136, y + h / 2), 16, C["muted"], "rm")
        l = self.lessons[self.sel]
        gfx.rrect(img, (440, H - 96, 780, 70), C["panel"], 0.9, 16)
        gfx.text(img, "DICA DO PROFESSOR", (460, H - 80), 13, C["gold"], "lm")
        gfx.text(img, l.tip, (460, H - 52), 18, C["text"], "lm", bold=False)
        gfx.text(img, "Setas escolhem  •  Enter = Aula  •  D = Demonstração  •  J = Jogo  •  L = Livre  •  Esc volta",
                 (W / 2, H - 12), 14, C["muted"], "mb", bold=False)

    def on_key(self, k):
        if k == KEY_UP:
            self.sel = max(0, self.sel - 1)
        elif k == KEY_DOWN:
            if self.sel + 1 < len(self.lessons) and self.app.progress.unlocked(self.lessons, self.sel + 1):
                self.sel += 1
        elif k in (KEY_ENTER, KEY_SPACE):
            self.on_click("aula")
        elif k in (ord("d"), ord("D")):
            self.on_click("demo")
        elif k in (ord("j"), ord("J")):
            self.on_click("jogo")
        elif k in (ord("l"), ord("L")):
            self.on_click("livre")
        elif k == KEY_ESC:
            self.on_click("back")

    def on_click(self, bid):
        self.app.audio.play("ui_select")
        if bid == "back":
            self.app.pop()
        elif bid.startswith("L"):
            i = int(bid[1:])
            if self.app.progress.unlocked(self.lessons, i):
                self.sel = i
                self.app.push(PlayScene(self.app, self.key, self.lessons[i], "aula"))
        elif bid == "livre":
            self.app.push(PlayScene(self.app, self.key, None, "livre"))
        else:
            self.app.push(PlayScene(self.app, self.key, self.lessons[self.sel], bid))


# ===================================================================== prática
class Popup:
    def __init__(self, text, sub, pos, color, t):
        self.text, self.sub, self.pos, self.color, self.t = text, sub, pos, color, t


class PlayScene(Scene):
    """Uma sessão: aula (guiada), demo (o app toca), jogo, livre ou calibração."""

    def __init__(self, app, key, lesson, mode):
        super().__init__(app)
        self.key, self.lesson, self.mode = key, lesson, mode
        self.inst = make(key)
        self.pitch = self.inst.detector == "continuous"
        if self.inst.detector == "finger":
            self.det = FingerStrikes()
        elif not self.pitch:
            self.det = HandStrikes()
        else:
            self.det = None
        self.metronome = mode in ("aula", "calib", "demo", "jogo")
        self.bpm = lesson.bpm if lesson else 90
        self.popups: list[Popup] = []
        self.hint, self.hint_t = "", -9
        self.paused_at = None
        self.paused_total = 0.0
        self.energy = 1.0
        self.last_intensity = 0.0
        self.hits = 0
        self.live_cents = None
        self.finished = False
        self.bot = mode == "demo" or app.autoplay
        self.bot_judge = app.autoplay and mode != "demo"
        self._build_timeline()
        self.buttons = []
        self.key_queue: list[Strike] = []
        self.free_beat = None
        if mode == "livre":
            self.metronome = False

    # ------------------------------------------------------------ linha do tempo
    def _build_timeline(self):
        self.notes: list[Note] = []
        self.beats: list[tuple[float, bool]] = []
        L = self.lesson
        if L is None:
            self.start = self.app.now + 0.2
            self.end_ms = float("inf")
            self.judge = None
            return
        bpb = L.beats_per_bar
        countin = 2 if self.mode in ("aula", "demo", "calib") else 1
        mspb0 = 60000 / self.bpm
        loops = L.loops if self.mode != "jogo" else 8
        for i in range(countin * bpb):
            self.beats.append(((i - countin * bpb) * mspb0, i % bpb == 0))
        t = 0.0
        self.loop_bpm = []
        for lp in range(loops):
            bpm = self.bpm + (6 * lp if self.mode == "jogo" else 0)
            self.loop_bpm.append((t, bpm))
            mspb = 60000 / bpm
            for ev in L.events:
                self.notes.append(Note(t + ev.beat * mspb, ev.zone, ev.hand, ev.accent, ev.dur * mspb,
                                       loop=lp, lead_ms=(2.0 if self.mode != "jogo" else 2.5) * mspb))
            for b in range(int(L.length)):
                self.beats.append((t + b * mspb, b % bpb == 0))
            t += L.length * mspb
        self.end_ms = t + 0.6 * mspb0
        self.start = self.app.now + countin * bpb * mspb0 / 1000 + 0.6
        self.next_beat = 0
        self.judge = Judge(self.notes, zone_label=self.inst.note_label)

    def song_ms(self, t=None):
        t = self.app.now if t is None else t
        paused = self.paused_total + ((t - self.paused_at) if self.paused_at else 0)
        return (t - self.start - paused) * 1000

    def current_bpm(self, ms):
        if not getattr(self, "loop_bpm", None):
            return self.bpm
        bpm = self.loop_bpm[0][1]
        for st, b in self.loop_bpm:
            if ms >= st:
                bpm = b
        return bpm

    # ------------------------------------------------------------ atualização
    def update(self, t, dt, hands):
        if self.paused_at:
            return
        ms = self.song_ms(t)
        # metrônomo
        if self.metronome and self.lesson:
            while self.next_beat < len(self.beats) and self.beats[self.next_beat][0] <= ms:
                bt, down = self.beats[self.next_beat]
                if ms - bt < 120:
                    self.app.audio.play("click_hi" if down else "click_lo", 0.6 if bt < 0 else 0.35)
                self.next_beat += 1
        if self.metronome and self.lesson is None:
            b = math.floor(ms / (60000 / self.bpm))
            if b != self.free_beat:
                self.free_beat = b
                self.app.audio.play("click_hi" if b % 4 == 0 else "click_lo", 0.35)
        # instrumento contínuo (teremim)
        if self.pitch:
            if not self.bot:
                self.inst.update(hands, self.app.audio, t)
            if self.judge and ms >= 0:
                self.live_cents = self.judge.on_pitch(ms, self.inst.cur_midi, self.inst.cur_amp, dt * 1000)
        # golpes
        strikes: list[Strike] = []
        if self.det is not None:
            strikes = self.det.update(hands)
        strikes += self.key_queue
        self.key_queue = []
        if self.bot:
            strikes += self._bot_strikes(ms)
        for s in strikes:
            self._on_strike(s, t)
        # notas perdidas / notas do teremim encerradas
        if self.judge and not (self.bot and not self.bot_judge):
            for j in self.judge.update(ms, pitch=self.pitch):
                self._show_judgement(j, t)
        # fim
        if self.lesson and ms > self.end_ms and not self.finished:
            self._finish()
        if self.mode == "jogo" and self.energy <= 0 and not self.finished:
            self._finish()

    def _bot_strikes(self, ms):
        out = []
        for n in self.notes:
            if getattr(n, "_bot", False) or n.t_ms > ms:
                continue
            n._bot = True
            if self.pitch:
                self.inst.cur_midi = note_to_midi(n.zone) + random.uniform(-0.2, 0.2)
                self.inst.cur_amp = 0.7
                self.app.audio.theremin(True, midi_to_hz(self.inst.cur_midi), 0.6)
                continue
            z = self.inst.zone(n.zone) if n.zone != "*" else self.inst.zones[0]
            if z is None:
                continue
            jitter = random.gauss(0, 25) if self.bot_judge else 0
            side = n.hand if n.hand != "*" else ("D" if z.c[0] > W / 2 else "E")
            st = Strike(side, np.array(z.c, float), self.start + (n.t_ms + jitter) / 1000 + self.paused_total,
                        0.9 if n.accent else 0.55, "bot")
            st.zone_hint = z
            out.append(st)
        if self.pitch and ms > self.end_ms - 400:
            self.app.audio.theremin(False)
        return out

    def _on_strike(self, s: Strike, t):
        z = getattr(s, "zone_hint", None) or self.inst.hit_test(s.pos)
        if z is None:
            return
        snd, gain = self.inst.sound(z, s.intensity)
        self.app.audio.play(snd, gain)
        col = HC[s.side]
        self.inst.trigger(z, s.intensity, t, col)
        self.app.particles.burst(s.pos if s.source != "bot" else z.c, col, n=int(10 + 18 * s.intensity))
        self.app.ripples.add(z.c, z.r if z.shape == "circle" else min(z.size) / 2, col,
                             squash=z.extra.get("squash", 1.0))
        self.last_intensity = s.intensity
        self.hits += 1
        if not self.judge or (self.bot and not self.bot_judge):
            return
        ms = self.song_ms(s.t) - self.app.progress.latency_ms * (s.source not in ("bot", "key"))
        if ms < -cfg.MISS_AFTER_MS:
            return
        j = self.judge.on_strike(z.id, s.side, ms, s.intensity)
        if j:
            self._show_judgement(j, t, z)

    def _show_judgement(self, j, t, z=None):
        n = j.note
        if z is None and n is not None:
            z = self.inst.zone(n.zone) if n.zone != "*" else None
        if z is None:
            pos = (W / 2, H * 0.35)
        elif z.shape == "circle":
            pos = (z.c[0], z.c[1] - z.r * z.extra.get("squash", 1.0) - 40)
        else:
            pos = (z.c[0], z.c[1] - z.size[1] / 2 - 40)
        pos = (float(np.clip(pos[0], 110, W - 110)), pos[1])
        if self.pitch:
            pos = (W / 2, H * 0.42)
        sub = ""
        if j.grade in ("PERFEITO", "ÓTIMO", "BOM") and not self.pitch:
            sub = f"{j.dt:+.0f} ms"
        self.popups.append(Popup(j.grade, sub, pos, GRADE_COLOR.get(j.grade, C["text"]), t))
        if j.hint:
            self.hint, self.hint_t = j.hint, t
        if j.grade == "FALHA":
            self.app.audio.play("ui_miss", 0.5)
        if self.mode == "jogo":
            delta = {"PERFEITO": 0.04, "ÓTIMO": 0.03, "BOM": 0.015, "FALHA": -0.14,
                     "ZONA ERRADA": -0.08}.get(j.grade, -0.02)
            self.energy = float(np.clip(self.energy + delta, 0, 1))
        if j.grade == "PERFEITO" and z is not None:
            self.app.particles.burst(z.c, C["gold"], n=10, speed=250, size=4)

    def _finish(self):
        self.finished = True
        self.app.audio.theremin(False)
        if self.mode == "demo":   # depois de ver e ouvir, é a vez do aluno
            self.app.replace(PlayScene(self.app, self.key, self.lesson, "aula"))
        else:
            self.app.replace(ResultScene(self.app, self))

    # ------------------------------------------------------------ desenho
    def draw_world(self, img, glow, t):
        ms = self.song_ms(t)
        guide = {}
        upcoming = []
        if self.lesson and self.mode != "livre":
            for n in self.notes:
                if n.judged and not self.bot:
                    continue
                dt = n.t_ms - ms
                if self.pitch:
                    if -n.dur_ms <= dt <= n.lead_ms:
                        upcoming.append((n, dt))
                elif (-60 if self.bot else -cfg.MISS_AFTER_MS) <= dt <= n.lead_ms:
                    upcoming.append((n, dt))
            if upcoming:
                first = min(d for _, d in upcoming)
                for n, d in upcoming:
                    if d - first < 30 or (self.pitch and d <= 0):
                        guide[n.zone] = (HC[n.hand], float(np.clip(1 - max(d, 0) / n.lead_ms, 0, 1)))
        self.inst.draw(img, glow, t, guide)
        if self.pitch:
            self._draw_pitch_targets(img, glow, ms, upcoming)
            return
        per_zone = {}
        for n, d in sorted(upcoming, key=lambda x: x[1]):
            per_zone.setdefault(n.zone, []).append((n, d))
        upcoming_draw = [x for lst in per_zone.values() for x in lst[:2 if self.mode != "jogo" else 6]]
        for n, d in sorted(upcoming_draw, key=lambda x: -x[1]):
            z = self.inst.zone(n.zone) if n.zone != "*" else None
            if z is None:
                if n.zone == "*":
                    for zz in self.inst.zones:
                        self._approach(img, glow, zz, n, d)
                continue
            if z.shape == "rect" or self.mode == "jogo":
                self._falling(img, glow, z, n, d)
            else:
                self._approach(img, glow, z, n, d)
        # mão-guia fantasma na próxima nota (aula/demonstração)
        if upcoming and self.mode in ("aula", "demo", "calib"):
            n, d = min(upcoming, key=lambda x: x[1])
            z = self.inst.zone(n.zone)
            if z is not None and z.shape == "circle":
                self._ghost_hand(img, z, n, d, t)

    def _approach(self, img, glow, z, n, d):
        u = float(np.clip(d / n.lead_ms, 0, 1))
        r = z.r * (1 + 1.4 * u)
        col = HC[n.hand]
        a = 0.35 + 0.6 * (1 - u)
        sq = z.extra.get("squash", 1.0)
        th = 5 if not n.accent else 9
        if sq != 1.0:
            gfx.ellipse(img, z.c, (r, r * sq), col, alpha=a, thickness=th)
        else:
            gfx.circle(img, z.c, r, col, alpha=a, thickness=th)
        glow.circle(z.c, r * (0.5 + 0.5 * sq), gfx.scale_color(col, 0.5 * (1 - u)), thickness=12)
        if n.accent and u < 0.6:
            gfx.text(img, "FORTE!", (z.c[0], z.c[1] + z.r * 0.62), 18, C["gold"], "mm")

    def _falling(self, img, glow, z, n, d):
        u = float(np.clip(d / n.lead_ms, -0.2, 1))
        top_y = 150
        if z.shape == "rect":
            hit_y = z.c[1] + (z.size[1] / 2 - 30 if self.inst.fall_to == "bottom" else -z.size[1] / 2)
        else:
            hit_y = z.c[1]
        y = hit_y - u * (hit_y - top_y)
        col = HC[n.hand]
        if z.shape == "rect":
            dur_px = max(16, n.dur_ms / n.lead_ms * (hit_y - top_y) * 0.85)
            w = z.size[0] - 10
            rect = (z.c[0] - w / 2, y - dur_px, w, dur_px)
            if rect[1] + rect[3] > top_y:
                ry = max(rect[1], top_y)
                rr = (rect[0], ry, w, rect[1] + rect[3] - ry)
                gfx.rrect(img, rr, col, 0.85, 10)
                glow.rect(rr, gfx.scale_color(col, 0.55))
                if rr[3] > 28:
                    gfx.text(img, self.inst.note_label(n.zone).split(" ")[0], (z.c[0], rr[1] + rr[3] - 14), 15,
                             C["bg"], "mm")
        else:
            cv2.line(img, (int(z.c[0]), top_y), (int(z.c[0]), int(hit_y)), C["line"], 2, cv2.LINE_AA)
            rad = 24 if not n.accent else 32
            gfx.circle(img, (z.c[0], y), rad, col, 0.95)
            gfx.circle(img, (z.c[0], y), rad, C["text"], 1, thickness=2)
            glow.circle((z.c[0], y), rad * 1.6, gfx.scale_color(col, 0.8))
            gfx.text(img, n.hand if n.hand != "*" else "", (z.c[0], y), 18, C["bg"], "mm")

    def _ghost_hand(self, img, z, n, d, t):
        u = float(np.clip(d / n.lead_ms, 0, 1))
        s = z.r * 0.9
        lift = math.sin(min(u * 2, 1) * math.pi / 2) * s * 0.9
        cx, cy = z.c[0], z.c[1] - lift - s * 0.2
        col = HC[n.hand]
        side = n.hand if n.hand != "*" else "D"
        over = img.copy()
        cv2.ellipse(over, (int(cx), int(cy)), (int(s * 0.42), int(s * 0.36)), 0, 0, 360, col, -1, cv2.LINE_AA)
        for i, dx in enumerate((-0.27, -0.09, 0.09, 0.27)):
            ln = s * (0.55 if i in (1, 2) else 0.45)
            cv2.line(over, (int(cx + dx * s), int(cy - s * 0.2)), (int(cx + dx * s * 1.15), int(cy - s * 0.2 - ln)),
                     col, int(s * 0.14), cv2.LINE_AA)
        tdir = -1 if side == "D" else 1
        cv2.line(over, (int(cx + tdir * s * 0.32), int(cy + s * 0.05)),
                 (int(cx + tdir * s * 0.62), int(cy - s * 0.2)), col, int(s * 0.14), cv2.LINE_AA)
        cv2.addWeighted(over, 0.33, img, 0.67, 0, dst=img)
        gfx.text(img, "ESQ" if n.hand == "E" else "DIR" if n.hand == "D" else "", (cx, cy), 20, C["text"], "mm")

    def _draw_pitch_targets(self, img, glow, ms, upcoming):
        x0, x1 = self.inst.X0, self.inst.X1
        top, bottom = H * 0.40, H * 0.95
        span = 2200.0
        for n, d in upcoming:
            x = self.inst.midi_to_x(note_to_midi(n.zone))
            ya = bottom - (d / span) * (bottom - top)
            yb = ya - n.dur_ms / span * (bottom - top)
            ya, yb = min(ya, bottom), max(yb, top)
            if ya <= yb:
                continue
            active = d <= 0
            col = C["good"] if active else C["any"]
            gfx.rrect(img, (x - 34, yb, 68, ya - yb), col, 0.45 if active else 0.3, 14)
            gfx.rrect(img, (x - 34, yb, 68, ya - yb), col, 1, 14, thickness=2)
            gfx.text(img, self.inst.note_label(n.zone), (x, yb + 16), 15, C["text"], "mm")
            if active:
                glow.rect((x - 34, yb, 68, ya - yb), gfx.scale_color(col, 0.5))
        cv2.line(img, (int(x0), int(bottom)), (int(x1), int(bottom)), C["muted"], 2, cv2.LINE_AA)
        if self.inst.cur_midi is not None:
            x = self.inst.midi_to_x(self.inst.cur_midi)
            cv2.line(img, (int(x), int(top)), (int(x), int(bottom)), C["right"], 2, cv2.LINE_AA)
            gfx.circle(img, (x, bottom), 12, C["right"])

    def draw_hud(self, img, t):
        ms = self.song_ms(t)
        # barra superior
        gfx.rrect(img, (20, 14, W - 40, 66), C["panel"], 0.86, 18)
        title = self.lesson.title if self.lesson else "Modo livre"
        mode_lbl = {"aula": "AULA", "demo": "DEMONSTRAÇÃO", "jogo": "JOGO", "livre": "LIVRE",
                    "calib": "CALIBRAÇÃO"}[self.mode]
        mode_col = {"aula": C["good"], "demo": C["left"], "jogo": C["right"], "livre": C["gold"],
                    "calib": C["left"]}[self.mode]
        w, _ = gfx.text(img, mode_lbl, (44, 47), 15, mode_col, "lm")
        gfx.text(img, f"{self.inst.name}  ·  {title}", (54 + w, 47), 22, C["text"], "lm")
        # indicador de tempo (pulso)
        bpm = self.current_bpm(ms)
        if self.lesson:
            mspb = 60000 / bpm
            bpb = self.lesson.beats_per_bar
            beat = math.floor(ms / mspb) if ms >= 0 else math.floor(ms / (60000 / self.bpm))
            frac = (ms / mspb) % 1 if ms >= 0 else 0
            cx0 = W / 2 - 20
            for b in range(bpb):
                on = (beat % bpb) == b
                r = 11 if b == 0 else 8
                col = C["gold"] if on else C["line"]
                gfx.circle(img, (cx0 + b * 30, 47), r + (3 * (1 - frac) if on else 0), col)
        gfx.text(img, f"{bpm} BPM", (W / 2 + 120, 47), 18, C["muted"], "lm")
        if self.judge:
            j = self.judge
            acc = f"{int(max(j.accuracy, 0) * 100)}%" if j.judged else "--"
            gfx.text(img, f"{j.score:,}".replace(",", "."), (W - 44, 36), 24, C["text"], "rm")
            gfx.text(img, f"precisão {acc}   combo x{j.combo}", (W - 44, 62), 14, C["muted"], "rm", bold=False)
            # progresso
            frac = float(np.clip(ms / self.end_ms, 0, 1))
            gfx.rrect(img, (20, 84, (W - 40) * frac, 4), mode_col, 1, 2)
        elif self.mode == "livre":
            gfx.text(img, f"{self.hits} batidas", (W - 44, 36), 22, C["text"], "rm")
            gfx.text(img, "M metrônomo  +/- BPM", (W - 44, 62), 14, C["muted"], "rm", bold=False)
        # energia (jogo)
        if self.mode == "jogo":
            gfx.rrect(img, (W - 50, 120, 18, 300), C["panel"], 0.85, 9)
            hh = 300 * self.energy
            col = C["good"] if self.energy > 0.5 else C["gold"] if self.energy > 0.25 else C["bad"]
            gfx.rrect(img, (W - 50, 420 - hh, 18, hh), col, 1, 9)
            gfx.text(img, "ENERGIA", (W - 41, 438), 12, C["muted"], "mm")
            lp = max([i for i, (st, _) in enumerate(self.loop_bpm) if ms >= st] or [0])
            gfx.text(img, f"VOLTA {lp + 1}", (W - 41, 104), 13, C["right"], "mm")
        # intensidade (livre)
        if self.mode == "livre" and not self.pitch:
            gfx.rrect(img, (W - 50, 120, 18, 240), C["panel"], 0.85, 9)
            hh = 240 * self.last_intensity
            gfx.rrect(img, (W - 50, 360 - hh, 18, hh), C["gold"], 1, 9)
            gfx.text(img, "FORÇA", (W - 41, 378), 12, C["muted"], "mm")
            self.last_intensity *= 0.985
        # contagem
        if self.lesson and ms < 0:
            mspb = 60000 / self.bpm
            n = int(-ms // mspb) + 1
            if n <= self.lesson.beats_per_bar:
                k = 1 - ((-ms) % mspb) / mspb
                gfx.text(img, str(n), (W / 2, H * 0.30), int(90 + 40 * (1 - k)), C["text"], "mm", alpha=0.4 + 0.6 * k)
            else:
                gfx.text(img, "Prepare-se...", (W / 2, H * 0.30), 44, C["text"], "mm")
            self._teacher(img, self.lesson.tip, C["gold"], "PROFESSOR")
        elif self.mode == "demo":
            self._teacher(img, "Observe a mão-guia e escute. Depois é a sua vez!", C["left"], "DEMONSTRAÇÃO")
        elif self.hint and t - self.hint_t < 1.8:
            self._teacher(img, self.hint, C["gold"], "PROFESSOR")
        elif self.pitch and self.live_cents is not None and self.lesson:
            c = self.live_cents
            msg = "Afinado! Segure..." if abs(c) <= 50 else ("Vá para a DIREITA (mais agudo) >>" if c < 0
                                                              else "<< Vá para a ESQUERDA (mais grave)")
            self._teacher(img, f"{msg}   ({c:+.0f}¢)", C["good"] if abs(c) <= 50 else C["gold"], "AFINAÇÃO")
        elif self.lesson and self.mode in ("aula", "calib"):
            nxt = next((n for n in self.notes if not n.judged and n.t_ms > ms - 100), None)
            if nxt and not self.pitch:
                hand = {"E": "mão ESQUERDA", "D": "mão DIREITA", "*": "qualquer mão"}[nxt.hand]
                zl = self.inst.note_label(nxt.zone) if nxt.zone != "*" else "qualquer zona"
                self._teacher(img, f"Próxima: {zl}  com a {hand}", HC[nxt.hand], "A SEGUIR")
        # popups de julgamento
        alive = []
        for p in self.popups:
            age = t - p.t
            if age > 0.8:
                continue
            k = 1 - age / 0.8
            y = p.pos[1] - 40 * age
            gfx.text(img, p.text, (p.pos[0], y), int(30 + 8 * k), p.color, "mm", alpha=k)
            if p.sub:
                gfx.text(img, p.sub, (p.pos[0], y + 26), 16, C["muted"], "mm", alpha=k, bold=False)
            alive.append(p)
        self.popups = alive
        if not self.app.has_hands and self.mode not in ("demo",) and self.app.has_camera and ms > -500:
            gfx.text(img, "Mostre as mãos para a câmera", (W / 2, H * 0.30), 26, C["muted"], "mm")
        if self.pitch and self.mode == "livre":
            q = "ligada" if self.inst.quantize else "desligada"
            self._teacher(img, f"Mão direita: altura (horizontal)  •  mão esquerda: volume (altura)  •  Q = escala {q}",
                          C["violet"], "TEREMIM")
        if self.paused_at:
            gfx.rrect(img, (0, 0, W, H), C["bg"], 0.6, 0)
            gfx.text(img, "PAUSA", (W / 2, H / 2 - 20), 72, C["text"], "mm")
            gfx.text(img, "P continua  •  Esc sai", (W / 2, H / 2 + 40), 20, C["muted"], "mm", bold=False)
        gfx.text(img, "Esc sair  •  P pausa  •  M metrônomo  •  I inverte as mãos", (W / 2, H - 8), 13, C["muted"], "mb", bold=False)

    def _teacher(self, img, msg, col, tag):
        w = min(gfx.text_size(msg, 20, False)[0] + 60 + gfx.text_size(tag, 13)[0], W - 80)
        x = W / 2 - w / 2
        gfx.rrect(img, (x, 98, w, 42), C["panel"], 0.88, 21)
        gfx.rrect(img, (x, 98, w, 42), col, 1, 21, thickness=2)
        tw, _ = gfx.text(img, tag, (x + 22, 119), 13, col, "lm")
        gfx.text(img, msg, (x + 34 + tw, 119), 20, C["text"], "lm", bold=False)

    def on_key(self, k):
        if 0 <= k < 256 and chr(k).lower() in TEST_KEYS and not self.pitch:
            i = TEST_KEYS.index(chr(k).lower())
            if i < len(self.inst.zones):
                z = self.inst.zones[i]
                ms = self.song_ms()
                nxt = min((n for n in self.notes if not n.judged), key=lambda n: abs(n.t_ms - ms), default=None)
                side = nxt.hand if nxt and nxt.hand != "*" else "D"
                st = Strike(side, np.array(z.c, float), self.app.now, 0.7, "key")
                st.zone_hint = z
                self.key_queue.append(st)
            return
        if k == KEY_ESC:
            self.app.audio.theremin(False)
            self.app.pop()
        elif k in (ord("p"), ord("P")):
            if self.paused_at:
                self.paused_total += self.app.now - self.paused_at
                self.paused_at = None
            else:
                self.paused_at = self.app.now
        elif k in (ord("m"), ord("M")):
            self.metronome = not self.metronome
        elif k in (ord("q"), ord("Q")) and self.pitch:
            self.inst.quantize = not self.inst.quantize
        elif k in (ord("+"), ord("=")) and self.mode == "livre":
            self.bpm = min(200, self.bpm + 5)
        elif k in (ord("-"), ord("_")) and self.mode == "livre":
            self.bpm = max(40, self.bpm - 5)


# ===================================================================== resultados
class ResultScene(Scene):
    def __init__(self, app, play: PlayScene):
        super().__init__(app)
        self.play = play
        self.judge = play.judge
        self.lesson = play.lesson
        self.mode = play.mode
        self.new_record = False
        self.calib_msg = ""
        j = self.judge
        if app.autoplay:
            pass   # o robô não grava progresso
        elif self.mode == "calib":
            if len(j.offsets) >= 4:
                med = float(np.median(j.offsets))
                new = int(np.clip(app.progress.latency_ms + med, 0, 250))
                app.progress.set_latency(new)
                self.calib_msg = f"Latência ajustada para {new} ms (desvio medido {med:+.0f} ms)."
            else:
                self.calib_msg = "Poucas batidas detectadas — tente de novo."
        elif self.mode == "aula":
            app.progress.record(self.lesson.id, max(j.accuracy, 0), j.stars)
        elif self.mode == "jogo":
            self.new_record = app.progress.set_game_best(self.lesson.id, j.score)
        if j.stars >= 2 or self.new_record:
            app.audio.play("ui_win")
        self.tips = j.diagnosis() if self.mode != "demo" else ["Agora é a sua vez: escolha AULA e repita o que viu."]
        self.buttons = [("retry", (W / 2 - 390, H - 120, 240, 70)), ("next", (W / 2 - 120, H - 120, 240, 70)),
                        ("menu", (W / 2 + 150, H - 120, 240, 70))]
        self.t_show = app.now

    def draw_hud(self, img, t):
        app, j = self.app, self.judge
        gfx.rrect(img, (0, 0, W, H), C["bg"], 0.78, 0)
        age = t - self.t_show
        title = {"aula": "Aula concluída", "jogo": "Fim de jogo", "demo": "Demonstração concluída",
                 "calib": "Calibração"}[self.mode]
        gfx.text(img, title, (W / 2, 60), 44, C["text"], "mm")
        gfx.text(img, self.lesson.title if self.lesson else "", (W / 2, 100), 20, C["muted"], "mm", bold=False)
        if self.mode in ("aula", "jogo"):
            for s in range(3):
                appear = age > 0.3 + s * 0.25
                filled = appear and s < j.stars
                r = 34 if s != 1 else 44
                star(img, (W / 2 - 110 + s * 110, 170 - (10 if s == 1 else 0)), r,
                     C["gold"] if filled else C["line"], filled=filled)
                if filled:
                    self.app.glow.circle((W / 2 - 110 + s * 110, 170), r * 1.4, gfx.scale_color(C["gold"], 0.5))
        # painel de números
        px, py = 120, 240
        gfx.rrect(img, (px, py, 470, 300), C["panel"], 0.9, 20)
        acc = max(j.accuracy, 0)
        gfx.text(img, f"{int(acc * 100)}%", (px + 30, py + 50), 64, C["text"], "lm")
        gfx.text(img, "precisão", (px + 30, py + 96), 16, C["muted"], "lm", bold=False)
        gfx.text(img, f"{j.score:,}".replace(",", "."), (px + 440, py + 40), 28, C["text"], "rm")
        gfx.text(img, f"combo máx. x{j.max_combo}", (px + 440, py + 72), 16, C["muted"], "rm", bold=False)
        if self.new_record:
            gfx.text(img, "NOVO RECORDE!", (px + 440, py + 100), 18, C["gold"], "rm")
        total = max(j.judged, 1)
        for i, g in enumerate(["PERFEITO", "ÓTIMO", "BOM", "FALHA"]):
            y = py + 140 + i * 38
            c = j.counts[g]
            gfx.text(img, g, (px + 30, y), 16, GRADE_COLOR[g], "lm")
            gfx.rrect(img, (px + 140, y - 9, 250, 18), C["panel2"], 1, 9)
            gfx.rrect(img, (px + 140, y - 9, 250 * c / total, 18), GRADE_COLOR[g], 1, 9)
            gfx.text(img, str(c), (px + 440, y), 16, C["text"], "rm")
        # professor
        qx = 630
        gfx.rrect(img, (qx, py, 530, 300), C["panel"], 0.9, 20)
        gfx.text(img, "DIAGNÓSTICO DO PROFESSOR", (qx + 26, py + 30), 15, C["gold"], "lm")
        y = py + 66
        tips = ([self.calib_msg] if self.calib_msg else []) + self.tips
        for tip in tips[:5]:
            lines = gfx.wrap(tip, 18, 460)
            gfx.circle(img, (qx + 32, y + 1), 5, C["good"])
            for ln in lines:
                gfx.text(img, ln, (qx + 46, y), 18, C["text"], "lm", bold=False)
                y += 25
            y += 10
        nxt = "Próximo" if self.mode == "aula" else "Aula" if self.mode == "demo" else "Continuar"
        for (bid, r), (lbl, col) in zip(self.buttons, [("Repetir", C["left"]), (nxt, C["good"]),
                                                       ("Menu", C["line"])]):
            button(img, r, lbl, {"retry": "R", "next": "Enter", "menu": "Esc"}[bid], col,
                   app.dwell_progress if app.dwell_target == bid else 0)

    def on_key(self, k):
        if k in (ord("r"), ord("R")):
            self.on_click("retry")
        elif k in (KEY_ENTER, KEY_SPACE):
            self.on_click("next")
        elif k == KEY_ESC:
            self.on_click("menu")

    def on_click(self, bid):
        app, p = self.app, self.play
        app.audio.play("ui_select")
        if bid == "retry":
            app.replace(PlayScene(app, p.key, p.lesson, p.mode))
        elif bid == "menu" or p.mode == "calib" or p.lesson is None:
            app.pop()
        else:
            if p.mode == "demo":
                app.replace(PlayScene(app, p.key, p.lesson, "aula"))
                return
            lessons = for_instrument(p.key)
            ids = [l.id for l in lessons]
            i = ids.index(p.lesson.id)
            if p.mode == "aula" and i + 1 < len(lessons) and app.progress.unlocked(lessons, i + 1):
                app.replace(PlayScene(app, p.key, lessons[i + 1], "aula"))
            else:
                app.pop()
