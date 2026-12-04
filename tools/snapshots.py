"""Gera capturas de tela das telas do TocaAR sem webcam (relógio simulado).

    python tools/snapshots.py docs/img

Útil para testes visuais e para o material de divulgação.
"""
import sys
from pathlib import Path

import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tocaar.app import App  # noqa: E402
from tocaar.lessons import for_instrument  # noqa: E402
from tocaar.scenes import HubScene, PlayScene  # noqa: E402


class FakeClock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def run(app, clock, seconds, fps=30):
    img = None
    for _ in range(int(seconds * fps)):
        clock.t += 1 / fps
        img = app.step(None)
    return img


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    clock = FakeClock()
    app = App(camera=False, autoplay=True, mute=True, headless=True, clock=clock)
    shots = []

    shots.append(("01_menu", run(app, clock, 1.0)))
    app.push(HubScene(app, "bongo"))
    shots.append(("02_hub_bongo", run(app, clock, 0.5)))

    def session(key, idx, mode, t, name):
        lesson = for_instrument(key)[idx]
        app.push(PlayScene(app, key, lesson, mode))
        shots.append((name, run(app, clock, t)))
        while len(app.stack) > 2:
            app.pop()

    session("bongo", 5, "aula", 2.0, "03_bongo_contagem")
    session("bongo", 5, "aula", 6.4, "04_bongo_aula")
    session("drums", 3, "jogo", 6.0, "05_bateria_jogo")
    session("drums", 1, "aula", 7.3, "06_bateria_aula")
    session("piano", 2, "aula", 7.0, "07_piano_aula")
    session("kalimba", 1, "aula", 7.2, "08_kalimba_aula")
    session("theremin", 1, "aula", 9.0, "09_teremim_aula")
    # resultado: roda a aula inteira
    lesson = for_instrument("bongo")[1]
    app.push(PlayScene(app, "bongo", lesson, "aula"))
    shots.append(("10_resultado", run(app, clock, 18)))

    for name, img in shots:
        cv2.imwrite(str(out / f"{name}.png"), img)
        print("salvo", out / f"{name}.png")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "docs/img")
