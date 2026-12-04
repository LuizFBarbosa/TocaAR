"""Grava um GIF (e um MP4) do TocaAR tocando sozinho (robô), sem webcam.

    python tools/make_gif.py docs/img/tocaar.gif

Usa o relógio simulado, então o resultado é idêntico a cada execução.
"""
import sys
from pathlib import Path

import cv2
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tocaar.app import App  # noqa: E402
from tocaar.lessons import for_instrument  # noqa: E402
from tocaar.scenes import HubScene, PlayScene  # noqa: E402

FPS_SIM = 30          # passo da simulação
KEEP = 2              # guarda 1 a cada 2 quadros -> 15 fps no GIF
SIZE = (640, 360)

# (instrumento, índice do exercício, modo, segundos extras após a contagem, segundos gravados)
CLIPS = [
    ("bongo", 5, "aula", 0.6, 4.0),
    ("drums", 3, "jogo", 0.8, 4.0),
    ("piano", 2, "aula", 0.2, 4.0),
    ("kalimba", 1, "aula", 0.2, 3.4),
    ("theremin", 1, "aula", 0.4, 4.0),
]


class FakeClock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def main(out):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    clock = FakeClock()
    app = App(camera=False, autoplay=True, mute=True, headless=True, clock=clock)
    frames = []

    def tick(n, record):
        for i in range(n):
            clock.t += 1 / FPS_SIM
            img = app.step(None)
            if record and i % KEEP == 0:
                frames.append(cv2.resize(img, SIZE, interpolation=cv2.INTER_AREA))

    tick(int(1.6 * FPS_SIM), True)                  # menu
    app.push(HubScene(app, "bongo"))
    tick(int(0.3 * FPS_SIM), False)
    for key, idx, mode, warm, rec in CLIPS:
        lesson = for_instrument(key)[idx]
        app.push(PlayScene(app, key, lesson, mode))
        count_in = 2 * lesson.beats_per_bar * 60 / lesson.bpm   # 2 compassos de contagem
        tick(int((count_in + warm) * FPS_SIM), False)
        tick(int(rec * FPS_SIM), True)
        while len(app.stack) > 2:
            app.pop()

    fps_out = FPS_SIM / KEEP
    # MP4 (alternativa ao GIF)
    mp4 = out.with_suffix(".mp4")
    vw = cv2.VideoWriter(str(mp4), cv2.VideoWriter_fourcc(*"mp4v"), fps_out, SIZE)
    for f in frames:
        vw.write(f)
    vw.release()

    # GIF com paleta única (estável, sem cintilação entre quadros)
    rgb = [Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB)) for f in frames]
    sample = Image.new("RGB", (SIZE[0], SIZE[1] * 4))
    for i, k in enumerate(range(0, len(rgb), max(1, len(rgb) // 4))[:4]):
        sample.paste(rgb[k], (0, SIZE[1] * i))
    pal = sample.quantize(colors=128, method=Image.Quantize.MEDIANCUT)
    gif = [im.quantize(palette=pal, dither=Image.Dither.NONE) for im in rgb]
    gif[0].save(out, save_all=True, append_images=gif[1:], duration=int(1000 / fps_out),
                loop=0, optimize=True, disposal=1)
    print(f"{len(frames)} quadros -> {out} ({out.stat().st_size / 1e6:.1f} MB), "
          f"{mp4} ({mp4.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "docs/img/tocaar.gif")
