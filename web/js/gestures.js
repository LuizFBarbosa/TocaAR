// Detecção de gestos musicais (porte de tocaar/gestures.py).
// Golpe = pico de velocidade descendente seguido de freada brusca; só rearma
// quando a mão sobe de novo. Velocidades em "tamanhos de mão por segundo".

export class StrikeDetector {
  constructor({ vOn = 3.4, vMax = 13.0, rearm = 0.22, decel = 0.45, refractory = 0.08 } = {}) {
    this.cfg = { vOn, vMax, rearm, decel, refractory };
    this.reset();
  }
  reset() { Object.assign(this, { armed: true, inStroke: false, peak: 0, lowest: 0, lastT: -9 }); }
  update(y, v, scale, t) {
    const c = this.cfg;
    if (!this.armed) {
      this.lowest = Math.max(this.lowest, y);
      if (y < this.lowest - c.rearm * scale || (t - this.lastT > 0.3 && Math.abs(v) < 0.8)) this.armed = true;
      return null;
    }
    if (v > c.vOn) { this.inStroke = true; this.peak = Math.max(this.peak, v); return null; }
    if (this.inStroke && v < this.peak * c.decel) {
      const ok = t - this.lastT > c.refractory, peak = this.peak;
      this.inStroke = false; this.peak = 0;
      if (!ok) return null;
      this.armed = false; this.lowest = y; this.lastT = t;
      return Math.min(1, Math.max(0, (peak - c.vOn) / (c.vMax - c.vOn))) * 0.8 + 0.2;
    }
    if (v < 0) { this.inStroke = false; this.peak = 0; }
    return null;
  }
}

// Golpes da mão inteira (bongô, bateria)
export class HandStrikes {
  constructor(cfg) { this.det = { E: new StrikeDetector(cfg), D: new StrikeDetector(cfg) }; }
  update(hands) {
    const out = [];
    for (const [side, d] of Object.entries(this.det)) {
      const h = hands[side];
      if (!h) { d.reset(); continue; }
      if (h.presentFor < 0.15) continue;
      const p = h.points.strike, v = h.vel.strike[1] / Math.max(h.scale, 25);
      const inten = d.update(p[1], v, h.scale, h.t);
      if (inten != null) out.push({ side, pos: [...p], t: h.t, intensity: inten, source: "strike" });
    }
    return out;
  }
}

// Golpes por ponta de dedo (piano, kalimba): velocidade da ponta relativa à
// própria articulação + parte da absoluta → o dedo que abaixa toca a nota.
export class FingerStrikes {
  constructor(fingers = [4, 8, 12, 16, 20], rel = 1.0, abs = 0.45) {
    this.fingers = fingers; this.rel = rel; this.abs = abs; this.det = {};
    for (const s of "ED") for (const f of fingers) this.det[s + f] = new StrikeDetector({ vOn: 2.4, vMax: 9.0, rearm: 0.12 });
  }
  update(hands) {
    const out = [];
    for (const s of "ED") for (const f of this.fingers) {
      const d = this.det[s + f], h = hands[s];
      if (!h) { d.reset(); continue; }
      if (h.presentFor < 0.15) continue;
      const tip = "t" + f, mid = "m" + f;
      const v = (this.rel * (h.vel[tip][1] - h.vel[mid][1]) + this.abs * h.vel[tip][1]) / Math.max(h.scale, 25);
      const inten = d.update(h.points[tip][1], v, h.scale, h.t);
      if (inten != null) out.push({ side: s, pos: [...h.points[tip]], t: h.t, intensity: inten, source: tip });
    }
    return out;
  }
}

// Seleção de botões sem teclado: aponte o indicador e segure.
export class DwellPointer {
  constructor(dwell) { this.dwell = dwell; this.target = null; this.since = 0; this.pos = null; }
  update(hands, t, hitTest) {
    const h = hands.D || hands.E;
    if (!h) { this.target = null; this.pos = null; return [null, 0]; }
    this.pos = h.points.t8;
    const id = hitTest(this.pos);
    if (id !== this.target) { this.target = id; this.since = t; return [null, 0]; }
    if (id == null) return [null, 0];
    const prog = (t - this.since) / this.dwell;
    if (prog >= 1) { this.since = t + 0.6; return [id, 1]; }
    return [null, Math.max(0, prog)];
  }
}
