"""Motor de áudio: síntese procedural + mixer de baixa latência.

Nenhum arquivo de som é necessário: todos os timbres são sintetizados com
NumPy na inicialização (modelagem simples de membranas, metais e barras).
O mixer roda no callback do `sounddevice` (PortAudio) com blocos de 256
amostras (~6 ms), e inclui um oscilador contínuo para o teremim.
"""
from __future__ import annotations

import math
import threading

import numpy as np

from . import config as cfg

SR = cfg.SR
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
PT_NAMES = {"C": "Dó", "D": "Ré", "E": "Mi", "F": "Fá", "G": "Sol", "A": "Lá", "B": "Si"}


def note_to_midi(name: str) -> int:
    n, octv = name[:-1], int(name[-1])
    return NOTE_NAMES.index(n) + 12 * (octv + 1)


def midi_to_name(m: int) -> str:
    return f"{NOTE_NAMES[m % 12]}{m // 12 - 1}"


def midi_to_hz(m: float) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def hz_to_midi(f: float) -> float:
    return 69 + 12 * math.log2(max(f, 1e-6) / 440.0)


def pt_name(note: str) -> str:
    base = note[:-1]
    return PT_NAMES.get(base[0], base) + ("#" if "#" in base else "")


# ----------------------------------------------------------------- síntese
_rng = np.random.default_rng(7)


def _t(dur):
    return np.arange(int(SR * dur)) / SR


def _env(t, attack=0.002, decay=0.3):
    a = np.clip(t / attack, 0, 1)
    return a * np.exp(-t / decay)


def _sweep(f0, f1, t, k):
    """Senoide com pitch caindo exponencialmente de f0 para f1 (membrana)."""
    f = f1 + (f0 - f1) * np.exp(-t * k)
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def _noise(n):
    return _rng.uniform(-1, 1, n)


def _hp(x):
    return np.diff(x, prepend=0.0)


def _lp(x, k=8):
    return np.convolve(x, np.ones(k) / k, mode="same")


def _norm(x, peak=0.9):
    m = np.max(np.abs(x)) or 1.0
    return (x / m * peak).astype(np.float32)


def drum(f0, f1, dur, decay, k=40, noise=0.15, nd=0.03, bright=False):
    t = _t(dur)
    body = _sweep(f0, f1, t, k) * _env(t, 0.001, decay)
    body += 0.35 * _sweep(f0 * 1.58, f1 * 1.58, t, k) * _env(t, 0.001, decay * 0.5)
    n = _noise(len(t))
    n = _hp(n) if bright else _lp(n, 3)
    body += noise * n * _env(t, 0.0005, nd)
    return _norm(body)


def kick():
    t = _t(0.55)
    x = _sweep(160, 42, t, 28) * _env(t, 0.001, 0.32)
    x += 0.5 * _lp(_noise(len(t)), 4) * _env(t, 0.0003, 0.006)
    return _norm(np.tanh(x * 1.6))


def snare():
    t = _t(0.4)
    tone = _sweep(240, 180, t, 30) * _env(t, 0.001, 0.08)
    n = _hp(_noise(len(t))) * _env(t, 0.001, 0.13)
    return _norm(0.55 * tone + 0.9 * n)


def hihat(open_=False):
    t = _t(0.45 if open_ else 0.12)
    metal = sum(np.sign(np.sin(2 * np.pi * f * t)) for f in (205.3, 304.4, 369.6, 522.7, 540, 800))
    x = _hp(_hp(0.5 * metal / 6 + _noise(len(t))))
    return _norm(x * _env(t, 0.0005, 0.16 if open_ else 0.035), 0.6)


def crash():
    t = _t(1.8)
    metal = sum(np.sin(2 * np.pi * f * t + _rng.uniform(0, 6)) for f in
                (431, 587, 745, 893, 1143, 1452, 1873, 2311))
    x = _hp(_noise(len(t))) * 0.8 + 0.25 * metal / 8
    return _norm(x * _env(t, 0.002, 0.55), 0.7)


def piano(midi):
    f = midi_to_hz(midi)
    dur = 2.2
    t = _t(dur)
    x = np.zeros_like(t)
    B = 0.0004  # inarmonicidade das cordas
    for n in range(1, 10):
        fn = f * n * math.sqrt(1 + B * n * n)
        if fn > SR / 2.2:
            break
        x += (1 / n ** 1.15) * np.sin(2 * np.pi * fn * t) * np.exp(-t * (1.2 + 0.9 * n) * (f / 260) ** 0.4)
    x += 0.04 * _lp(_noise(len(t)), 6) * _env(t, 0.0005, 0.01)   # martelo
    return _norm(x * _env(t, 0.004, 3.0), 0.75)


def kalimba(midi):
    f = midi_to_hz(midi)
    t = _t(2.4)
    x = np.sin(2 * np.pi * f * t) * np.exp(-t * 1.4)
    x += 0.30 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t * 14)   # modo da lâmina
    x += 0.12 * np.sin(2 * np.pi * f * 11.2 * t) * np.exp(-t * 30)
    x += 0.15 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t * 4)       # ressonância da caixa
    return _norm(x * _env(t, 0.0015, 9), 0.75)


def click(high=True):
    t = _t(0.05)
    return _norm(np.sin(2 * np.pi * (1800 if high else 1100) * t) * _env(t, 0.0003, 0.008), 0.5)


def chime(notes, step=0.07):
    out = np.zeros(int(SR * (step * len(notes) + 0.6)), np.float32)
    for i, m in enumerate(notes):
        k = kalimba(m)[: int(SR * 0.6)]
        s = int(i * step * SR)
        out[s:s + len(k)] += k * 0.6
    return _norm(out, 0.6)


# ----------------------------------------------------------------- mixer
class Audio:
    def __init__(self, enabled=True):
        self.bank: dict[str, np.ndarray] = {}
        self.voices: list[list] = []      # [buffer, pos, gain]
        self.lock = threading.Lock()
        self.master = 0.8
        # teremim
        self.th_on = False
        self.th_target_f, self.th_f = 261.6, 261.6
        self.th_target_a, self.th_a = 0.0, 0.0
        self.th_phase = 0.0
        self.th_vib = 0.0
        self.stream = None
        self._build_bank()
        if enabled:
            try:
                import sounddevice as sd
                self.stream = sd.OutputStream(samplerate=SR, channels=1, dtype="float32",
                                              blocksize=cfg.AUDIO_BLOCK, latency="low",
                                              callback=self._callback)
                self.stream.start()
            except Exception as e:  # sem dispositivo de áudio: segue mudo
                print("Áudio indisponível:", e)
                self.stream = None

    def _build_bank(self):
        b = self.bank
        b["bongo_macho"] = drum(470, 400, 0.35, 0.09, k=60, noise=0.35, nd=0.012, bright=True)
        b["bongo_hembra"] = drum(300, 250, 0.45, 0.14, k=45, noise=0.25, nd=0.015, bright=True)
        b["conga"] = drum(220, 190, 0.6, 0.2, k=35, noise=0.2)
        b["kick"] = kick()
        b["snare"] = snare()
        b["hihat"] = hihat()
        b["hihat_open"] = hihat(True)
        b["tom1"] = drum(200, 150, 0.6, 0.22, k=22, noise=0.1)
        b["tom2"] = drum(140, 100, 0.7, 0.28, k=18, noise=0.1)
        b["crash"] = crash()
        b["click_hi"], b["click_lo"] = click(True), click(False)
        b["ui_hover"] = _norm(click(True)[:600], 0.25)
        b["ui_select"] = chime([72, 79])
        b["ui_win"] = chime([72, 76, 79, 84], 0.09)
        b["ui_miss"] = _norm(drum(120, 80, 0.2, 0.06, k=10, noise=0.0), 0.3)
        for m in range(note_to_midi("C3"), note_to_midi("C6") + 1):
            b[f"piano_{midi_to_name(m)}"] = piano(m)
            b[f"kalimba_{midi_to_name(m)}"] = kalimba(m)

    def play(self, name: str, gain: float = 1.0):
        buf = self.bank.get(name)
        if buf is None or self.stream is None:
            return
        with self.lock:
            if len(self.voices) > 24:
                self.voices.pop(0)
            self.voices.append([buf, 0, gain])

    def theremin(self, on: bool, freq: float = 0.0, amp: float = 0.0):
        self.th_on = on
        if on:
            self.th_target_f, self.th_target_a = freq, amp
        else:
            self.th_target_a = 0.0

    def _callback(self, out, frames, _time, _status):
        mix = np.zeros(frames, np.float32)
        with self.lock:
            alive = []
            for v in self.voices:
                buf, pos, g = v
                chunk = buf[pos:pos + frames]
                mix[:len(chunk)] += chunk * g
                v[1] = pos + frames
                if v[1] < len(buf):
                    alive.append(v)
            self.voices = alive
        # teremim: oscilador com portamento e vibrato
        if self.th_on or self.th_a > 1e-4:
            n = np.arange(frames)
            a0, f0 = self.th_a, self.th_f
            self.th_f += (self.th_target_f - self.th_f) * 0.25
            self.th_a += (self.th_target_a - self.th_a) * 0.2
            f = np.linspace(f0, self.th_f, frames)
            a = np.linspace(a0, self.th_a, frames)
            vib = 1 + 0.006 * np.sin(2 * np.pi * 5.5 * (self.th_vib + n / SR))
            self.th_vib += frames / SR
            ph = self.th_phase + np.cumsum(2 * np.pi * f * vib / SR)
            self.th_phase = float(ph[-1] % (2 * np.pi))
            wave = np.sin(ph) + 0.18 * np.sin(2 * ph) + 0.08 * np.sin(3 * ph)
            mix += (wave * a * 0.35).astype(np.float32)
        out[:, 0] = np.tanh(mix * self.master)

    def close(self):
        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
