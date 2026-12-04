// Motor de áudio com Web Audio API (porte de tocaar/audio.py).
// Timbres sintetizados em Float32Array (sem arquivos de som); metrônomo
// agendado no relógio do áudio (preciso); teremim = oscilador contínuo.
const NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
const PT = { C: "Dó", D: "Ré", E: "Mi", F: "Fá", G: "Sol", A: "Lá", B: "Si" };
export const noteToMidi = (n) => NAMES.indexOf(n.slice(0, -1)) + 12 * (parseInt(n.slice(-1)) + 1);
export const midiToName = (m) => `${NAMES[m % 12]}${Math.floor(m / 12) - 1}`;
export const midiToHz = (m) => 440 * 2 ** ((m - 69) / 12);
export const ptName = (n) => PT[n[0]] + (n.includes("#") ? "#" : "");

let seed = 7;
const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647) * 2 - 1;

export class Audio {
  constructor() {
    this.ctx = new (window.AudioContext || window.webkitAudioContext)({ latencyHint: "interactive" });
    this.SR = this.ctx.sampleRate;
    this.master = this.ctx.createGain();
    this.master.gain.value = 0.8;
    const comp = this.ctx.createDynamicsCompressor();   // evita estouro (como o tanh do Python)
    comp.threshold.value = -6; comp.ratio.value = 8;
    this.master.connect(comp).connect(this.ctx.destination);
    this.bank = {};
    this.gen = this._generators();
    this._theremin();
  }
  resume() { return this.ctx.resume(); }
  get now() { return this.ctx.currentTime; }

  // ------------------------------------------------------------ síntese
  _arr(dur) { return new Float32Array(Math.floor(this.SR * dur)); }
  _env(t, a, d) { return Math.min(1, t / a) * Math.exp(-t / d); }
  _norm(x, peak = 0.9) {
    let m = 0; for (const v of x) m = Math.max(m, Math.abs(v));
    const k = peak / (m || 1); for (let i = 0; i < x.length; i++) x[i] *= k; return x;
  }
  _drum(f0, f1, dur, decay, k = 40, noise = 0.15, nd = 0.03, bright = false) {
    const x = this._arr(dur), SR = this.SR; let ph = 0, ph2 = 0, prev = 0, lp = 0;
    for (let i = 0; i < x.length; i++) {
      const t = i / SR, f = f1 + (f0 - f1) * Math.exp(-t * k);
      ph += (2 * Math.PI * f) / SR; ph2 += (2 * Math.PI * f * 1.58) / SR;
      let v = Math.sin(ph) * this._env(t, 0.001, decay) + 0.35 * Math.sin(ph2) * this._env(t, 0.001, decay * 0.5);
      const n = rnd(); const nn = bright ? n - prev : (lp = lp * 0.6 + n * 0.4); prev = n;
      x[i] = v + noise * nn * this._env(t, 0.0005, nd);
    }
    return this._norm(x);
  }
  _kick() {
    const x = this._arr(0.55), SR = this.SR; let ph = 0;
    for (let i = 0; i < x.length; i++) {
      const t = i / SR, f = 42 + 118 * Math.exp(-t * 28); ph += (2 * Math.PI * f) / SR;
      x[i] = Math.tanh(1.6 * (Math.sin(ph) * this._env(t, 0.001, 0.32) + 0.5 * rnd() * this._env(t, 0.0003, 0.006)));
    }
    return this._norm(x);
  }
  _snare() {
    const x = this._arr(0.4), SR = this.SR; let ph = 0, prev = 0;
    for (let i = 0; i < x.length; i++) {
      const t = i / SR, f = 180 + 60 * Math.exp(-t * 30); ph += (2 * Math.PI * f) / SR;
      const n = rnd(); x[i] = 0.55 * Math.sin(ph) * this._env(t, 0.001, 0.08) + 0.9 * (n - prev) * this._env(t, 0.001, 0.13); prev = n;
    }
    return this._norm(x);
  }
  _hihat(open) {
    const x = this._arr(open ? 0.45 : 0.12), SR = this.SR; let p1 = 0, p2 = 0;
    const fs = [205.3, 304.4, 369.6, 522.7, 540, 800];
    for (let i = 0; i < x.length; i++) {
      const t = i / SR; let m = 0; for (const f of fs) m += Math.sign(Math.sin(2 * Math.PI * f * t));
      const v = (0.5 * m) / 6 + rnd(); const h1 = v - p1; p1 = v; const h2 = h1 - p2; p2 = h1;
      x[i] = h2 * this._env(t, 0.0005, open ? 0.16 : 0.035);
    }
    return this._norm(x, 0.6);
  }
  _crash() {
    const x = this._arr(1.8), SR = this.SR, fs = [431, 587, 745, 893, 1143, 1452, 1873, 2311]; let prev = 0;
    for (let i = 0; i < x.length; i++) {
      const t = i / SR; let m = 0; for (const f of fs) m += Math.sin(2 * Math.PI * f * t + f);
      const n = rnd(); x[i] = ((n - prev) * 0.8 + (0.25 * m) / 8) * this._env(t, 0.002, 0.55); prev = n;
    }
    return this._norm(x, 0.7);
  }
  _piano(m) {
    const f = midiToHz(m), x = this._arr(2.2), SR = this.SR, B = 0.0004, parts = [];
    for (let n = 1; n < 10; n++) {
      const fn = f * n * Math.sqrt(1 + B * n * n); if (fn > SR / 2.2) break;
      parts.push([fn, 1 / n ** 1.15, (1.2 + 0.9 * n) * (f / 260) ** 0.4]);
    }
    for (let i = 0; i < x.length; i++) {
      const t = i / SR; let v = 0;
      for (const [fn, a, d] of parts) v += a * Math.sin(2 * Math.PI * fn * t) * Math.exp(-t * d);
      x[i] = (v + 0.04 * rnd() * this._env(t, 0.0005, 0.01)) * this._env(t, 0.004, 3.0);
    }
    return this._norm(x, 0.75);
  }
  _kalimba(m) {
    const f = midiToHz(m), x = this._arr(2.4), SR = this.SR;
    for (let i = 0; i < x.length; i++) {
      const t = i / SR, w = 2 * Math.PI * f * t;
      x[i] = (Math.sin(w) * Math.exp(-t * 1.4) + 0.3 * Math.sin(w * 5.4) * Math.exp(-t * 14) +
        0.12 * Math.sin(w * 11.2) * Math.exp(-t * 30) + 0.15 * Math.sin(w * 2) * Math.exp(-t * 4)) * this._env(t, 0.0015, 9);
    }
    return this._norm(x, 0.75);
  }
  _click(f) {
    const x = this._arr(0.05);
    for (let i = 0; i < x.length; i++) { const t = i / this.SR; x[i] = Math.sin(2 * Math.PI * f * t) * this._env(t, 0.0003, 0.008); }
    return this._norm(x, 0.5);
  }
  _chime(notes, step) {
    const x = this._arr(step * notes.length + 0.6);
    notes.forEach((m, j) => { const k = this._kalimba(m), s = Math.floor(j * step * this.SR);
      for (let i = 0; i < Math.min(k.length, this.SR * 0.6) && s + i < x.length; i++) x[s + i] += k[i] * 0.6; });
    return this._norm(x, 0.6);
  }
  _generators() {
    const g = {
      bongo_macho: () => this._drum(470, 400, 0.35, 0.09, 60, 0.35, 0.012, true),
      bongo_hembra: () => this._drum(300, 250, 0.45, 0.14, 45, 0.25, 0.015, true),
      kick: () => this._kick(), snare: () => this._snare(), hihat: () => this._hihat(false),
      tom1: () => this._drum(200, 150, 0.6, 0.22, 22, 0.1), tom2: () => this._drum(140, 100, 0.7, 0.28, 18, 0.1),
      crash: () => this._crash(), click_hi: () => this._click(1800), click_lo: () => this._click(1100),
      ui_hover: () => this._norm(this._click(1800).slice(0, 600), 0.25),
      ui_select: () => this._chime([72, 79], 0.07), ui_win: () => this._chime([72, 76, 79, 84], 0.09),
      ui_miss: () => this._norm(this._drum(120, 80, 0.2, 0.06, 10, 0), 0.3),
    };
    for (let m = noteToMidi("C4"); m <= noteToMidi("C6"); m++) {
      g["piano_" + midiToName(m)] = () => this._piano(m);
      g["kalimba_" + midiToName(m)] = () => this._kalimba(m);
    }
    return g;
  }
  _buffer(name) {
    if (this.bank[name]) return this.bank[name];
    const make = this.gen[name]; if (!make) return null;
    const data = make(), buf = this.ctx.createBuffer(1, data.length, this.SR);
    buf.copyToChannel(data, 0);
    return (this.bank[name] = buf);
  }
  // gera os sons em fatias, sem travar a tela
  async prewarm(onProgress = () => {}) {
    const names = Object.keys(this.gen).filter((n) => !n.startsWith("kalimba_") || this._inKalimba(n));
    for (let i = 0; i < names.length; i++) {
      this._buffer(names[i]);
      if (i % 3 === 0) { onProgress(i / names.length); await new Promise((r) => setTimeout(r, 0)); }
    }
    onProgress(1);
  }
  _inKalimba(n) { const m = noteToMidi(n.split("_")[1]); return m <= noteToMidi("F5"); }

  play(name, gain = 1, when = 0) {
    const buf = this._buffer(name); if (!buf) return;
    const src = this.ctx.createBufferSource(), g = this.ctx.createGain();
    src.buffer = buf; g.gain.value = gain;
    src.connect(g).connect(this.master);
    src.start(when || 0);
  }

  // ------------------------------------------------------------ teremim
  _theremin() {
    const c = this.ctx;
    this.th = c.createOscillator();
    this.th.setPeriodicWave(c.createPeriodicWave(new Float32Array([0, 0, 0, 0]), new Float32Array([0, 1, 0.18, 0.08])));
    this.thGain = c.createGain(); this.thGain.gain.value = 0;
    const lfo = c.createOscillator(), depth = c.createGain();
    lfo.frequency.value = 5.5; depth.gain.value = 10;      // vibrato de ±10 cents
    lfo.connect(depth).connect(this.th.detune);
    this.th.connect(this.thGain).connect(this.master);
    this.th.start(); lfo.start();
  }
  theremin(on, freq = 0, amp = 0) {
    const t = this.ctx.currentTime;
    if (on) this.th.frequency.setTargetAtTime(freq, t, 0.025);
    this.thGain.gain.setTargetAtTime(on ? amp * 0.35 : 0, t, 0.04);
  }
}
