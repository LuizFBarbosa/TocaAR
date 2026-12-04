// Instrumentos virtuais (porte de tocaar/instruments.py).
import { W, H, C } from "./config.js";
import * as g from "./gfx.js";
import { midiToName, noteToMidi, ptName } from "./audio.js";

class Zone {
  constructor(id, label, sub, shape, c, size, sound, color, extra = {}) {
    Object.assign(this, { id, label, sub, shape, c, size, sound, color, black: !!extra.black, extra });
  }
  contains(p, m = 1) {
    if (this.shape === "circle") return Math.hypot(p[0] - this.c[0], p[1] - this.c[1]) <= this.size[0] * m;
    return Math.abs(p[0] - this.c[0]) <= (this.size[0] / 2) * m && Math.abs(p[1] - this.c[1]) <= (this.size[1] / 2) * m;
  }
  get r() { return this.shape === "circle" ? this.size[0] : Math.max(...this.size) / 2; }
  get squash() { return this.extra.squash || 1; }
}

class Instrument {
  constructor() { this.zones = []; this.flash = {}; this.margin = 1.15; this.fallTo = "top"; this.detector = "hand"; this.build(); }
  build() {}
  zone(id) { return this.zones.find((z) => z.id === id) || null; }
  hitTest(p) {
    const order = [...this.zones].sort((a, b) => (a.black === b.black ? a.r - b.r : a.black ? -1 : 1));
    return order.find((z) => z.contains(p, this.margin)) || null;
  }
  sound(z, inten) { return [z.sound, 0.35 + 0.65 * inten]; }
  trigger(z, inten, t, color) { this.flash[z.id] = [t, inten, color || z.color]; }
  flashK(id, t, dur = 0.25) {
    const f = this.flash[id]; if (!f) return [0, null];
    const k = 1 - (t - f[0]) / dur;
    return k > 0 ? [k * (0.5 + 0.5 * f[1]), f[2]] : [0, null];
  }
  noteLabel(id) { const z = this.zone(id); return z ? z.label : id; }
}

// ===================================================================== bongô
class Bongo extends Instrument {
  static key = "bongo"; static title = "Bongô"; static tagline = "Ritmo, alternância de mãos e acentos"; static color = C.wood;
  build() {
    this.zones = [
      new Zone("M", "MACHO", "agudo", "circle", [W * 0.385, H * 0.7], [118], "bongo_macho", C.gold, { squash: 0.56 }),
      new Zone("H", "HEMBRA", "grave", "circle", [W * 0.625, H * 0.69], [148], "bongo_hembra", C.wood, { squash: 0.56 }),
    ];
  }
  draw(ctx, glow, t, guide = {}) {
    const [a, b] = this.zones;
    g.line(ctx, a.c[0] + a.r * 0.8, a.c[1] + 40, b.c[0] - b.r * 0.8, b.c[1] + 40, C.metal, 10);
    for (const z of this.zones) {
      const [k, fc] = this.flashK(z.id, t), r = z.r * (1 - 0.04 * k), [cx, cy] = z.c;
      g.ellipse(ctx, cx, cy + 34, r * 1.02, r * 0.5, C.wood_dark, 0.95);
      ctx.fillStyle = C.wood_dark; ctx.fillRect(cx - r * 1.02, cy, r * 2.04, 34);
      g.ellipse(ctx, cx, cy, r * 1.06, r * 0.56, C.wood);
      g.ellipse(ctx, cx, cy - 4, r * 0.94, r * 0.48, g.mix(C.skin, "#ffffff", k), 0.97);
      g.ellipse(ctx, cx, cy - 4, r * 0.94, r * 0.48, C.metal, 1, 4);
      for (let i = 0; i < 6; i++) {
        const ang = Math.PI * (0.1 + (0.8 * i) / 5);
        ctx.fillStyle = C.metal; ctx.fillRect(cx + Math.cos(ang) * r - 4, cy + Math.sin(ang) * r * 0.53, 8, 26);
      }
      if (guide[z.id]) { const [col, s] = guide[z.id];
        g.ellipse(ctx, cx, cy - 4, r * 0.94, r * 0.48, col, 0.25 + 0.35 * s); glow.circle(cx, cy, r * 0.8, col, 0.55 * s); }
      if (k > 0) glow.circle(cx, cy, r * (1 + 0.3 * k), fc, 0.8 * k);
      g.text(ctx, z.label, cx, cy - 12, 26, C.wood_dark, "mm");
      g.text(ctx, z.sub, cx, cy + 16, 18, C.wood_dark, "mm", false);
    }
  }
}

// ===================================================================== bateria
class Drums extends Instrument {
  static key = "drums"; static title = "Bateria (pads)"; static tagline = "Grooves, coordenação e independência"; static color = C.right;
  build() {
    // espelhada e sem cruzar braços: esquerda = prato, caixa, tom 1; direita = chimbal, tom 2
    const P = [["C", "PRATO", "crash", 0.16, 0.36, 82, "crash", "#FFC247"], ["S", "CAIXA", "snare", 0.27, 0.7, 95, "snare", "#FF3D9A"],
      ["T1", "TOM 1", "agudo", 0.42, 0.4, 80, "tom1", "#29D3FF"], ["K", "BUMBO", "kick", 0.47, 0.78, 100, "kick", "#FF7A3D"],
      ["T2", "TOM 2", "grave", 0.6, 0.4, 84, "tom2", "#8B5CF6"], ["H", "CHIMBAL", "hi-hat", 0.7, 0.7, 92, "hihat", "#5CF29A"]];
    this.zones = P.map(([i, l, s, x, y, r, snd, col]) => new Zone(i, l, s, "circle", [W * x, H * y], [r], snd, col));
  }
  draw(ctx, glow, t, guide = {}) {
    for (const z of this.zones) {
      const [k, fc] = this.flashK(z.id, t), [cx, cy] = z.c, r = z.r;
      g.circle(ctx, cx, cy, r, C.panel, 0.78);
      g.circle(ctx, cx, cy, r * 0.72, z.color, 0.25 + 0.6 * k);
      g.circle(ctx, cx, cy, r, z.color, 1, 4);
      glow.circle(cx, cy, r, z.color, 0.35 + 0.6 * k, 10);
      if (guide[z.id]) { const [col, s] = guide[z.id];
        g.circle(ctx, cx, cy, r * 0.72, col, 0.25 + 0.4 * s); glow.circle(cx, cy, r * 0.9, col, 0.6 * s); }
      if (k > 0) glow.circle(cx, cy, r * (1 + 0.35 * k), fc, 0.9 * k);
      g.text(ctx, z.label, cx, cy - 8, 24, C.text, "mm");
      g.text(ctx, z.sub, cx, cy + 18, 16, C.muted, "mm", false);
    }
  }
}

// ===================================================================== piano
class Piano extends Instrument {
  static key = "piano"; static title = "Piano"; static tagline = "Notas, escalas e melodias"; static color = C.left;
  build() {
    this.detector = "finger"; this.margin = 1.0;
    const first = noteToMidi("C4"), last = noteToMidi("C6"), whites = [];
    for (let m = first; m <= last; m++) if (!midiToName(m).includes("#")) whites.push(m);
    const kw = (W - 80) / whites.length, top = H * 0.53, bottom = H * 0.95, xs = {};
    this.kb = [40, top, W - 80, bottom - top];
    whites.forEach((m, i) => { const n = midiToName(m), x = 40 + kw * i; xs[m] = x;
      this.zones.push(new Zone(n, ptName(n), n, "rect", [x + kw / 2, (top + bottom) / 2], [kw - 4, bottom - top], "piano_" + n, C.text)); });
    for (let m = first; m < last; m++) {
      const n = midiToName(m); if (!n.includes("#")) continue;
      const x = xs[m - 1] + kw * 0.68, h = (bottom - top) * 0.58;
      this.zones.push(new Zone(n, ptName(n), n, "rect", [x + kw * 0.32, top + h / 2], [kw * 0.62, h], "piano_" + n, C.violet, { black: true }));
    }
  }
  draw(ctx, glow, t, guide = {}) {
    const [x, y, w, h] = this.kb;
    g.rrect(ctx, x - 12, y - 22, w + 24, h + 34, C.panel, 0.85, 16);
    g.rrect(ctx, x - 12, y - 14, w + 24, 6, C.violet, 0.9, 3);
    for (const z of [...this.zones.filter((z) => !z.black), ...this.zones.filter((z) => z.black)]) {
      const [k, fc] = this.flashK(z.id, t), zx = z.c[0] - z.size[0] / 2, zy = z.c[1] - z.size[1] / 2;
      if (z.black) {
        const base = g.mix("#1C181E", fc || C.violet, k);
        g.rrect(ctx, zx, zy, ...z.size, base, 1, 6);
        g.rrect(ctx, zx + 6, zy + 4, z.size[0] - 12, z.size[1] * 0.75, g.mix("#3C363E", base, k), 1, 4);
      } else g.rrect(ctx, zx, zy, ...z.size, g.mix("#F0E8EC", fc || C.text, k), 0.9, 8);
      if (guide[z.id]) { const [col, s] = guide[z.id];
        g.rrect(ctx, zx, zy, ...z.size, col, 0.35 + 0.45 * s, 8); glow.rect(zx, zy, ...z.size, col, 0.7 * s); }
      if (k > 0) glow.rect(zx, zy, ...z.size, fc || z.color, 0.8 * k);
      if (!z.black) {
        g.text(ctx, z.label, z.c[0], zy + z.size[1] - 34, 20, "#503750", "mm");
        g.text(ctx, z.id, z.c[0], zy + z.size[1] - 14, 13, "#8C7382", "mm", false);
      }
    }
  }
}

// ===================================================================== kalimba
class Kalimba extends Instrument {
  static key = "kalimba"; static title = "Kalimba"; static tagline = "Dedilhado suave e melodias simples"; static color = C.gold;
  static NOTES = ["C4", "D4", "E4", "F4", "G4", "A4", "B4", "C5", "D5", "E5", "F5"];
  build() {
    this.detector = "finger"; this.margin = 1.1; this.fallTo = "bottom";
    const N = Kalimba.NOTES, n = N.length, mid = Math.floor(n / 2), order = new Array(n);
    N.forEach((note, i) => { const off = Math.floor((i + 1) / 2); order[i % 2 ? mid - off : mid + off] = note; });
    const tw = 62, gap = 12, total = n * tw + (n - 1) * gap, x0 = (W - total) / 2, top = H * 0.4;
    this.board = [x0 - 50, top - 30, total + 100, H * 0.58];
    order.forEach((note, i) => {
      const len = H * (0.46 - 0.022 * N.indexOf(note)), cx = x0 + i * (tw + gap) + tw / 2;
      this.zones.push(new Zone(note, ptName(note), note, "rect", [cx, top + len / 2], [tw, len], "kalimba_" + note, C.metal));
    });
  }
  draw(ctx, glow, t, guide = {}) {
    const [x, y, w, h] = this.board;
    g.rrect(ctx, x, y, w, h, C.wood, 0.92, 40);
    g.circle(ctx, x + w / 2, y + h * 0.78, 46, C.wood_dark, 0.95);
    g.line(ctx, x + 20, y + 40, x + w - 20, y + 40, C.metal, 8);
    for (const z of this.zones) {
      const [k, fc] = this.flashK(z.id, t, 0.5), zx = z.c[0] - z.size[0] / 2, zy = z.c[1] - z.size[1] / 2;
      const shake = Math.sin(t * 90) * 3 * k;
      g.rrect(ctx, zx + shake, zy, ...z.size, g.mix(C.metal, fc || C.gold, k), 0.95, 22);
      if (guide[z.id]) { const [col, s] = guide[z.id];
        g.rrect(ctx, zx, zy, ...z.size, col, 0.35 + 0.45 * s, 22); glow.rect(zx, zy, ...z.size, col, 0.7 * s); }
      if (k > 0) glow.rect(zx, zy, ...z.size, fc || C.gold, 0.7 * k);
      g.text(ctx, z.label, z.c[0], zy + z.size[1] - 40, 18, "#323232", "mm");
      g.text(ctx, z.id.slice(0, -1), z.c[0], zy + z.size[1] - 18, 14, "#505050", "mm", false);
    }
  }
}

// ===================================================================== teremim
class Theremin extends Instrument {
  static key = "theremin"; static title = "Teremim"; static tagline = "Afinação no ar, sem tocar em nada"; static color = C.violet;
  build() {
    this.detector = "continuous";
    this.LOW = noteToMidi("C3"); this.HIGH = noteToMidi("C6");
    this.X0 = W * 0.1; this.X1 = W * 0.9; this.RULER_Y = H * 0.245;
    this.quantize = false; this.cur = null; this.amp = 0; this.trail = [];
  }
  xToMidi(x) { const k = Math.min(1, Math.max(0, (x - this.X0) / (this.X1 - this.X0))); return this.LOW + k * (this.HIGH - this.LOW); }
  midiToX(m) { return this.X0 + ((m - this.LOW) / (this.HIGH - this.LOW)) * (this.X1 - this.X0); }
  update(hands, audio, t) {
    const r = hands.D, l = hands.E;
    if (!r) { this.cur = null; this.amp = 0; audio.theremin(false); return; }
    let m = this.xToMidi(r.points.t8[0]);
    if (this.quantize) {
      const base = Math.floor(m / 12) * 12, cands = [];
      for (const o of [-12, 0, 12]) for (const s of [0, 2, 4, 5, 7, 9, 11]) cands.push(base + o + s);
      m = cands.reduce((a, b) => (Math.abs(b - m) < Math.abs(a - m) ? b : a));
    }
    this.amp = l ? Math.min(1, Math.max(0, 1.15 - l.points.palm[1] / (H * 0.85))) : 0.55;
    this.cur = m;
    audio.theremin(true, 440 * 2 ** ((m - 69) / 12), this.amp);
    this.trail.push([t, [...r.points.t8]]);
    this.trail = this.trail.filter((p) => t - p[0] < 0.6);
  }
  draw(ctx, glow, t, guide = {}) {
    const y = this.RULER_Y;
    g.rrect(ctx, this.X0 - 30, y - 46, this.X1 - this.X0 + 60, 100, C.panel, 0.8, 18);
    for (let m = this.LOW; m <= this.HIGH; m++) {
      const x = this.midiToX(m), n = midiToName(m), white = !n.includes("#");
      g.line(ctx, x, y - (white ? 18 : 8), x, y + (white ? 18 : 8), white ? C.muted : C.line, 2);
      if (white) g.text(ctx, ptName(n), x, y + 34, 13, C.muted, "mm", false);
      if (n[0] === "C" && white) g.text(ctx, n, x, y - 30, 14, C.text, "mm");
    }
    const ax = W * 0.95;
    g.line(ctx, ax, H * 0.25, ax, H * 0.92, C.metal, 6);
    glow.line(ax, H * 0.25, ax, H * 0.92, C.violet, 14, 0.5 + this.amp * 0.5);
    const vx = 40, vy = H * 0.3, vh = H * 0.55, fill = vh * this.amp;
    g.rrect(ctx, vx, vy, 26, vh, C.panel, 0.85, 13);
    g.rrect(ctx, vx, vy + vh - fill, 26, fill, C.left, 0.95, 13);
    g.text(ctx, "VOLUME", vx + 13, vy - 18, 14, C.left, "mm");
    g.text(ctx, "mão esq.", vx + 13, vy + vh + 18, 13, C.muted, "mm", false);
    if (this.cur != null) {
      const x = this.midiToX(this.cur), n = midiToName(Math.round(this.cur)), cents = Math.round((this.cur - Math.round(this.cur)) * 100);
      g.circle(ctx, x, y, 14, C.right); glow.circle(x, y, 30, C.right, 0.9);
      g.text(ctx, `${ptName(n)}  ${n}  ${cents >= 0 ? "+" : ""}${cents}¢`, x, y + 70, 22, C.text, "mm");
      for (let i = 1; i < this.trail.length; i++) {
        const [a, b] = [this.trail[i - 1][1], this.trail[i][1]];
        glow.line(a[0], a[1], b[0], b[1], C.right, 10, 1 - (t - this.trail[i][0]) / 0.6);
      }
    }
    for (const [id, [col, s]] of Object.entries(guide)) {
      if (id === "*") continue;
      const x = this.midiToX(noteToMidi(id));
      g.line(ctx, x, y - 40, x, H * 0.95, col, 2);
      g.rrect(ctx, x - 50, y - 40, 100, 80, col, 0.18 + 0.25 * s, 14);
      glow.line(x, y - 40, x, H * 0.95, col, 10, 0.5 * s);
    }
  }
  noteLabel(id) { return `${ptName(id)} (${id})`; }
}

export const INSTRUMENTS = [Bongo, Drums, Piano, Kalimba, Theremin];
export function make(key) { const C_ = INSTRUMENTS.find((c) => c.key === key); return new C_(); }
