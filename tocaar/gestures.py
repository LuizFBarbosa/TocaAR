"""Detecção de gestos musicais.

Uma batida NÃO é "a mão passou pela área". O detector procura a assinatura
física de um golpe: aceleração para baixo (pico de velocidade descendente)
seguida de desaceleração brusca — o "impacto". Depois de disparar, ele só
rearma quando a mão sobe de novo (ou fica parada um instante), evitando
repetições automáticas. Velocidades são medidas em "tamanhos de mão por
segundo", o que torna o gesto independente da distância até a câmera.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class Strike:
    side: str          # mão: "E"/"D"
    pos: np.ndarray    # posição (px) no impacto
    t: float           # instante do impacto (s)
    intensity: float   # 0..1 (velocidade do golpe)
    source: str        # "strike" (mão) ou "tN" (ponta do dedo N)


class StrikeDetector:
    def __init__(self, v_on=3.4, v_max=13.0, rearm=0.22, decel=0.45, refractory=0.08):
        self.v_on, self.v_max, self.rearm = v_on, v_max, rearm
        self.decel, self.refractory = decel, refractory
        self.armed = True
        self.in_stroke = False
        self.peak = 0.0
        self.lowest = 0.0
        self.last_t = -9.0

    def reset(self):
        self.__init__(self.v_on, self.v_max, self.rearm, self.decel, self.refractory)

    def update(self, y: float, v: float, scale: float, t: float):
        """y em px, v = velocidade vertical normalizada (escalas/s, + = descendo).
        Retorna a intensidade (0..1) quando detecta um impacto, senão None."""
        if not self.armed:
            self.lowest = max(self.lowest, y)
            went_up = y < self.lowest - self.rearm * scale
            settled = (t - self.last_t) > 0.30 and abs(v) < 0.8
            if went_up or settled:
                self.armed = True
            return None
        if v > self.v_on:
            self.in_stroke = True
            self.peak = max(self.peak, v)
            return None
        if self.in_stroke and v < self.peak * self.decel:
            hit = (t - self.last_t) > self.refractory
            peak = self.peak
            self.in_stroke, self.peak = False, 0.0
            if not hit:
                return None
            self.armed = False
            self.lowest = y
            self.last_t = t
            return float(np.clip((peak - self.v_on) / (self.v_max - self.v_on), 0, 1) * 0.8 + 0.2)
        if v < 0:
            self.in_stroke, self.peak = False, 0.0
        return None


class HandStrikes:
    """Detectores por mão para instrumentos de percussão (golpe da mão)."""

    def __init__(self, **kw):
        self.kw = kw
        self.det = {"E": StrikeDetector(**kw), "D": StrikeDetector(**kw)}

    def update(self, hands: dict) -> list[Strike]:
        out = []
        for side, d in self.det.items():
            h = hands.get(side)
            if h is None:
                d.reset()
                continue
            if h.present_for < 0.15:   # mão acabou de aparecer: velocidades não confiáveis
                continue
            y = h.points["strike"][1]
            v = h.vel["strike"][1] / max(h.scale, 25)
            inten = d.update(y, v, h.scale, h.t)
            if inten is not None:
                out.append(Strike(side, h.points["strike"].copy(), h.t, inten, "strike"))
        return out


class FingerStrikes:
    """Detectores por ponta de dedo (piano, kalimba).

    Usa a velocidade da ponta RELATIVA à própria articulação (o dedo que
    "pressiona") somada a uma fração da velocidade absoluta — assim um dedo
    que abaixa sozinho dispara, e a mão inteira descendo não vira um acorde
    acidental de cinco notas.
    """

    def __init__(self, fingers=(4, 8, 12, 16, 20), rel_weight=1.0, abs_weight=0.45, **kw):
        kw.setdefault("v_on", 2.4)
        kw.setdefault("v_max", 9.0)
        kw.setdefault("rearm", 0.12)
        self.fingers, self.rw, self.aw = fingers, rel_weight, abs_weight
        self.det = {(s, f): StrikeDetector(**kw) for s in "ED" for f in fingers}

    def update(self, hands: dict) -> list[Strike]:
        out = []
        for (side, f), d in self.det.items():
            h = hands.get(side)
            if h is None:
                d.reset()
                continue
            if h.present_for < 0.15:
                continue
            tip, mid = f"t{f}", f"m{f}"
            rel = (h.vel[tip][1] - h.vel[mid][1])
            v = (self.rw * rel + self.aw * h.vel[tip][1]) / max(h.scale, 25)
            inten = d.update(h.points[tip][1], v, h.scale, h.t)
            if inten is not None:
                out.append(Strike(side, h.points[tip].copy(), h.t, inten, tip))
        return out


class DwellPointer:
    """Seleção de botões sem teclado: aponte o indicador e segure."""

    def __init__(self, dwell_s: float):
        self.dwell = dwell_s
        self.target = None
        self.since = 0.0
        self.pos = None

    def update(self, hands: dict, t: float, hit_test):
        """hit_test(pos) -> id do botão ou None. Retorna (id_clicado, progresso)."""
        h = hands.get("D") or hands.get("E")
        if h is None:
            self.target, self.pos = None, None
            return None, 0.0
        self.pos = h.points["t8"]
        tid = hit_test(self.pos)
        if tid != self.target:
            self.target, self.since = tid, t
            return None, 0.0
        if tid is None:
            return None, 0.0
        prog = (t - self.since) / self.dwell
        if prog >= 1.0:
            self.since = t + 0.6   # evita clique duplo imediato
            return tid, 1.0
        return None, max(0.0, prog)
