"""Testes do núcleo (sem webcam):  python -m pytest -q  ou  python tests/test_core.py"""
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tocaar.gestures import StrikeDetector  # noqa: E402
from tocaar.lessons import CURRICULUM, parse  # noqa: E402
from tocaar.scoring import Judge, Note  # noqa: E402
from tocaar.tracking import OneEuro  # noqa: E402

FPS, SCALE = 30, 80.0


def simulate(ys, fps=FPS):
    """Passa uma trajetória vertical (px) pelo filtro + detector; retorna instantes das batidas."""
    det, f = StrikeDetector(), OneEuro()
    hits, prev = [], None
    for i, y in enumerate(ys):
        t = i / fps
        p = f(np.array([0.0, y]), 1 / fps if i else 0)
        v = 0.0 if prev is None else (p[1] - prev) * fps / SCALE
        prev = p[1]
        if det.update(p[1], v, SCALE, t) is not None:
            hits.append(t)
    return hits


def tap_wave(beats=8, bpm=90, depth=120):
    """Mão batendo: desce rápido até o 'tambor' e sobe devagar, uma vez por tempo."""
    period = 60 / bpm
    ys = []
    for i in range(int(beats * period * FPS)):
        ph = (i / FPS % period) / period
        ys.append(300 + depth * (ph / 0.25 if ph < 0.25 else 1 - (ph - 0.25) / 0.75) ** 2)
    return ys


def test_one_hit_per_tap():
    hits = simulate(tap_wave(8))
    assert 7 <= len(hits) <= 8, hits


def test_slow_movement_does_not_trigger():
    ys = [300 + 60 * math.sin(i / FPS * 2 * math.pi * 0.3) for i in range(FPS * 6)]
    assert simulate(ys) == []


def test_jitter_does_not_trigger():
    rng = np.random.default_rng(1)
    ys = 300 + rng.normal(0, 1.5, FPS * 5)
    assert simulate(ys) == []


def test_parse_simultaneous_and_accents():
    ev, length = parse("H@D+K@E H@D M@D!~0.5 -~2", 0.5)
    assert [(e.zone, e.hand) for e in ev[:2]] == [("H", "D"), ("K", "E")]
    assert ev[0].beat == ev[1].beat == 0
    assert ev[-1].accent and ev[-1].dur == 0.5
    assert length == 3.5


def test_curriculum_valid():
    from tocaar.instruments import make
    for l in CURRICULUM:
        inst = make(l.instrument)
        for e in l.events:
            assert l.kind == "pitch" or inst.zone(e.zone) is not None, (l.id, e.zone)


def test_no_crossed_arms():
    """A tela é um espelho: mão esquerda toca o lado esquerdo, direita o direito."""
    from tocaar.config import W
    from tocaar.instruments import make
    for l in CURRICULUM:
        if l.kind == "pitch":
            continue
        inst = make(l.instrument)
        for e in l.events:
            z = inst.zone(e.zone)
            if z is None or e.hand == "*":
                continue
            x = z.c[0] / W
            assert not (e.hand == "E" and x > 0.55), (l.id, e.zone, "mão esquerda cruzando para a direita")
            assert not (e.hand == "D" and x < 0.35), (l.id, e.zone, "mão direita cruzando para a esquerda")


def test_judge_timing_hand_and_miss():
    notes = [Note(0, "M", "D", False, 500), Note(500, "M", "E", True, 500), Note(1000, "H", "E", False, 500)]
    j = Judge(notes)
    assert j.on_strike("M", "D", 20, 0.6).grade == "PERFEITO"
    r = j.on_strike("M", "D", 590, 0.3)          # mão errada + acento fraco + atraso
    assert r.grade == "BOM" and "esquerda" in r.hint
    assert j.hand_errors == 1 and j.accent_weak == 1
    out = j.update(1300)
    assert out and out[0].grade == "FALHA"
    assert 0 < j.accuracy < 1 and j.max_combo == 2


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
