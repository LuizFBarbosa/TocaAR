"""Laço principal: webcam → MediaPipe → gestos/ritmo → som + interface."""
from __future__ import annotations

import threading
import time

import cv2
import numpy as np

from . import config as cfg
from . import gfx
from .audio import Audio
from .gestures import DwellPointer
from .scenes import MenuScene, PlayScene
from .scoring import Progress
from .tracking import CONNECTIONS, TIPS

W, H, C = cfg.W, cfg.H, cfg.C
KEY_F11 = 7995392


def fit_16x9(frame):
    """Recorta o centro para 16:9 (câmeras 4:3 não ficam esticadas) e redimensiona."""
    h, w = frame.shape[:2]
    target_h = int(w * H / W)
    if target_h < h:
        y0 = (h - target_h) // 2
        frame = frame[y0:y0 + target_h]
    elif target_h > h:
        target_w = int(h * W / H)
        x0 = (w - target_w) // 2
        frame = frame[:, x0:x0 + target_w]
    if frame.shape[1] != W or frame.shape[0] != H:
        frame = cv2.resize(frame, (W, H))
    return frame


class CameraWorker(threading.Thread):
    """Lê a webcam e roda o MediaPipe em paralelo com a renderização.
    Cada resultado carrega o instante de captura — é ele que conta para o ritmo."""

    def __init__(self, cap, tracker, clock):
        super().__init__(daemon=True)
        self.cap, self.tracker, self.clock = cap, tracker, clock
        self.cond = threading.Condition()
        self.latest = None
        self.seq = 0
        self.alive = True
        self.det_ms = 0.0

    def run(self):
        while self.alive:
            ok, frame = self.cap.read()
            t = self.clock()
            if not ok:
                time.sleep(0.01)
                continue
            frame = cv2.flip(frame, 1)
            frame = fit_16x9(frame)
            t0 = time.perf_counter()
            hands = self.tracker.process(frame, t)
            self.det_ms = 0.9 * self.det_ms + 0.1 * (time.perf_counter() - t0) * 1000
            with self.cond:
                self.latest = (frame, hands, t)
                self.seq += 1
                self.cond.notify_all()

    def get(self, last_seq, timeout=0.1):
        with self.cond:
            if self.seq == last_seq:
                self.cond.wait(timeout)
            return self.seq, self.latest


class App:
    def __init__(self, camera=True, autoplay=False, mute=False, headless=False, clock=None, cam_index=0):
        self.clock = clock or time.perf_counter
        self.now = self.clock()
        self.autoplay = autoplay
        self.headless = headless
        self.audio = Audio(enabled=not mute)
        self.progress = Progress()
        self.glow = gfx.Glow()
        self.particles = gfx.Particles()
        self.ripples = gfx.Ripples()
        self.pointer = DwellPointer(cfg.DWELL_S)
        self.dwell_target, self.dwell_progress = None, 0.0
        self.hands = {}
        self.has_hands = False
        self.cap = None
        self.tracker = None
        if camera:
            self._open_camera(cam_index)
        self.has_camera = self.cap is not None
        self.running = True
        self.fullscreen = False
        self.fps = 0.0
        self._vignette = self._make_vignette()
        self._nocam_bg = gfx.gradient_v(H, W, (40, 16, 22), (14, 10, 11))
        self.stack = [MenuScene(self)]

    # ------------------------------------------------------------ cenas
    @property
    def scene(self):
        return self.stack[-1]

    def push(self, s):
        self.stack.append(s)

    def pop(self):
        if len(self.stack) > 1:
            self.stack.pop()
        else:
            self.running = False

    def replace(self, s):
        self.stack[-1] = s

    # ------------------------------------------------------------ câmera
    def _open_camera(self, idx):
        api = cv2.CAP_DSHOW if hasattr(cv2, "CAP_DSHOW") else cv2.CAP_ANY
        cap = cv2.VideoCapture(idx, api)
        if not cap.isOpened():
            cap = cv2.VideoCapture(idx)
        if not cap.isOpened():
            print("Câmera não encontrada — modo teclado.")
            return
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, W)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, H)
        cap.set(cv2.CAP_PROP_FPS, 30)
        ok, _ = cap.read()
        if not ok:
            print("Câmera não retornou imagem — modo teclado.")
            cap.release()
            return
        from .tracking import HandTracker
        self.cap = cap
        self.tracker = HandTracker()

    @staticmethod
    def _make_vignette():
        y, x = np.ogrid[:H, :W]
        d = np.sqrt(((x - W / 2) / (W / 1.6)) ** 2 + ((y - H / 2) / (H / 1.3)) ** 2)
        v = np.clip(1.05 - d * 0.75, 0.25, 1.0)
        return (np.dstack([v * 0.62, v * 0.50, v * 0.55]) * 255).astype(np.uint8)  # tingido violeta

    def _stage(self, frame):
        """'Luz de palco': dessatura, escurece e tinge a câmera."""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        desat = cv2.addWeighted(frame, 0.45, cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR), 0.55, 0)
        return cv2.multiply(desat, self._vignette, scale=1 / 255)

    # ------------------------------------------------------------ mãos
    def _hands_over(self, img, frame):
        """Recoloca as mãos reais (da câmera) POR CIMA do instrumento virtual."""
        for h in self.hands.values():
            pts = h.lm[:, :2].astype(np.int32)
            x0, y0 = np.maximum(pts.min(0) - 40, 0)
            x1, y1 = np.minimum(pts.max(0) + 40, [W, H])
            if x1 <= x0 or y1 <= y0:
                continue
            mask = np.zeros((y1 - y0, x1 - x0), np.uint8)
            local = pts - [x0, y0]
            cv2.fillConvexPoly(mask, cv2.convexHull(local[[0, 1, 2, 5, 9, 13, 17]]), 255)
            th = max(6, int(h.scale * 0.32))
            for a, b in CONNECTIONS:
                cv2.line(mask, tuple(local[a]), tuple(local[b]), 255, th)
            mask = cv2.GaussianBlur(mask, (0, 0), 4)
            a = (mask.astype(np.float32) / 255 * 0.92)[..., None]
            src = cv2.convertScaleAbs(frame[y0:y1, x0:x1], alpha=1.05, beta=8).astype(np.float32)
            roi = img[y0:y1, x0:x1].astype(np.float32)
            img[y0:y1, x0:x1] = (roi * (1 - a) + src * a).astype(np.uint8)

    def _skeleton(self, img):
        for side, h in self.hands.items():
            col = cfg.HAND_COLOR[side]
            pts = h.lm[:, :2].astype(int)
            for a, b in CONNECTIONS:
                cv2.line(img, tuple(pts[a]), tuple(pts[b]), gfx.scale_color(col, 0.8), 2, cv2.LINE_AA)
            for i in TIPS:
                cv2.circle(img, tuple(pts[i]), 6, col, -1, cv2.LINE_AA)
                self.glow.circle(pts[i], 16, gfx.scale_color(col, 0.6))
            p = h.points["strike"]
            gfx.circle(img, p, 9, col, 0.9, thickness=2)
            gfx.text(img, "E" if side == "E" else "D", (pts[0][0], pts[0][1] + 22), 18, col, "mm")

    # ------------------------------------------------------------ quadro
    def step(self, frame, keys=(), hands=None):
        """frame: imagem já espelhada em WxH (ou None). hands: resultado do rastreador."""
        t = self.clock()
        dt = max(1e-3, min(0.1, t - self.now))
        self.now = t
        if frame is not None:
            self.hands = hands or {}
            img = self._stage(frame)
        else:
            self.hands = {}
            img = self._nocam_bg.copy()
        self.has_hands = bool(self.hands)

        for k in keys:
            if k == KEY_F11:
                self.toggle_fullscreen()
            elif k in (ord("i"), ord("I")) and self.tracker:
                self.tracker.swap = not self.tracker.swap
                print("Mãos invertidas" if self.tracker.swap else "Mãos normais")
            else:
                self.scene.on_key(k)
        scene = self.scene

        # seleção com o dedo (fora da prática)
        if not isinstance(scene, PlayScene) and scene.buttons:
            clicked, prog = self.pointer.update(self.hands, t, scene.hit_button)
            if self.pointer.target != self.dwell_target and self.pointer.target:
                self.audio.play("ui_hover", 0.6)
            self.dwell_target, self.dwell_progress = self.pointer.target, prog
            if clicked:
                scene.on_click(clicked)
                scene = self.scene
        else:
            self.dwell_target, self.dwell_progress = None, 0.0

        scene.update(t, dt, self.hands)
        scene = self.scene
        scene.draw_world(img, self.glow, t)
        if frame is not None and isinstance(scene, PlayScene):
            self._hands_over(img, frame)
        if isinstance(scene, PlayScene):
            self._skeleton(img)
        self.ripples.update_draw(img, dt)
        self.particles.update_draw(img, self.glow, dt)
        self.glow.apply(img, 0.9)
        scene.draw_hud(img, t)
        self.glow.apply(img, 0.9)
        if not isinstance(scene, PlayScene):
            self._skeleton_light(img)
        if self.pointer.pos is not None and not isinstance(scene, PlayScene):
            p = self.pointer.pos
            gfx.circle(img, p, 16, C["text"], 0.9, thickness=2)
            gfx.arc(img, p, 24, self.dwell_progress, C["good"], 5)
        self.fps = 0.9 * self.fps + 0.1 / dt
        gfx.text(img, f"{self.fps:4.0f} fps", (12, H - 8), 12, C["line"], "lb", bold=False)
        return img

    def _skeleton_light(self, img):
        for side, h in self.hands.items():
            col = cfg.HAND_COLOR[side]
            pts = h.lm[:, :2].astype(int)
            for a, b in CONNECTIONS:
                cv2.line(img, tuple(pts[a]), tuple(pts[b]), col, 1, cv2.LINE_AA)

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        cv2.setWindowProperty(cfg.WINDOW, cv2.WND_PROP_FULLSCREEN,
                              cv2.WINDOW_FULLSCREEN if self.fullscreen else cv2.WINDOW_NORMAL)

    def run(self):
        cv2.namedWindow(cfg.WINDOW, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(cfg.WINDOW, W, H)
        keys = []
        worker = None
        if self.cap is not None:
            worker = CameraWorker(self.cap, self.tracker, self.clock)
            worker.start()
        seq = 0
        try:
            while self.running:
                frame, hands = None, None
                if worker is not None:
                    seq, latest = worker.get(seq)
                    if latest is not None:
                        frame, hands, _ = latest
                else:
                    time.sleep(1 / 60)
                img = self.step(frame, keys, hands)
                cv2.imshow(cfg.WINDOW, img)
                k = cv2.waitKeyEx(1)
                keys = [k] if k != -1 else []
                if cv2.getWindowProperty(cfg.WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                    break
        finally:
            if worker is not None:
                worker.alive = False
                worker.join(timeout=1)
            self.close()

    def close(self):
        self.audio.close()
        if self.cap is not None:
            self.cap.release()
        cv2.destroyAllWindows()
