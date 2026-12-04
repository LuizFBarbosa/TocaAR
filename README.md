# TocaAR — instrumento virtual guiado

Aprenda ritmo e melodia tocando **no ar**, de frente para a webcam. O TocaAR
desenha o instrumento sobre a sua imagem espelhada, rastreia 21 pontos de cada mão
com MediaPipe e **ensina**: mostra a hora, a zona e a mão de cada golpe, corrige na
hora ("use a mão esquerda", "120 ms adiantado") e diagnostica sua execução no fim.

![TocaAR tocando bongô, bateria, piano, kalimba e teremim](docs/img/tocaar.gif)

<sub>Modo demonstração: o robô do app tocando sozinho (sem webcam). Versão em vídeo:
[docs/img/tocaar.mp4](docs/img/tocaar.mp4).</sub>

**▶ Experimente no navegador:** [luizfbarbosa.github.io/TocaAR](https://luizfbarbosa.github.io/TocaAR/)
(Chrome ou Edge, permita a câmera; também funciona só com clique/teclado).

## Destaques

- **5 instrumentos, 22 exercícios progressivos** — bongô, bateria (pads), piano,
  kalimba e teremim, do primeiro pulso até melodias e grooves.
- **Professor em tempo real** — anéis de aproximação, mão-guia fantasma, cor por mão
  (ciano = esquerda, magenta = direita) e dicas como "use a mão esquerda" ou
  "você está adiantando".
- **Ergonomia de espelho** — cada mão toca o seu lado da tela; nenhum exercício pede
  braços cruzados (há um teste automático garantindo isso).
- **Detecção de golpe de verdade** — pico de velocidade + desaceleração brusca, com
  intensidade; passar a mão devagar não toca.
- **Som 100% sintetizado** — nenhum arquivo de áudio.
- **Duas versões** — desktop em Python (OpenCV) e web em JavaScript (sem build),
  publicável no GitHub Pages.

## Instalação (Python, Windows)

Mais fácil: dê dois cliques em **`TocaAR.bat`**. Na primeira vez ele cria o ambiente
virtual e instala as dependências; depois só abre o app (aceita as mesmas opções,
ex.: `TocaAR.bat --camera 1`).

Manual:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

O modelo de mãos (`models/hand_landmarker.task`, ~7,8 MB) é baixado automaticamente
do repositório oficial do MediaPipe na primeira execução.

Opções: `--camera 1` (outra webcam) · `--no-camera` (só teclado) · `--auto` (o robô
toca sozinho) · `--mute`.

## Versão web (navegador)

A pasta [`web/`](web/) é o mesmo app em JavaScript puro (sem build): MediaPipe Tasks for
Web (GPU), Web Audio e Canvas. Mesmos 5 instrumentos, 22 exercícios e modos, mais
clique/toque nas zonas (útil em tablet).

Testar localmente (a câmera só é liberada em `localhost` ou HTTPS):

```powershell
.venv\Scripts\python -m http.server 8765 --bind 127.0.0.1 --directory web
```

Abra `http://localhost:8765` no Chrome ou Edge. Parâmetros úteis: `?nocam` (inicia sem
câmera), `?auto` (o robô toca), `?scene=bongo:5:aula` (abre um exercício direto).

### Publicar no GitHub Pages

O workflow [.github/workflows/pages.yml](.github/workflows/pages.yml) publica a pasta
`web/` a cada push na branch `main`. O Pages serve em HTTPS, que é o que o navegador
exige para liberar a câmera.

1. Crie o repositório no GitHub e envie o projeto (`git push` na `main`).
2. Em *Settings → Pages → Build and deployment → Source*, escolha **GitHub Actions**
   (uma única vez).
3. Acompanhe em *Actions → Deploy TocaAR web*. Ao terminar, o site fica em
   `https://<usuário>.github.io/<repositório>/`.

O modelo de mãos vai junto em `web/models/` (7,8 MB); se faltar, o app baixa do
servidor oficial do MediaPipe. Repositório privado só publica Pages em planos pagos.

### Se a câmera não ligar no navegador

A página mostra o motivo. Os mais comuns:

- **Permissão negada:** clique no ícone de câmera na barra de endereço → Permitir.
  No Windows, confira também *Configurações → Privacidade → Câmera → apps da área de
  trabalho*.
- **Câmera em uso:** feche o app Python, Teams, OBS etc. — só um programa por vez.
- **Arquivo aberto direto (`file://`)**: não funciona; use `localhost` ou o Pages.

## Instrumentos e exercícios (22)

| Instrumento | Gesto | Exercícios |
|---|---|---|
| **Bongô** | golpe da mão no macho (agudo) e na hembra (grave) | pulso, mãos alternadas, grave/agudo, acentos, colcheias, martillo |
| **Bateria (pads)** | golpes em 6 pads | bumbo no tempo, backbeat, chimbal em colcheias, rock básico, virada |
| **Piano** | um dedo "pressiona" a tecla | Dó-Ré-Mi, escala de Dó, Brilha brilha estrelinha, Ode à Alegria, acorde de Dó |
| **Kalimba** | dedilhar as lâminas | pentatônica, Frei João, A ovelhinha |
| **Teremim** | indicador direito = altura, mão esquerda = volume | encontre a nota, escala no ar, saltos |

## Modos

- **Aula**: contagem de 2 compassos, metrônomo, anéis que se fecham sobre a zona,
  **mão-guia fantasma**, cores por mão (ciano = esquerda, magenta = direita), dica do
  professor e diagnóstico final. Uma estrela libera o próximo exercício.
- **Demonstração**: o app toca o exercício sozinho com a mão-guia; em seguida começa a aula.
- **Jogo**: notas caem até as zonas, combo x1–x4, barra de energia e +6 BPM a cada volta.
- **Livre**: toque sem regras, com medidor de força e metrônomo opcional (M, +/-).
- **Calibração**: mede o atraso câmera + processamento e o compensa no julgamento.

## Controles

| Onde | Mão | Teclado |
|---|---|---|
| Menus | aponte o **indicador** para um botão e segure ~1 s | 1–5, setas, Enter, Esc |
| Prática | bata / pressione as zonas | `A S D F G H J K L Z X C V B N` tocam as zonas · P pausa · M metrônomo · Q escala (teremim) · Esc sai |
| Global | — | **I** inverte esquerda/direita (se a câmera trocar as mãos) · F11 tela cheia (Python) |

## Como funciona

```
webcam ─► thread da câmera: espelha ─► MediaPipe Hand Landmarker (640x360, modo VIDEO)
            │                            └─► filtro One Euro por ponto-chave + velocidades
            ▼
laço principal: detector de golpes ─► zona/instrumento ─► síntese de som (sounddevice)
                     │                                    └─► juiz de ritmo ─► professor
                     └─► interface OpenCV (palco, brilho neon, partículas, HUD)
```

- **Golpe ≠ passar a mão.** O detector exige pico de velocidade descendente
  (em "tamanhos de mão por segundo", independente da distância) seguido de
  desaceleração brusca, e só rearma quando a mão sobe de novo.
- **Piano/kalimba:** a velocidade da ponta do dedo é medida *relativa à própria
  articulação*, então um dedo que abaixa dispara a nota e a mão inteira descendo não
  vira um acorde acidental.
- **Intensidade:** a velocidade do golpe vira volume e é usada para avaliar acentos.
- **Julgamento:** PERFEITO ±55 ms, ÓTIMO ±100 ms, BOM ±160 ms; mão trocada rebaixa
  uma categoria; a média e o desvio dos erros de tempo alimentam o diagnóstico.
- **Som:** todos os timbres são sintetizados com NumPy (membranas com queda de
  altura, ruído filtrado, parciais inarmônicas). Não há arquivos de áudio.
- **Realidade aumentada:** depois de desenhar o instrumento, o app recoloca os pixels
  das suas mãos por cima (máscara a partir dos landmarks), então as mãos aparecem
  na frente do tambor.

## Estrutura

```
main.py               entrada (CLI)
tocaar/config.py      paleta, janelas de julgamento, caminhos
tocaar/tracking.py    MediaPipe + filtro One Euro
tocaar/gestures.py    detectores de golpe (mão e dedo) e seleção por apontar
tocaar/audio.py       síntese procedural + mixer de baixa latência + teremim
tocaar/instruments.py bongô, bateria, piano, kalimba, teremim
tocaar/lessons.py     currículo em notação compacta (fácil de criar exercícios)
tocaar/scoring.py     juiz, professor (diagnóstico) e progresso (JSON)
tocaar/scenes.py      telas: menu, hub, prática, resultados
tocaar/app.py         laço principal, thread da câmera, composição AR
tools/snapshots.py    gera capturas de tela sem webcam
tools/make_gif.py     grava o GIF/MP4 de demonstração (robô tocando)
web/                  versão web (index.html + js/ + models/)
TocaAR.bat            atalho para rodar no Windows
tests/test_core.py    testes do detector, do juiz e da ergonomia das mãos
```

### Criar um exercício

```python
Lesson("bongo7", "bongo", "Meu ritmo", "o que ensina", "dica do professor", 90,
       "M@D! M@E H@D - | M@D M@E H@D H@E", step=0.5, loops=2)
```
`ZONA@MÃO!~DURAÇÃO`, `-` pausa, `A+B` simultâneo, `|` barra de compasso.

O progresso fica em `%APPDATA%\TocaAR\progresso.json`.

## Limites honestos

Sem contato físico, a câmera não avalia postura dos dedos, uso do punho, tensão
muscular nem rebote. O TocaAR é ótimo para **ritmo, coordenação, leitura de padrões,
memória e primeiro contato com o instrumento**. Para a técnica, ele complementa o
instrumento físico e o professor, mas não os substitui.
