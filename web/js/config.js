// Configurações globais e identidade visual (porte de tocaar/config.py).
// Palco à noite: fundo escuro, câmera dessaturada, neon.
// Convenção fixa: mão ESQUERDA = ciano, mão DIREITA = magenta.
export const W = 1280, H = 720;
export const MP_VERSION = "1.2.3";
export const MP_BASE = `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${MP_VERSION}`;
export const MODEL_LOCAL = "models/hand_landmarker.task";
export const MODEL_REMOTE = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task";
export const SAVE_KEY = "tocaar-progresso-v1";
export const FONT = '"Barlow", "Bahnschrift", "Segoe UI", system-ui, sans-serif';

export const C = {
  bg: "#0B0A1A", panel: "#17152E", panel2: "#221F42", line: "#3A3666",
  text: "#F4F1FF", muted: "#A9A3D1",
  left: "#29D3FF", right: "#FF3D9A", any: "#B79CFF",
  gold: "#FFC247", good: "#5CF29A", ok: "#8FD3FF", bad: "#FF5A5A",
  wood: "#C9824A", wood_dark: "#6E3B1E", skin: "#EBD9B8", metal: "#D8DCE6", violet: "#8B5CF6",
};
export const HAND_COLOR = { E: C.left, D: C.right, "*": C.any };
export const HAND_NAME = { E: "esquerda", D: "direita", "*": "qualquer" };

// janelas de julgamento (ms) e pontos
export const WINDOWS = [["PERFEITO", 55, 300], ["ÓTIMO", 100, 200], ["BOM", 160, 100]];
export const MISS_AFTER_MS = 190;
export const DWELL_S = 1.1;
export const DEFAULT_LATENCY_MS = 60;   // vídeo do navegador + processamento (calibrável)
