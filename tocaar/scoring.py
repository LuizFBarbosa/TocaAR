"""Avaliação musical: tempo, zona, mão, intensidade — e o "professor".

Cada golpe é comparado com a nota esperada mais próxima no tempo. O
resultado alimenta três coisas: o julgamento imediato (PERFEITO/ÓTIMO/BOM/
FALHA), uma dica curta na hora ("use a mão esquerda") e o diagnóstico final
(tendência de adiantar/atrasar, regularidade, erros de mão, acentos).
"""
from __future__ import annotations

import json
import statistics
from dataclasses import dataclass, field

from . import config as cfg
from .config import HAND_NAME

GRADE_PTS = {g: p for g, _, p in cfg.WINDOWS}
GRADE_PTS["FALHA"] = 0
GRADE_COLOR = {"PERFEITO": cfg.C["gold"], "ÓTIMO": cfg.C["good"], "BOM": cfg.C["ok"],
               "FALHA": cfg.C["bad"], "ZONA ERRADA": cfg.C["bad"], "FORA DO TEMPO": cfg.C["muted"]}
ORDER = [g for g, _, _ in cfg.WINDOWS] + ["FALHA"]


@dataclass
class Note:
    t_ms: float
    zone: str
    hand: str
    accent: bool
    dur_ms: float
    loop: int = 0
    lead_ms: float = 1500.0   # quanto tempo antes a nota aparece na tela
    judged: bool = False
    grade: str = ""
    # teremim
    good_ms: float = 0.0
    perfect_ms: float = 0.0


@dataclass
class Judgement:
    grade: str
    dt: float = 0.0
    hint: str = ""
    note: Note | None = None


@dataclass
class Judge:
    notes: list[Note]
    zone_label: callable = str
    counts: dict = field(default_factory=lambda: {g: 0 for g in ORDER})
    offsets: list = field(default_factory=list)
    hand_errors: int = 0
    zone_errors: int = 0
    extra: int = 0
    accent_total: int = 0
    accent_weak: int = 0
    combo: int = 0
    max_combo: int = 0
    score: int = 0

    # ------------------------------------------------------------ golpes
    def on_strike(self, zone: str | None, side: str, t_ms: float, intensity: float) -> Judgement | None:
        win = cfg.MISS_AFTER_MS
        cand = [n for n in self.notes if not n.judged and abs(n.t_ms - t_ms) <= win]
        if not cand:
            self.extra += 1
            return Judgement("FORA DO TEMPO", hint="Espere o anel fechar sobre a zona.")
        match = [n for n in cand if n.zone == "*" or n.zone == zone]
        if not match:
            self.zone_errors += 1
            target = min(cand, key=lambda n: abs(n.t_ms - t_ms))
            self._break()
            return Judgement("ZONA ERRADA", hint=f"Era {self.zone_label(target.zone)}.", note=target)
        n = min(match, key=lambda n: abs(n.t_ms - t_ms))
        dt = t_ms - n.t_ms
        grade = "BOM"
        for g, w, _ in cfg.WINDOWS:
            if abs(dt) <= w:
                grade = g
                break
        hint = ""
        if n.hand != "*" and side != n.hand:
            self.hand_errors += 1
            grade = ORDER[min(ORDER.index(grade) + 1, 2)]
            hint = f"Use a mão {HAND_NAME[n.hand]}!"
        if n.accent:
            self.accent_total += 1
            if intensity < 0.5:
                self.accent_weak += 1
                hint = hint or "Acento: bata mais forte!"
        if not hint and grade != "PERFEITO":
            hint = f"{abs(int(dt))} ms {'adiantado' if dt < 0 else 'atrasado'}"
        self._apply(n, grade)
        self.offsets.append(dt)
        return Judgement(grade, dt, hint, n)

    # ------------------------------------------------------------ teremim
    def on_pitch(self, now_ms: float, midi: float | None, amp: float, dt_ms: float):
        for n in self.notes:
            if n.judged or not (n.t_ms <= now_ms <= n.t_ms + n.dur_ms):
                continue
            if midi is None or amp < 0.12:
                return None
            from .audio import note_to_midi
            cents = (midi - note_to_midi(n.zone)) * 100
            if abs(cents) <= 50:
                n.perfect_ms += dt_ms
            if abs(cents) <= 100:
                n.good_ms += dt_ms
            return cents
        return None

    def _settle_pitch(self, n: Note):
        q = (n.perfect_ms + 0.5 * (n.good_ms - n.perfect_ms)) / max(n.dur_ms, 1)
        grade = "PERFEITO" if q >= 0.7 else "ÓTIMO" if q >= 0.5 else "BOM" if q >= 0.25 else "FALHA"
        if grade == "FALHA":
            self._miss(n)
        else:
            self._apply(n, grade)
        return Judgement(grade, note=n, hint=f"{int(q * 100)}% do tempo afinado")

    # ------------------------------------------------------------ tempo
    def update(self, now_ms: float, pitch=False) -> list[Judgement]:
        out = []
        for n in self.notes:
            if n.judged:
                continue
            if pitch and now_ms > n.t_ms + n.dur_ms:
                out.append(self._settle_pitch(n))
            elif not pitch and now_ms > n.t_ms + cfg.MISS_AFTER_MS:
                self._miss(n)
                out.append(Judgement("FALHA", note=n, hint=f"Faltou: {self.zone_label(n.zone)}"))
        return out

    def _apply(self, n: Note, grade: str):
        n.judged, n.grade = True, grade
        self.counts[grade] += 1
        self.combo += 1
        self.max_combo = max(self.max_combo, self.combo)
        mult = 1 + min(self.combo // 8, 3)
        self.score += GRADE_PTS[grade] * mult

    def _miss(self, n: Note):
        n.judged, n.grade = True, "FALHA"
        self.counts["FALHA"] += 1
        self._break()

    def _break(self):
        self.combo = 0

    # ------------------------------------------------------------ resumo
    @property
    def judged(self):
        return sum(self.counts.values())

    @property
    def accuracy(self) -> float:
        n = self.judged
        if n == 0:
            return 0.0
        pts = sum(GRADE_PTS[g] * c for g, c in self.counts.items())
        return pts / (n * 300) - min(self.extra * 0.01, 0.1)

    @property
    def stars(self) -> int:
        a = self.accuracy
        return 3 if a >= 0.9 else 2 if a >= 0.75 else 1 if a >= 0.55 else 0

    def diagnosis(self) -> list[str]:
        tips = []
        if len(self.offsets) >= 4:
            mean = statistics.fmean(self.offsets)
            sd = statistics.pstdev(self.offsets)
            if mean > 35:
                tips.append(f"Você tende a ATRASAR ~{int(mean)} ms. Antecipe levemente o golpe.")
            elif mean < -35:
                tips.append(f"Você tende a ADIANTAR ~{int(-mean)} ms. Espere o anel fechar.")
            else:
                tips.append(f"Tempo bem centrado (média {mean:+.0f} ms). Ótimo!")
            if sd > 70:
                tips.append(f"Regularidade: variação de ±{int(sd)} ms. Conte em voz alta ou use o metrônomo.")
        if self.hand_errors:
            tips.append(f"{self.hand_errors} golpe(s) com a mão trocada. Siga as cores: ciano = esquerda, magenta = direita.")
        if self.zone_errors:
            tips.append(f"{self.zone_errors} golpe(s) na zona errada. Olhe a zona acesa antes de bater.")
        if self.accent_total and self.accent_weak / self.accent_total > 0.3:
            tips.append("Acentos fracos: nos tempos marcados com ! bata mais rápido (velocidade = volume).")
        if self.extra > 3:
            tips.append(f"{self.extra} batidas extras fora do tempo. Relaxe a mão entre os golpes.")
        if self.counts["FALHA"] > self.judged * 0.3:
            tips.append("Muitas notas perdidas: tente o modo Aula de novo com calma antes do Jogo.")
        return tips or ["Execução limpa. Avance para o próximo exercício!"]


# ----------------------------------------------------------------- progresso
class Progress:
    def __init__(self):
        self.data = {"lessons": {}, "game_best": {}, "latency_ms": cfg.DEFAULT_LATENCY_MS}
        try:
            self.data.update(json.loads(cfg.SAVE_FILE.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass

    def save(self):
        try:
            cfg.SAVE_DIR.mkdir(parents=True, exist_ok=True)
            cfg.SAVE_FILE.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as e:
            print("Não foi possível salvar o progresso:", e)

    def lesson(self, lid):
        return self.data["lessons"].get(lid, {"stars": 0, "best": 0.0, "plays": 0})

    def record(self, lid, acc, stars):
        cur = self.lesson(lid)
        cur = {"stars": max(cur["stars"], stars), "best": max(cur["best"], acc), "plays": cur["plays"] + 1}
        self.data["lessons"][lid] = cur
        self.save()

    def unlocked(self, lessons, i):
        return i == 0 or self.lesson(lessons[i - 1].id)["stars"] >= 1

    @property
    def latency_ms(self):
        return self.data.get("latency_ms", cfg.DEFAULT_LATENCY_MS)

    def set_latency(self, ms):
        self.data["latency_ms"] = int(ms)
        self.save()

    def game_best(self, key):
        return self.data["game_best"].get(key, 0)

    def set_game_best(self, key, score):
        if score > self.game_best(key):
            self.data["game_best"][key] = score
            self.save()
            return True
        return False
