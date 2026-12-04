"""Currículo de exercícios.

Notação compacta (uma linha por exercício):
    ZONA[@MÃO][!][~DURAÇÃO]   ex.: "M@D!"  "H@E~0.5"  "C4~2"
    -            pausa (aceita ~DUR)
    A+B          golpes simultâneos (ex.: "H@D+K@E")
    |            barra de compasso (só leitura)
MÃO: E = esquerda, D = direita, * = qualquer (padrão).  "!" = acento (bater forte).
A duração está em tempos (semínimas); o padrão é o `step` do exercício.
Melodias usadas são de domínio público.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Event:
    beat: float
    zone: str
    hand: str = "*"
    accent: bool = False
    dur: float = 1.0


@dataclass
class Lesson:
    id: str
    instrument: str
    title: str
    goal: str                 # o que o exercício ensina
    tip: str                  # dica do professor antes de começar
    bpm: int
    seq: str
    step: float = 1.0
    loops: int = 2
    beats_per_bar: int = 4
    kind: str = "hit"         # "hit" | "pitch"
    events: list = field(default_factory=list)

    def __post_init__(self):
        self.events, self.length = parse(self.seq, self.step)
        # arredonda para compassos completos
        bars = -(-self.length // self.beats_per_bar)
        self.length = max(bars, 1) * self.beats_per_bar


def parse(seq: str, step: float = 1.0):
    beat = 0.0
    events = []
    for tok in seq.split():
        if tok == "|":
            continue
        dur = step
        if "~" in tok:
            tok, d = tok.rsplit("~", 1)
            dur = float(d)
        if tok != "-":
            for part in tok.split("+"):
                accent = part.endswith("!")
                part = part.rstrip("!")
                zone, hand = (part.split("@") + ["*"])[:2]
                events.append(Event(beat, zone, hand or "*", accent, dur))
        beat += dur
    return events, beat


L = Lesson
CURRICULUM: list[Lesson] = [
    # ------------------------------------------------------------- bongô
    L("bongo1", "bongo", "Primeiro pulso", "Sentir o pulso: uma batida por tempo",
      "Bata na HEMBRA (o tambor da direita) com a mão direita quando o anel encostar.", 70,
      "H@D H@D H@D H@D", loops=3),
    L("bongo2", "bongo", "Mãos alternadas", "Alternância direita/esquerda",
      "Direita, esquerda, direita, esquerda — as duas mãos têm o mesmo peso.", 76,
      "M@D M@E M@D M@E", loops=3),
    L("bongo3", "bongo", "Grave e agudo", "Ouvir e diferenciar as duas alturas",
      "Cada mão no seu lado: agudo (macho) com a esquerda, grave (hembra) com a direita.", 78,
      "M@E H@D M@E H@D | M@E M@E H@D -", loops=2),
    L("bongo4", "bongo", "Acentos", "Dinâmica: forte e fraco",
      "O tempo 1 é acentuado (!) — bata mais rápido. Os outros, leves.", 80,
      "M@E! H@D M@E H@D | M@E! H@D H@D! H@D", loops=2),
    L("bongo5", "bongo", "Colcheias", "Subdivisão: duas batidas por tempo",
      "Agora são duas batidas por tempo. Conte: 1-e-2-e-3-e-4-e.", 72,
      "M@D M@E M@D M@E M@D M@E M@D M@E", step=0.5, loops=3),
    L("bongo6", "bongo", "Martillo (simplificado)", "O padrão-base do bongô na salsa",
      "O martillo é o 'martelinho' contínuo. O tempo 4 abre no grave.", 84,
      "M@D! M@E M@D M@E M@D M@E H@D! M@E", step=0.5, loops=3),

    # ------------------------------------------------------------- bateria
    L("drums1", "drums", "Bumbo no tempo", "Pulso no bumbo",
      "Use qualquer mão no BUMBO, sempre junto do anel.", 80,
      "K K K K", loops=3),
    L("drums2", "drums", "Backbeat", "A base do pop/rock: 2 e 4 na caixa",
      "Bumbo (mão direita) no 1 e 3; caixa (mão esquerda) no 2 e 4.", 84,
      "K@D S@E K@D S@E", loops=3),
    L("drums3", "drums", "Chimbal em colcheias", "Regularidade da mão direita",
      "Mão direita no CHIMBAL, constante como um relógio.", 80,
      "H@D H@D H@D H@D H@D H@D H@D H@D", step=0.5, loops=2),
    L("drums4", "drums", "Rock básico", "Coordenação das duas mãos",
      "Direita no chimbal (lado direito) sem parar; esquerda alterna bumbo e caixa.", 76,
      "H@D+K@E H@D H@D+S@E H@D H@D+K@E H@D H@D+S@E H@D", step=0.5, loops=3),
    L("drums5", "drums", "Virada nos tons", "Fechar a frase com uma virada",
      "Groove e virada: TOM 1 com a esquerda, TOM 2 com a direita. Termine no PRATO!", 80,
      "K@D S@E K@D S@E | T1@E T1@E T2@D T2@D | C@E! - - -", loops=2),

    # ------------------------------------------------------------- piano
    L("piano1", "piano", "Dó, Ré, Mi", "Localizar as primeiras notas",
      "Use um dedo de cada vez. Dó é a tecla branca à esquerda das duas pretas.", 66,
      "C4 D4 E4 - E4 D4 C4 -", loops=2),
    L("piano2", "piano", "Escala de Dó maior", "A escala mais importante",
      "Suba e desça devagar. Ouça como a escala 'volta para casa' no Dó.", 72,
      "C4 D4 E4 F4 G4 A4 B4 C5 | C5 B4 A4 G4 F4 E4 D4 C4~2", loops=1),
    L("piano3", "piano", "Brilha, brilha estrelinha", "Primeira melodia completa",
      "Melodia tradicional. Repare no salto de Dó para Sol.", 76,
      "C4 C4 G4 G4 A4 A4 G4~2 F4 F4 E4 E4 D4 D4 C4~2", loops=1),
    L("piano4", "piano", "Ode à Alegria", "Graus conjuntos e ritmo pontuado",
      "Beethoven, 9ª Sinfonia. Quase tudo anda nota a nota.", 80,
      "E4 E4 F4 G4 G4 F4 E4 D4 C4 C4 D4 E4 E4~1.5 D4~0.5 D4~2", loops=1),
    L("piano5", "piano", "Acorde de Dó", "Notas simultâneas (acorde)",
      "Três dedos ao mesmo tempo: Dó-Mi-Sol.", 60,
      "C4+E4+G4~2 -~2 C4+E4+G4~2 C4~2", loops=2),

    # ------------------------------------------------------------- kalimba
    L("kalimba1", "kalimba", "Pentatônica", "Escala de 5 notas — impossível soar mal",
      "As lâminas alternam lados: o grave fica no centro.", 70,
      "C4 D4 E4 G4 A4 C5~2 - A4 G4 E4 D4 C4~2", loops=1),
    L("kalimba2", "kalimba", "Frei João", "Cânone tradicional",
      "Melodia de domínio público (Frère Jacques).", 80,
      "C4 D4 E4 C4 C4 D4 E4 C4 E4 F4 G4~2 E4 F4 G4~2", loops=1),
    L("kalimba3", "kalimba", "A ovelhinha", "Repetição de notas e ritmo",
      "Melodia tradicional (Mary had a little lamb).", 84,
      "E4 D4 C4 D4 E4 E4 E4~2 D4 D4 D4~2 E4 G4 G4~2", loops=1),

    # ------------------------------------------------------------- teremim
    L("theremin1", "theremin", "Encontre a nota", "Afinação: sustentar uma altura",
      "Mova o indicador direito na horizontal até a faixa. Segure firme!", 60,
      "C4~4 E4~4 G4~4 C5~4", loops=1, kind="pitch"),
    L("theremin2", "theremin", "Escala no ar", "Afinação passo a passo",
      "Cada nota dura 2 tempos. Use a mão esquerda para o volume.", 70,
      "C4~2 D4~2 E4~2 F4~2 G4~2 A4~2 B4~2 C5~2", loops=1, kind="pitch"),
    L("theremin3", "theremin", "Saltos", "Intervalos grandes com precisão",
      "Saltos de quinta e oitava. Antecipe o movimento.", 66,
      "C4~2 G4~2 C5~2 G4~2 E4~2 C4~4", loops=1, kind="pitch"),
]

CALIBRATION = Lesson("calib", "*", "Calibrar latência", "Medir o atraso câmera+processamento",
                     "Bata em qualquer zona junto com cada clique.", 90,
                     "* * * * * * * * * * * *", loops=1)


def for_instrument(key: str) -> list[Lesson]:
    return [l for l in CURRICULUM if l.instrument == key]
