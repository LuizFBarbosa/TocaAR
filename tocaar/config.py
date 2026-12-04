"""Configurações globais e identidade visual do TocaAR.

Identidade: "palco à noite" — fundo escuro, câmera dessaturada e cores neon.
Convenção de cor fixa em todo o app:
    mão ESQUERDA  = ciano
    mão DIREITA   = magenta
Cores em BGR (padrão OpenCV).
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = ROOT / "models" / "hand_landmarker.task"
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
             "hand_landmarker/float16/latest/hand_landmarker.task")
SAVE_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "TocaAR"
SAVE_FILE = SAVE_DIR / "progresso.json"

# ---------- vídeo ----------
W, H = 1280, 720            # resolução da interface
DETECT_W, DETECT_H = 640, 360  # resolução enviada ao MediaPipe (mais rápido)
CAMERA_INDEX = 0
WINDOW = "TocaAR - instrumento virtual guiado"

# ---------- áudio ----------
SR = 44100
AUDIO_BLOCK = 256

# ---------- paleta (BGR) ----------
def hex2bgr(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (b, g, r)


C = {
    "bg": hex2bgr("#0B0A1A"),        # azul-noite do palco
    "panel": hex2bgr("#17152E"),
    "panel2": hex2bgr("#221F42"),
    "line": hex2bgr("#3A3666"),
    "text": hex2bgr("#F4F1FF"),
    "muted": hex2bgr("#A9A3D1"),
    "left": hex2bgr("#29D3FF"),      # mão esquerda — ciano
    "right": hex2bgr("#FF3D9A"),     # mão direita — magenta
    "any": hex2bgr("#B79CFF"),       # qualquer mão — lavanda
    "gold": hex2bgr("#FFC247"),      # perfeito / estrelas
    "good": hex2bgr("#5CF29A"),      # acerto
    "ok": hex2bgr("#8FD3FF"),
    "bad": hex2bgr("#FF5A5A"),       # erro
    "wood": hex2bgr("#C9824A"),
    "wood_dark": hex2bgr("#6E3B1E"),
    "skin": hex2bgr("#EBD9B8"),
    "metal": hex2bgr("#D8DCE6"),
    "violet": hex2bgr("#8B5CF6"),
}

HAND_COLOR = {"E": C["left"], "D": C["right"], "*": C["any"]}
HAND_NAME = {"E": "esquerda", "D": "direita", "*": "qualquer"}

# ---------- jogabilidade ----------
# janelas de julgamento (ms) — inspiradas em jogos de ritmo
WINDOWS = [("PERFEITO", 55, 300), ("ÓTIMO", 100, 200), ("BOM", 160, 100)]
MISS_AFTER_MS = 190
DWELL_S = 1.1               # tempo apontando para "clicar" com o dedo
DEFAULT_LATENCY_MS = 40     # compensação câmera+processamento (calibrável)
