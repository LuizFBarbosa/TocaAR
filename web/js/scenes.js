// Telas: menu, hub do instrumento, prática e resultados (porte de tocaar/scenes.py).
import { W, H, C, HAND_COLOR as HC, MISS_AFTER_MS } from "./config.js";
import * as g from "./gfx.js";
import { noteToMidi, midiToHz } from "./audio.js";
import { HandStrikes, FingerStrikes } from "./gestures.js";
import { INSTRUMENTS, make } from "./instruments.js";
import { CALIBRATION, forInstrument } from "./lessons.js";
import { Judge, GRADE_COLOR } from "./scoring.js";

const TEST_KEYS = "asdfghjklzxcvbn";
const gauss = () => { let u = 0, v = 0; while (!u) u = Math.random(); while (!v) v = Math.random(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * v); };
const fmt = (n) => n.toLocaleString("pt-BR");

class Scene {
  constructor(app) { this.app = app; this.buttons = []; }
  update() {} drawWorld() {} drawHud() {} onKey() {} onClick() {} onPointer() {}
  hitButton(p) { const b = this.buttons.find(([, [x, y, w, h]]) => p[0] >= x && p[0] <= x + w && p[1] >= y && p[1] <= y + h); return b ? b[0] : null; }
  hov(id) { return this.app.dwellTarget === id ? this.app.dwellProgress : 0; }
}

function button(ctx, [x, y, w, h], label, sub = "", color = C.any, hover = 0, selected = false, size = 26) {
  g.rrect(ctx, x, y, w, h, C.panel, 0.82, 18);
  if (selected || hover > 0) g.rrect(ctx, x, y, w, h, color, 0.18 + 0.25 * hover, 18);
  g.rrect(ctx, x, y, w, h, selected || hover > 0 ? color : C.line, 1, 18, 3);
  if (hover > 0) g.rrect(ctx, x + 8, y + h - 10, (w - 16) * hover, 4, color, 1, 2);
  if (sub) { g.text(ctx, label, x + w / 2, y + h / 2 - 11, size, C.text, "mm"); g.text(ctx, sub, x + w / 2, y + h / 2 + 17, 15, C.muted, "mm", false); }
  else g.text(ctx, label, x + w / 2, y + h / 2, size, C.text, "mm");
}

function icon(ctx, key, x, y, s, color) {
  if (key === "bongo") for (const [dx, r] of [[-0.32, 0.3], [0.34, 0.38]]) {
    g.ellipse(ctx, x + dx * s, y + 0.12 * s, r * s, r * 0.5 * s, C.wood_dark);
    g.ellipse(ctx, x + dx * s, y, r * s, r * 0.5 * s, C.skin);
    g.ellipse(ctx, x + dx * s, y, r * s, r * 0.5 * s, C.wood, 1, 3);
  } else if (key === "drums") for (const [dx, dy, r, c] of [[-0.35, 0.15, 0.25, C.right], [0.3, 0.2, 0.28, "#FF7A3D"], [-0.05, -0.25, 0.22, C.left], [0.38, -0.3, 0.18, C.gold]])
    g.circle(ctx, x + dx * s, y + dy * s, r * s, c, 1, 4);
  else if (key === "piano") {
    for (let i = 0; i < 7; i++) g.rrect(ctx, x - 0.56 * s + i * 0.16 * s, y - 0.35 * s, 0.15 * s, 0.7 * s, C.text, 1, 3);
    for (const i of [0, 1, 3, 4, 5]) g.rrect(ctx, x - 0.46 * s + i * 0.16 * s, y - 0.35 * s, 0.1 * s, 0.42 * s, "#1C181E", 1, 3);
  } else if (key === "kalimba") {
    g.rrect(ctx, x - 0.55 * s, y - 0.45 * s, 1.1 * s, 0.9 * s, C.wood, 1, 0.2 * s);
    for (let i = 0; i < 7; i++) g.rrect(ctx, x - 0.45 * s + i * 0.13 * s, y - 0.35 * s, 0.09 * s, (0.6 - Math.abs(i - 3) * 0.08) * s, C.metal, 1, 5);
  } else if (key === "theremin") {
    ctx.save(); ctx.strokeStyle = color; ctx.lineWidth = 4; ctx.beginPath();
    for (let i = 0; i <= 40; i++) ctx.lineTo(x - 0.6 * s + (i * 1.2 * s) / 40, y + Math.sin((i / 40) * 4 * Math.PI) * 0.25 * s * (i / 40));
    ctx.stroke(); ctx.restore();
    g.line(ctx, x + 0.62 * s, y - 0.5 * s, x + 0.62 * s, y + 0.5 * s, C.metal, 4);
  }
}

function equalizer(ctx, glow, t, y = H - 22) {
  const n = 64, bw = W / n;
  for (let i = 0; i < n; i++) {
    const v = 0.5 + 0.5 * Math.sin(t * 2.3 + i * 0.45) * Math.sin(t * 1.1 + i * 0.13), h = 6 + 26 * v;
    const col = g.mix(C.left, C.right, i / n);
    ctx.fillStyle = col; ctx.fillRect(i * bw + 2, y - h, bw - 4, h);
    glow.rect(i * bw, y - h, bw, h, col, 0.35);
  }
}

// ===================================================================== menu
export class MenuScene extends Scene {
  constructor(app) {
    super(app);
    this.sel = 0;
    const cw = 216, ch = 270, gap = 22, x0 = (W - (5 * cw + 4 * gap)) / 2;
    this.cards = INSTRUMENTS.map((cls, i) => [cls, [x0 + i * (cw + gap), 190, cw, ch]]);
    this.buttons = [...this.cards.map(([cls, r]) => [cls.key, r]), ["calib", [W / 2 - 330, 500, 310, 64]], ["reset", [W / 2 + 20, 500, 310, 64]]];
  }
  drawHud(ctx, t) {
    const app = this.app;
    g.text(ctx, "TocaAR", W / 2 + 3, 78, 84, C.violet, "mm");
    g.text(ctx, "TocaAR", W / 2, 75, 84, C.text, "mm");
    g.text(ctx, "instrumento virtual guiado  •  aprenda tocando no ar", W / 2, 140, 22, C.muted, "mm", false);
    this.cards.forEach(([cls, [x, y, w, h]], i) => {
      const hov = this.hov(cls.key), sel = i === this.sel, col = cls.color;
      g.rrect(ctx, x, y, w, h, C.panel, 0.86, 22);
      if (sel || hov) g.rrect(ctx, x, y, w, h, col, 0.12 + 0.25 * hov, 22);
      g.rrect(ctx, x, y, w, h, sel || hov ? col : C.line, 1, 22, 3);
      icon(ctx, cls.key, x + w / 2, y + 80, 120, col);
      g.text(ctx, i + 1, x + 18, y + 16, 18, C.muted, "lt");
      g.text(ctx, cls.title, x + w / 2, y + 160, 26, C.text, "mm");
      g.wrap(ctx, cls.tagline, 15, w - 30).forEach((ln, j) => g.text(ctx, ln, x + w / 2, y + 190 + j * 19, 15, C.muted, "mm", false));
      const ls = forInstrument(cls.key), got = ls.reduce((a, l) => a + app.progress.lesson(l.id).stars, 0);
      g.star(ctx, x + w / 2 - 34, y + h - 28, 11, C.gold);
      g.text(ctx, `${got}/${ls.length * 3}`, x + w / 2 - 16, y + h - 28, 18, C.gold, "lm");
      if (hov) g.rrect(ctx, x + 14, y + h - 8, (w - 28) * hov, 4, col, 1, 2);
    });
    button(ctx, this.buttons[5][1], "Calibrar latência", `atual: ${app.progress.latencyMs} ms`, C.left, this.hov("calib"));
    button(ctx, this.buttons[6][1], "Zerar progresso", "apaga estrelas e recordes", C.bad, this.hov("reset"));
    const hint = app.hasCamera ? "Aponte o indicador para um cartão e segure  •  ou clique / teclas 1-5, setas e Enter"
      : "Sem câmera: clique nas zonas ou use o teclado (A S D F... tocam as zonas)";
    g.text(ctx, hint, W / 2, 600, 17, C.muted, "mm", false);
    equalizer(ctx, app.glow, t);
  }
  onKey(k) {
    if (k === "ArrowLeft") this.sel = (this.sel + 4) % 5;
    else if (k === "ArrowRight") this.sel = (this.sel + 1) % 5;
    else if (k === "Enter" || k === " ") this.onClick(INSTRUMENTS[this.sel].key);
    else if (k >= "1" && k <= "5") this.onClick(INSTRUMENTS[+k - 1].key);
    else if (k.toLowerCase() === "c") this.onClick("calib");
  }
  onClick(id) {
    const app = this.app;
    app.audio.play("ui_select");
    if (id === "calib") app.push(new PlayScene(app, "bongo", CALIBRATION, "calib"));
    else if (id === "reset") { if (this._confirm && performance.now() - this._confirm < 3000) { app.progress.reset(); app.toast("Progresso zerado"); this._confirm = 0; } else { this._confirm = performance.now(); app.toast("Clique de novo para confirmar"); } }
    else app.push(new HubScene(app, id));
  }
}

// ===================================================================== hub
const MODES = [["aula", "AULA", "guiada, com professor", C.good], ["demo", "DEMONSTRAÇÃO", "veja e ouça primeiro", C.left],
  ["jogo", "JOGO", "acelera a cada volta", C.right], ["livre", "LIVRE", "toque sem regras", C.gold]];

export class HubScene extends Scene {
  constructor(app, key) {
    super(app);
    this.key = key; this.inst = make(key); this.cls = INSTRUMENTS.find((c) => c.key === key);
    this.lessons = forInstrument(key); this.sel = 0;
    this.lessons.forEach((_, i) => { if (app.progress.unlocked(this.lessons, i)) this.sel = i; });
    this.buttons = [...MODES.map(([id], i) => [id, [60, 200 + i * 92, 330, 78]]), ["back", [60, 578, 330, 56]],
      ...this.lessons.map((_, i) => ["L" + i, [440, 176 + i * 72, 780, 62]])];
  }
  rect(id) { return this.buttons.find((b) => b[0] === id)[1]; }
  update() {
    const tg = this.app.dwellTarget;
    if (tg && tg[0] === "L") { const i = +tg.slice(1); if (this.app.progress.unlocked(this.lessons, i)) this.sel = i; }
  }
  drawHud(ctx) {
    const app = this.app;
    g.rrect(ctx, 0, 0, W, H, C.bg, 0.55, 0);
    icon(ctx, this.key, 110, 95, 90, this.cls.color);
    g.text(ctx, this.cls.title, 190, 78, 44, C.text, "lm");
    g.text(ctx, this.cls.tagline, 190, 118, 19, C.muted, "lm", false);
    g.text(ctx, "MODO", 60, 172, 15, C.muted, "lb");
    for (const [id, lb, sub, col] of MODES) button(ctx, this.rect(id), lb, sub, col, this.hov(id));
    button(ctx, this.rect("back"), "Voltar", "", C.line, this.hov("back"), false, 22);
    g.text(ctx, "EXERCÍCIOS  (aponte para escolher; segure para começar a AULA)", 440, 160, 15, C.muted, "lb");
    this.lessons.forEach((l, i) => {
      const [x, y, w, h] = this.rect("L" + i), un = app.progress.unlocked(this.lessons, i), pr = app.progress.lesson(l.id), sel = i === this.sel;
      const hov = un ? this.hov("L" + i) : 0;
      g.rrect(ctx, x, y, w, h, sel ? C.panel2 : C.panel, 0.9, 16);
      if (sel) g.rrect(ctx, x, y, w, h, C.good, 1, 16, 3);
      if (hov) g.rrect(ctx, x + 10, y + h - 8, (w - 20) * hov, 4, C.good, 1, 2);
      g.circle(ctx, x + 36, y + h / 2, 20, un ? C.violet : C.line);
      g.text(ctx, un ? i + 1 : "×", x + 36, y + h / 2, 20, C.text, "mm");
      g.text(ctx, l.title, x + 72, y + 20, 22, un ? C.text : C.muted, "lm");
      g.text(ctx, `${l.goal}  •  ${l.bpm} BPM`, x + 72, y + 44, 15, C.muted, "lm", false);
      for (let s = 0; s < 3; s++) g.star(ctx, x + w - 100 + s * 30, y + h / 2, 11, C.gold, s < pr.stars);
      if (pr.plays) g.text(ctx, `${Math.round(pr.best * 100)}%`, x + w - 136, y + h / 2, 16, C.muted, "rm");
    });
    const l = this.lessons[this.sel];
    g.rrect(ctx, 440, H - 96, 780, 70, C.panel, 0.9, 16);
    g.text(ctx, "DICA DO PROFESSOR", 460, H - 80, 13, C.gold, "lm");
    g.text(ctx, l.tip, 460, H - 52, 18, C.text, "lm", false);
    g.text(ctx, "Setas escolhem  •  Enter = Aula  •  D = Demonstração  •  J = Jogo  •  L = Livre  •  Esc volta", W / 2, H - 12, 14, C.muted, "mb", false);
  }
  onKey(k) {
    const kl = k.toLowerCase();
    if (k === "ArrowUp") this.sel = Math.max(0, this.sel - 1);
    else if (k === "ArrowDown") { if (this.sel + 1 < this.lessons.length && this.app.progress.unlocked(this.lessons, this.sel + 1)) this.sel++; }
    else if (k === "Enter" || k === " ") this.onClick("aula");
    else if (kl === "d") this.onClick("demo"); else if (kl === "j") this.onClick("jogo"); else if (kl === "l") this.onClick("livre");
    else if (k === "Escape") this.onClick("back");
  }
  onClick(id) {
    const app = this.app; app.audio.play("ui_select");
    if (id === "back") app.pop();
    else if (id[0] === "L") { const i = +id.slice(1); if (app.progress.unlocked(this.lessons, i)) { this.sel = i; app.push(new PlayScene(app, this.key, this.lessons[i], "aula")); } }
    else if (id === "livre") app.push(new PlayScene(app, this.key, null, "livre"));
    else app.push(new PlayScene(app, this.key, this.lessons[this.sel], id));
  }
}

// ===================================================================== prática
export class PlayScene extends Scene {
  constructor(app, key, lesson, mode) {
    super(app);
    Object.assign(this, { key, lesson, mode });
    this.inst = make(key);
    this.pitch = this.inst.detector === "continuous";
    this.det = this.inst.detector === "finger" ? new FingerStrikes() : this.pitch ? null : new HandStrikes();
    this.metronome = mode !== "livre";
    this.bpm = lesson ? lesson.bpm : 90;
    Object.assign(this, { popups: [], hint: "", hintT: -9, pausedAt: null, pausedTotal: 0, energy: 1, lastInt: 0, hits: 0,
      liveCents: null, finished: false, queue: [], freeBeat: null });
    this.bot = mode === "demo" || app.autoplay;
    this.botJudge = app.autoplay && mode !== "demo";
    this._timeline();
  }
  _timeline() {
    this.notes = []; this.beats = []; this.loopBpm = [];
    const L = this.lesson, now = this.app.now;
    if (!L) { this.start = now + 0.2; this.endMs = Infinity; this.judge = null; return; }
    const bpb = L.beatsPerBar, countin = this.mode === "jogo" ? 1 : 2, mspb0 = 60000 / this.bpm, loops = this.mode === "jogo" ? 8 : L.loops;
    for (let i = 0; i < countin * bpb; i++) this.beats.push({ ms: (i - countin * bpb) * mspb0, down: i % bpb === 0 });
    let t = 0;
    for (let lp = 0; lp < loops; lp++) {
      const bpm = this.bpm + (this.mode === "jogo" ? 6 * lp : 0), mspb = 60000 / bpm;
      this.loopBpm.push([t, bpm]);
      for (const ev of L.events) this.notes.push({ tMs: t + ev.beat * mspb, zone: ev.zone, hand: ev.hand, accent: ev.accent,
        durMs: ev.dur * mspb, loop: lp, leadMs: (this.mode === "jogo" ? 2.5 : 2) * mspb, judged: false, grade: "", goodMs: 0, perfectMs: 0 });
      for (let b = 0; b < L.length; b++) this.beats.push({ ms: t + b * mspb, down: b % bpb === 0 });
      t += L.length * mspb;
    }
    this.endMs = t + 0.6 * mspb0;
    this.start = now + (countin * bpb * mspb0) / 1000 + 0.6;
    this.nextBeat = 0;
    this.judge = new Judge(this.notes, (z) => this.inst.noteLabel(z));
  }
  songMs(t = this.app.now) { return (t - this.start - this.pausedTotal - (this.pausedAt ? t - this.pausedAt : 0)) * 1000; }
  curBpm(ms) { let b = this.bpm; for (const [st, bb] of this.loopBpm) if (ms >= st) b = bb; return b; }

  update(t, dt, hands) {
    if (this.pausedAt) return;
    const ms = this.songMs(t), au = this.app.audio;
    // metrônomo agendado no relógio do áudio (sem tremer com a taxa de quadros)
    if (this.metronome && this.lesson) {
      while (this.nextBeat < this.beats.length && this.beats[this.nextBeat].ms <= ms + 120) {
        const b = this.beats[this.nextBeat++];
        if (b.ms >= ms - 30) au.play(b.down ? "click_hi" : "click_lo", b.ms < 0 ? 0.6 : 0.35, au.now + Math.max(0, (b.ms - ms) / 1000));
      }
    } else if (this.lesson) { while (this.nextBeat < this.beats.length && this.beats[this.nextBeat].ms <= ms + 120) this.nextBeat++; }
    if (this.metronome && !this.lesson) {
      const b = Math.floor(ms / (60000 / this.bpm));
      if (b !== this.freeBeat) { this.freeBeat = b; au.play(b % 4 === 0 ? "click_hi" : "click_lo", 0.35); }
    }
    if (this.pitch) {
      if (!this.bot) this.inst.update(hands, au, t);
      if (this.judge && ms >= 0) this.liveCents = this.judge.onPitch(ms, this.inst.cur, this.inst.amp, dt * 1000);
    }
    let strikes = this.det && this.app.freshHands ? this.det.update(hands) : [];
    strikes = strikes.concat(this.queue); this.queue = [];
    if (this.bot) strikes = strikes.concat(this._botStrikes(ms));
    for (const s of strikes) this._onStrike(s, t);
    if (this.judge && !(this.bot && !this.botJudge)) for (const j of this.judge.update(ms, this.pitch)) this._show(j, t);
    if (this.lesson && ms > this.endMs && !this.finished) this._finish();
    if (this.mode === "jogo" && this.energy <= 0 && !this.finished) this._finish();
  }
  _botStrikes(ms) {
    const out = [];
    for (const n of this.notes) {
      if (n.bot || n.tMs > ms) continue;
      n.bot = true;
      if (this.pitch) { this.inst.cur = noteToMidi(n.zone) + (Math.random() - 0.5) * 0.4; this.inst.amp = 0.7; this.app.audio.theremin(true, midiToHz(this.inst.cur), 0.6); continue; }
      const z = n.zone !== "*" ? this.inst.zone(n.zone) : this.inst.zones[0]; if (!z) continue;
      const jit = this.botJudge ? gauss() * 25 : 0, side = n.hand !== "*" ? n.hand : z.c[0] > W / 2 ? "D" : "E";
      out.push({ side, pos: [...z.c], t: this.start + this.pausedTotal + (n.tMs + jit) / 1000, intensity: n.accent ? 0.9 : 0.55, source: "bot", zone: z });
    }
    if (this.pitch && ms > this.endMs - 400) this.app.audio.theremin(false);
    return out;
  }
  _onStrike(s, t) {
    const z = s.zone || this.inst.hitTest(s.pos); if (!z) return;
    const [snd, gain] = this.inst.sound(z, s.intensity);
    this.app.audio.play(snd, gain);
    const col = HC[s.side];
    this.inst.trigger(z, s.intensity, t, col);
    const p = s.source === "bot" ? z.c : s.pos;
    this.app.particles.burst(p[0], p[1], col, Math.round(10 + 18 * s.intensity));
    this.app.ripples.add(z.c[0], z.c[1], z.shape === "circle" ? z.r : Math.min(...z.size) / 2, col, z.squash);
    this.lastInt = s.intensity; this.hits++;
    if (!this.judge || (this.bot && !this.botJudge)) return;
    const ms = this.songMs(s.t) - (["bot", "key", "pointer"].includes(s.source) ? 0 : this.app.progress.latencyMs);
    if (ms < -MISS_AFTER_MS) return;
    const j = this.judge.onStrike(z.id, s.side, ms, s.intensity);
    if (j) this._show(j, t, z);
  }
  _show(j, t, z = null) {
    const n = j.note;
    if (!z && n) z = n.zone !== "*" ? this.inst.zone(n.zone) : null;
    let pos = !z ? [W / 2, H * 0.35] : z.shape === "circle" ? [z.c[0], z.c[1] - z.r * z.squash - 40] : [z.c[0], z.c[1] - z.size[1] / 2 - 40];
    if (this.pitch) pos = [W / 2, H * 0.42];
    pos[0] = Math.min(W - 110, Math.max(110, pos[0]));
    const sub = ["PERFEITO", "ÓTIMO", "BOM"].includes(j.grade) && !this.pitch ? `${j.dt >= 0 ? "+" : ""}${Math.round(j.dt)} ms` : "";
    this.popups.push({ text: j.grade, sub, pos, color: GRADE_COLOR[j.grade] || C.text, t });
    if (j.hint) { this.hint = j.hint; this.hintT = t; }
    if (j.grade === "FALHA") this.app.audio.play("ui_miss", 0.5);
    if (this.mode === "jogo") {
      const d = { PERFEITO: 0.04, "ÓTIMO": 0.03, BOM: 0.015, FALHA: -0.14, "ZONA ERRADA": -0.08 }[j.grade] ?? -0.02;
      this.energy = Math.min(1, Math.max(0, this.energy + d));
    }
    if (j.grade === "PERFEITO" && z) this.app.particles.burst(z.c[0], z.c[1], C.gold, 10, 250, 4);
  }
  _finish() {
    this.finished = true; this.app.audio.theremin(false);
    if (this.mode === "demo") this.app.replace(new PlayScene(this.app, this.key, this.lesson, "aula"));
    else this.app.replace(new ResultScene(this.app, this));
  }

  // ------------------------------------------------------------ desenho
  drawWorld(ctx, glow, t) {
    const ms = this.songMs(t), guide = {}, up = [];
    if (this.lesson && this.mode !== "livre") {
      for (const n of this.notes) {
        if (n.judged && !this.bot) continue;
        const d = n.tMs - ms;
        if (this.pitch) { if (d >= -n.durMs && d <= n.leadMs) up.push([n, d]); }
        else if (d >= (this.bot ? -60 : -MISS_AFTER_MS) && d <= n.leadMs) up.push([n, d]);
      }
      if (up.length) {
        const first = Math.min(...up.map((x) => x[1]));
        for (const [n, d] of up) if (d - first < 30 || (this.pitch && d <= 0)) guide[n.zone] = [HC[n.hand], Math.min(1, Math.max(0, 1 - Math.max(d, 0) / n.leadMs))];
      }
    }
    this.inst.draw(ctx, glow, t, guide);
    if (this.pitch) return this._pitchTargets(ctx, glow, up);
    const per = {};
    for (const x of [...up].sort((a, b) => a[1] - b[1])) (per[x[0].zone] ||= []).push(x);
    const draw = Object.values(per).flatMap((l) => l.slice(0, this.mode === "jogo" ? 6 : 2)).sort((a, b) => b[1] - a[1]);
    for (const [n, d] of draw) {
      if (n.zone === "*") { for (const z of this.inst.zones) this._approach(ctx, glow, z, n, d); continue; }
      const z = this.inst.zone(n.zone); if (!z) continue;
      if (z.shape === "rect" || this.mode === "jogo") this._falling(ctx, glow, z, n, d); else this._approach(ctx, glow, z, n, d);
    }
    if (up.length && ["aula", "demo", "calib"].includes(this.mode)) {
      const [n, d] = up.reduce((a, b) => (b[1] < a[1] ? b : a));
      const z = this.inst.zone(n.zone);
      if (z && z.shape === "circle") this._ghost(ctx, z, n, d);
    }
  }
  _approach(ctx, glow, z, n, d) {
    const u = Math.min(1, Math.max(0, d / n.leadMs)), r = z.r * (1 + 1.4 * u), col = HC[n.hand];
    g.ellipse(ctx, z.c[0], z.c[1], r, r * z.squash, col, 0.35 + 0.6 * (1 - u), n.accent ? 9 : 5);
    glow.circle(z.c[0], z.c[1], r * (0.5 + 0.5 * z.squash), col, 0.5 * (1 - u), 12);
    if (n.accent && u < 0.6) g.text(ctx, "FORTE!", z.c[0], z.c[1] + z.r * 0.62, 18, C.gold, "mm");
  }
  _falling(ctx, glow, z, n, d) {
    const u = Math.min(1, Math.max(-0.2, d / n.leadMs)), top = 150, col = HC[n.hand];
    const hitY = z.shape === "rect" ? z.c[1] + (this.inst.fallTo === "bottom" ? z.size[1] / 2 - 30 : -z.size[1] / 2) : z.c[1];
    const y = hitY - u * (hitY - top);
    if (z.shape === "rect") {
      const len = Math.max(16, (n.durMs / n.leadMs) * (hitY - top) * 0.85), w = z.size[0] - 10, y0 = Math.max(y - len, top), h = y - y0;
      if (h > 0) {
        g.rrect(ctx, z.c[0] - w / 2, y0, w, h, col, 0.85, 10); glow.rect(z.c[0] - w / 2, y0, w, h, col, 0.55);
        if (h > 28) g.text(ctx, this.inst.noteLabel(n.zone).split(" ")[0], z.c[0], y - 14, 15, C.bg, "mm");
      }
    } else {
      g.line(ctx, z.c[0], top, z.c[0], hitY, C.line, 2);
      const r = n.accent ? 32 : 24;
      g.circle(ctx, z.c[0], y, r, col, 0.95); g.circle(ctx, z.c[0], y, r, C.text, 1, 2);
      glow.circle(z.c[0], y, r * 1.6, col, 0.8);
      g.text(ctx, n.hand !== "*" ? n.hand : "", z.c[0], y, 18, C.bg, "mm");
    }
  }
  _ghost(ctx, z, n, d) {
    const u = Math.min(1, Math.max(0, d / n.leadMs)), s = z.r * 0.9;
    const lift = Math.sin((Math.min(u * 2, 1) * Math.PI) / 2) * s * 0.9, cx = z.c[0], cy = z.c[1] - lift - s * 0.2;
    const col = HC[n.hand], side = n.hand !== "*" ? n.hand : "D";
    ctx.save(); ctx.globalAlpha = 0.33; ctx.fillStyle = col; ctx.strokeStyle = col; ctx.lineCap = "round"; ctx.lineWidth = s * 0.14;
    ctx.beginPath(); ctx.ellipse(cx, cy, s * 0.42, s * 0.36, 0, 0, 7); ctx.fill();
    [-0.27, -0.09, 0.09, 0.27].forEach((dx, i) => { const ln = s * (i === 1 || i === 2 ? 0.55 : 0.45);
      ctx.beginPath(); ctx.moveTo(cx + dx * s, cy - s * 0.2); ctx.lineTo(cx + dx * s * 1.15, cy - s * 0.2 - ln); ctx.stroke(); });
    const td = side === "D" ? -1 : 1;
    ctx.beginPath(); ctx.moveTo(cx + td * s * 0.32, cy + s * 0.05); ctx.lineTo(cx + td * s * 0.62, cy - s * 0.2); ctx.stroke();
    ctx.restore();
    g.text(ctx, { E: "ESQ", D: "DIR" }[n.hand] || "", cx, cy, 20, C.text, "mm");
  }
  _pitchTargets(ctx, glow, up) {
    const inst = this.inst, top = H * 0.4, bottom = H * 0.95, span = 2200;
    for (const [n, d] of up) {
      const x = inst.midiToX(noteToMidi(n.zone));
      let ya = bottom - (d / span) * (bottom - top), yb = ya - (n.durMs / span) * (bottom - top);
      ya = Math.min(ya, bottom); yb = Math.max(yb, top); if (ya <= yb) continue;
      const act = d <= 0, col = act ? C.good : C.any;
      g.rrect(ctx, x - 34, yb, 68, ya - yb, col, act ? 0.45 : 0.3, 14);
      g.rrect(ctx, x - 34, yb, 68, ya - yb, col, 1, 14, 2);
      g.text(ctx, inst.noteLabel(n.zone), x, yb + 16, 15, C.text, "mm");
      if (act) glow.rect(x - 34, yb, 68, ya - yb, col, 0.5);
    }
    g.line(ctx, inst.X0, bottom, inst.X1, bottom, C.muted, 2);
    if (inst.cur != null) { const x = inst.midiToX(inst.cur); g.line(ctx, x, top, x, bottom, C.right, 2); g.circle(ctx, x, bottom, 12, C.right); }
  }
  drawHud(ctx, t) {
    const ms = this.songMs(t), app = this.app;
    g.rrect(ctx, 20, 14, W - 40, 66, C.panel, 0.86, 18);
    const lbl = { aula: "AULA", demo: "DEMONSTRAÇÃO", jogo: "JOGO", livre: "LIVRE", calib: "CALIBRAÇÃO" }[this.mode];
    const mc = { aula: C.good, demo: C.left, jogo: C.right, livre: C.gold, calib: C.left }[this.mode];
    const [w] = g.text(ctx, lbl, 44, 47, 15, mc, "lm");
    g.text(ctx, `${INSTRUMENTS.find((c) => c.key === this.key).title}  ·  ${this.lesson ? this.lesson.title : "Modo livre"}`, 54 + w, 47, 22, C.text, "lm");
    const bpm = this.curBpm(ms);
    if (this.lesson) {
      const mspb = 60000 / bpm, bpb = this.lesson.beatsPerBar;
      const beat = Math.floor(ms / (ms >= 0 ? mspb : 60000 / this.bpm)), frac = ms >= 0 ? (ms / mspb) % 1 : 0;
      for (let b = 0; b < bpb; b++) { const on = ((beat % bpb) + bpb) % bpb === b;
        g.circle(ctx, W / 2 - 20 + b * 30, 47, (b === 0 ? 11 : 8) + (on ? 3 * (1 - frac) : 0), on ? C.gold : C.line); }
    }
    g.text(ctx, `${bpm} BPM`, W / 2 + 120, 47, 18, C.muted, "lm");
    if (this.judge) {
      const j = this.judge;
      g.text(ctx, fmt(j.score), W - 44, 36, 24, C.text, "rm");
      g.text(ctx, `precisão ${j.judged ? Math.round(Math.max(j.accuracy, 0) * 100) + "%" : "--"}   combo x${j.combo}`, W - 44, 62, 14, C.muted, "rm", false);
      g.rrect(ctx, 20, 84, (W - 40) * Math.min(1, Math.max(0, ms / this.endMs)), 4, mc, 1, 2);
    } else if (this.mode === "livre") {
      g.text(ctx, `${this.hits} batidas`, W - 44, 36, 22, C.text, "rm");
      g.text(ctx, "M metrônomo  +/- BPM", W - 44, 62, 14, C.muted, "rm", false);
    }
    if (this.mode === "jogo") {
      const hh = 300 * this.energy, col = this.energy > 0.5 ? C.good : this.energy > 0.25 ? C.gold : C.bad;
      g.rrect(ctx, W - 50, 120, 18, 300, C.panel, 0.85, 9); g.rrect(ctx, W - 50, 420 - hh, 18, hh, col, 1, 9);
      g.text(ctx, "ENERGIA", W - 41, 438, 12, C.muted, "mm");
      const lp = this.loopBpm.filter(([st]) => ms >= st).length;
      g.text(ctx, `VOLTA ${Math.max(lp, 1)}`, W - 41, 104, 13, C.right, "mm");
    }
    if (this.mode === "livre" && !this.pitch) {
      const hh = 240 * this.lastInt;
      g.rrect(ctx, W - 50, 120, 18, 240, C.panel, 0.85, 9); g.rrect(ctx, W - 50, 360 - hh, 18, hh, C.gold, 1, 9);
      g.text(ctx, "FORÇA", W - 41, 378, 12, C.muted, "mm");
      this.lastInt *= 0.985;
    }
    if (this.lesson && ms < 0) {
      const mspb = 60000 / this.bpm, n = Math.floor(-ms / mspb) + 1;
      if (n <= this.lesson.beatsPerBar) { const k = 1 - ((-ms) % mspb) / mspb; g.text(ctx, n, W / 2, H * 0.3, Math.round(90 + 40 * (1 - k)), C.text, "mm", true, 0.4 + 0.6 * k); }
      else g.text(ctx, "Prepare-se...", W / 2, H * 0.3, 44, C.text, "mm");
      this._teacher(ctx, this.lesson.tip, C.gold, "PROFESSOR");
    } else if (this.mode === "demo") this._teacher(ctx, "Observe a mão-guia e escute. Depois é a sua vez!", C.left, "DEMONSTRAÇÃO");
    else if (this.hint && t - this.hintT < 1.8) this._teacher(ctx, this.hint, C.gold, "PROFESSOR");
    else if (this.pitch && this.liveCents != null && this.lesson) {
      const c = this.liveCents, m = Math.abs(c) <= 50 ? "Afinado! Segure..." : c < 0 ? "Vá para a DIREITA (mais agudo) >>" : "<< Vá para a ESQUERDA (mais grave)";
      this._teacher(ctx, `${m}   (${c >= 0 ? "+" : ""}${Math.round(c)}¢)`, Math.abs(c) <= 50 ? C.good : C.gold, "AFINAÇÃO");
    } else if (this.lesson && ["aula", "calib"].includes(this.mode) && !this.pitch) {
      const nx = this.notes.find((n) => !n.judged && n.tMs > ms - 100);
      if (nx) this._teacher(ctx, `Próxima: ${nx.zone !== "*" ? this.inst.noteLabel(nx.zone) : "qualquer zona"}  com a ${{ E: "mão ESQUERDA", D: "mão DIREITA", "*": "qualquer mão" }[nx.hand]}`, HC[nx.hand], "A SEGUIR");
    }
    this.popups = this.popups.filter((p) => t - p.t <= 0.8);
    for (const p of this.popups) {
      const age = t - p.t, k = 1 - age / 0.8, y = p.pos[1] - 40 * age;
      g.text(ctx, p.text, p.pos[0], y, Math.round(30 + 8 * k), p.color, "mm", true, k);
      if (p.sub) g.text(ctx, p.sub, p.pos[0], y + 26, 16, C.muted, "mm", false, k);
    }
    if (!app.hasHands && app.hasCamera && this.mode !== "demo" && ms > -500) g.text(ctx, "Mostre as mãos para a câmera", W / 2, H * 0.3, 26, C.muted, "mm");
    if (this.pitch && this.mode === "livre")
      this._teacher(ctx, `Mão direita: altura (horizontal)  •  mão esquerda: volume (altura)  •  Q = escala ${this.inst.quantize ? "ligada" : "desligada"}`, C.violet, "TEREMIM");
    if (this.pausedAt) {
      g.rrect(ctx, 0, 0, W, H, C.bg, 0.6, 0);
      g.text(ctx, "PAUSA", W / 2, H / 2 - 20, 72, C.text, "mm");
      g.text(ctx, "P continua  •  Esc sai", W / 2, H / 2 + 40, 20, C.muted, "mm", false);
    }
    g.text(ctx, "Esc sair  •  P pausa  •  M metrônomo  •  I inverte as mãos", W / 2, H - 8, 13, C.muted, "mb", false);
  }
  _teacher(ctx, msg, col, tag) {
    const w = Math.min(g.textW(ctx, msg, 20, false) + 60 + g.textW(ctx, tag, 13), W - 80), x = W / 2 - w / 2;
    g.rrect(ctx, x, 98, w, 42, C.panel, 0.88, 21); g.rrect(ctx, x, 98, w, 42, col, 1, 21, 2);
    const [tw] = g.text(ctx, tag, x + 22, 119, 13, col, "lm");
    g.text(ctx, msg, x + 34 + tw, 119, 20, C.text, "lm", false);
  }
  _queueZone(z, source) {
    const ms = this.songMs(), open = this.notes.filter((n) => !n.judged);
    const nx = open.length ? open.reduce((a, b) => (Math.abs(b.tMs - ms) < Math.abs(a.tMs - ms) ? b : a)) : null;
    const side = nx && nx.hand !== "*" ? nx.hand : z.c[0] > W / 2 ? "D" : "E";
    this.queue.push({ side, pos: [...z.c], t: this.app.now, intensity: 0.7, source, zone: z });
  }
  onPointer(p) {   // clique/toque numa zona = golpe
    if (this.pitch || this.pausedAt) return;
    const z = this.inst.hitTest(p); if (z) this._queueZone(z, "pointer");
  }
  onKey(k) {
    const kl = k.toLowerCase();
    if (k.length === 1 && TEST_KEYS.includes(kl) && !this.pitch) { const z = this.inst.zones[TEST_KEYS.indexOf(kl)]; if (z) this._queueZone(z, "key"); return; }
    if (k === "Escape") { this.app.audio.theremin(false); this.app.pop(); }
    else if (kl === "p") { if (this.pausedAt) { this.pausedTotal += this.app.now - this.pausedAt; this.pausedAt = null; } else this.pausedAt = this.app.now; }
    else if (kl === "m") this.metronome = !this.metronome;
    else if (kl === "q" && this.pitch) this.inst.quantize = !this.inst.quantize;
    else if ((k === "+" || k === "=") && this.mode === "livre") this.bpm = Math.min(200, this.bpm + 5);
    else if (k === "-" && this.mode === "livre") this.bpm = Math.max(40, this.bpm - 5);
  }
}

// ===================================================================== resultados
export class ResultScene extends Scene {
  constructor(app, play) {
    super(app);
    Object.assign(this, { play, judge: play.judge, lesson: play.lesson, mode: play.mode, newRecord: false, calibMsg: "", tShow: app.now });
    const j = this.judge;
    if (app.autoplay) {}
    else if (this.mode === "calib") {
      if (j.offsets.length >= 4) {
        const o = [...j.offsets].sort((a, b) => a - b), med = o[Math.floor(o.length / 2)];
        const nw = Math.round(Math.min(250, Math.max(0, app.progress.latencyMs + med)));
        app.progress.setLatency(nw);
        this.calibMsg = `Latência ajustada para ${nw} ms (desvio medido ${med >= 0 ? "+" : ""}${Math.round(med)} ms).`;
      } else this.calibMsg = "Poucas batidas detectadas. Tente de novo.";
    } else if (this.mode === "aula") app.progress.record(this.lesson.id, Math.max(j.accuracy, 0), j.stars);
    else if (this.mode === "jogo") this.newRecord = app.progress.setGameBest(this.lesson.id, j.score);
    if (j.stars >= 2 || this.newRecord) app.audio.play("ui_win");
    this.tips = j.diagnosis();
    this.buttons = [["retry", [W / 2 - 390, H - 120, 240, 70]], ["next", [W / 2 - 120, H - 120, 240, 70]], ["menu", [W / 2 + 150, H - 120, 240, 70]]];
  }
  drawHud(ctx, t) {
    const j = this.judge, age = t - this.tShow;
    g.rrect(ctx, 0, 0, W, H, C.bg, 0.78, 0);
    g.text(ctx, { aula: "Aula concluída", jogo: "Fim de jogo", calib: "Calibração" }[this.mode], W / 2, 60, 44, C.text, "mm");
    g.text(ctx, this.lesson.title, W / 2, 100, 20, C.muted, "mm", false);
    if (["aula", "jogo"].includes(this.mode)) for (let s = 0; s < 3; s++) {
      const filled = age > 0.3 + s * 0.25 && s < j.stars, r = s === 1 ? 44 : 34, x = W / 2 - 110 + s * 110, y = 170 - (s === 1 ? 10 : 0);
      g.star(ctx, x, y, r, filled ? C.gold : C.line, filled);
      if (filled) this.app.glow.circle(x, y, r * 1.4, C.gold, 0.5);
    }
    const px = 120, py = 240;
    g.rrect(ctx, px, py, 470, 300, C.panel, 0.9, 20);
    g.text(ctx, `${Math.round(Math.max(j.accuracy, 0) * 100)}%`, px + 30, py + 50, 64, C.text, "lm");
    g.text(ctx, "precisão", px + 30, py + 96, 16, C.muted, "lm", false);
    g.text(ctx, fmt(j.score), px + 440, py + 40, 28, C.text, "rm");
    g.text(ctx, `combo máx. x${j.maxCombo}`, px + 440, py + 72, 16, C.muted, "rm", false);
    if (this.newRecord) g.text(ctx, "NOVO RECORDE!", px + 440, py + 100, 18, C.gold, "rm");
    const tot = Math.max(j.judged, 1);
    ["PERFEITO", "ÓTIMO", "BOM", "FALHA"].forEach((gr, i) => {
      const y = py + 140 + i * 38, c = j.counts[gr];
      g.text(ctx, gr, px + 30, y, 16, GRADE_COLOR[gr], "lm");
      g.rrect(ctx, px + 140, y - 9, 250, 18, C.panel2, 1, 9); g.rrect(ctx, px + 140, y - 9, (250 * c) / tot, 18, GRADE_COLOR[gr], 1, 9);
      g.text(ctx, c, px + 440, y, 16, C.text, "rm");
    });
    const qx = 630;
    g.rrect(ctx, qx, py, 530, 300, C.panel, 0.9, 20);
    g.text(ctx, "DIAGNÓSTICO DO PROFESSOR", qx + 26, py + 30, 15, C.gold, "lm");
    let y = py + 66;
    for (const tip of [...(this.calibMsg ? [this.calibMsg] : []), ...this.tips].slice(0, 5)) {
      g.circle(ctx, qx + 32, y + 1, 5, C.good);
      for (const ln of g.wrap(ctx, tip, 18, 460)) { g.text(ctx, ln, qx + 46, y, 18, C.text, "lm", false); y += 25; }
      y += 10;
    }
    const nx = this.mode === "aula" ? "Próximo" : "Continuar";
    [["Repetir", C.left, "R"], [nx, C.good, "Enter"], ["Menu", C.line, "Esc"]].forEach(([lb, col, k], i) =>
      button(ctx, this.buttons[i][1], lb, k, col, this.hov(this.buttons[i][0])));
  }
  onKey(k) { if (k.toLowerCase() === "r") this.onClick("retry"); else if (k === "Enter" || k === " ") this.onClick("next"); else if (k === "Escape") this.onClick("menu"); }
  onClick(id) {
    const app = this.app, p = this.play; app.audio.play("ui_select");
    if (id === "retry") return app.replace(new PlayScene(app, p.key, p.lesson, p.mode));
    if (id === "menu" || p.mode === "calib" || !p.lesson) return app.pop();
    const ls = forInstrument(p.key), i = ls.findIndex((l) => l.id === p.lesson.id);
    if (p.mode === "aula" && i + 1 < ls.length && app.progress.unlocked(ls, i + 1)) app.replace(new PlayScene(app, p.key, ls[i + 1], "aula"));
    else app.pop();
  }
}
