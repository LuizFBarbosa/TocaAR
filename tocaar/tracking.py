"""Rastreamento de mãos com MediaPipe Hand Landmarker (21 pontos por mão).

Fornece, por mão, os landmarks em pixels da interface, pontos-chave
suavizados com filtro One Euro e velocidades — base para detectar batidas.
"""
from __future__ import annotations

import math
import urllib.request
from dataclasses import dataclass, field

import cv2
import numpy as np

from . import config as cfg

# índices dos landmarks do MediaPipe
WRIST, THUMB_TIP, INDEX_MCP, INDEX_TIP, MIDDLE_MCP, MIDDLE_TIP = 0, 4, 5, 8, 9, 12
RING_MCP, RING_TIP, PINKY_MCP, PINKY_TIP = 13, 16, 17, 20
TIPS = [4, 8, 12, 16, 20]
PALM = [0, 5, 9, 13, 17]
CONNECTIONS = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8),
               (5, 9), (9, 10), (10, 11), (11, 12), (9, 13), (13, 14), (14, 15),
               (15, 16), (13, 17), (17, 18), (18, 19), (19, 20), (0, 17)]


class OneEuro:
    """Filtro One Euro (Casiez et al., 2012): suaviza tremor parado sem
    atrasar movimentos rápidos — ideal para gestos de batida."""

    def __init__(self, min_cutoff=1.2, beta=0.02, d_cutoff=1.0):
        self.min_cutoff, self.beta, self.d_cutoff = min_cutoff, beta, d_cutoff
        self.x = None
        self.dx = 0.0

    @staticmethod
    def _alpha(cutoff, dt):
        tau = 1.0 / (2 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def __call__(self, x: np.ndarray, dt: float) -> np.ndarray:
        if self.x is None or dt <= 0:
            self.x = x.astype(float)
            self.dx = np.zeros_like(self.x)
            return self.x
        dx = (x - self.x) / dt
        a_d = self._alpha(self.d_cutoff, dt)
        self.dx = a_d * dx + (1 - a_d) * self.dx
        cutoff = self.min_cutoff + self.beta * np.linalg.norm(self.dx)
        a = self._alpha(cutoff, dt)
        self.x = a * x + (1 - a) * self.x
        return self.x


@dataclass
class Hand:
    side: str                      # "E" (esquerda) ou "D" (direita)
    lm: np.ndarray                 # (21, 3) em pixels da interface (z relativo)
    t: float                       # timestamp (s)
    scale: float = 1.0             # tamanho da mão em px (pulso→base do médio)
    points: dict = field(default_factory=dict)   # pontos suavizados
    vel: dict = field(default_factory=dict)      # velocidades (px/s)
    present_for: float = 0.0

    @property
    def palm(self):
        return self.points["palm"]

    @property
    def index_tip(self):
        return self.points["t8"]


class _Track:
    def __init__(self):
        self.filters: dict[str, OneEuro] = {}
        self.prev: dict[str, np.ndarray] = {}
        self.last_t = None
        self.first_t = None


class HandTracker:
    def __init__(self, num_hands: int = 2):
        ensure_model()
        from mediapipe.tasks.python import BaseOptions, vision
        import mediapipe as mp
        self._mp = mp
        opts = vision.HandLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(cfg.MODEL_PATH)),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=num_hands,
            min_hand_detection_confidence=0.55,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self.det = vision.HandLandmarker.create_from_options(opts)
        self.tracks = {"E": _Track(), "D": _Track()}
        self._last_ts = -1
        self.swap = False   # tecla I: inverte esquerda/direita se a câmera rotular ao contrário

    def process(self, frame_bgr: np.ndarray, t: float) -> dict[str, Hand]:
        """frame já espelhado (modo selfie). Retorna {"E": Hand, "D": Hand}."""
        small = cv2.resize(frame_bgr, (cfg.DETECT_W, cfg.DETECT_H))
        rgb = cv2.cvtColor(small, cv2.COLOR_BGR2RGB)
        ts = int(t * 1000)
        if ts <= self._last_ts:
            ts = self._last_ts + 1
        self._last_ts = ts
        res = self.det.detect_for_video(
            self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb), ts)

        raw = []
        for lms, hd in zip(res.hand_landmarks, res.handedness):
            arr = np.array([[p.x * cfg.W, p.y * cfg.H, p.z * cfg.W] for p in lms])
            # MediaPipe assume imagem espelhada: o rótulo já é a mão real do usuário
            label = "E" if hd[0].category_name == "Left" else "D"
            if self.swap:
                label = "D" if label == "E" else "E"
            raw.append([label, arr])
        # duas mãos com o mesmo rótulo: decide pela posição horizontal
        if len(raw) == 2 and raw[0][0] == raw[1][0]:
            raw.sort(key=lambda r: r[1][0, 0])
            raw[0][0], raw[1][0] = "E", "D"

        hands: dict[str, Hand] = {}
        seen = set()
        for label, arr in raw:
            hands[label] = self._update(label, arr, t)
            seen.add(label)
        for label in ("E", "D"):
            if label not in seen:
                self.tracks[label] = _Track()
        return hands

    def _update(self, label: str, lm: np.ndarray, t: float) -> Hand:
        tr = self.tracks[label]
        dt = 0.0 if tr.last_t is None else t - tr.last_t
        if tr.first_t is None:
            tr.first_t = t
        tr.last_t = t
        scale = float(np.linalg.norm(lm[WRIST, :2] - lm[MIDDLE_MCP, :2])) or 1.0
        keys = {"palm": lm[PALM, :2].mean(axis=0)}
        for i in TIPS:
            keys[f"t{i}"] = lm[i, :2]
            keys[f"m{i}"] = lm[i - 2, :2]  # articulação PIP/IP — referência p/ dedilhar
        # "ponto de batida": entre a palma e as pontas dos dedos médios
        keys["strike"] = 0.45 * keys["palm"] + 0.55 * lm[[8, 12, 16], :2].mean(axis=0)
        hand = Hand(side=label, lm=lm, t=t, scale=scale, present_for=t - tr.first_t)
        for k, v in keys.items():
            f = tr.filters.setdefault(k, OneEuro())
            p = f(v, dt)
            hand.points[k] = p.copy()
            if k in tr.prev and dt > 0:
                hand.vel[k] = (p - tr.prev[k]) / dt
            else:
                hand.vel[k] = np.zeros(2)
            tr.prev[k] = p.copy()
        return hand


def ensure_model():
    if cfg.MODEL_PATH.exists():
        return
    cfg.MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    print(f"Baixando modelo de mãos do MediaPipe em {cfg.MODEL_URL} ...")
    urllib.request.urlretrieve(cfg.MODEL_URL, cfg.MODEL_PATH)
