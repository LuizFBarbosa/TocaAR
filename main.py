"""TocaAR — instrumento virtual guiado com OpenCV + MediaPipe.

Uso:
    python main.py                 # webcam padrão
    python main.py --camera 1      # outra webcam
    python main.py --no-camera     # só teclado (A S D F ... tocam as zonas)
    python main.py --auto          # o "robô" toca sozinho (demonstração/testes)
"""
import argparse
import os

os.environ.setdefault("GLOG_minloglevel", "2")       # silencia logs do MediaPipe
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")

from tocaar.app import App  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="TocaAR — aprenda música tocando no ar")
    ap.add_argument("--camera", type=int, default=0, help="índice da webcam")
    ap.add_argument("--no-camera", action="store_true", help="sem webcam (modo teclado)")
    ap.add_argument("--auto", action="store_true", help="robô toca as notas (demonstração)")
    ap.add_argument("--mute", action="store_true", help="sem áudio")
    a = ap.parse_args()
    App(camera=not a.no_camera, autoplay=a.auto, mute=a.mute, cam_index=a.camera).run()


if __name__ == "__main__":
    main()
