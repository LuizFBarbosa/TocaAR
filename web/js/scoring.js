// Juiz de ritmo, professor (diagnóstico) e progresso (porte de tocaar/scoring.py).
import { C, WINDOWS, MISS_AFTER_MS, HAND_NAME, SAVE_KEY, DEFAULT_LATENCY_MS } from "./config.js";
import { noteToMidi } from "./audio.js";

export const ORDER = [...WINDOWS.map((w) => w[0]), "FALHA"];
const PTS = Object.fromEntries([...WINDOWS.map((w) => [w[0], w[2]]), ["FALHA", 0]]);
export const GRADE_COLOR = { PERFEITO: C.gold, "ÓTIMO": C.good, BOM: C.ok, FALHA: C.bad, "ZONA ERRADA": C.bad, "FORA DO TEMPO": C.muted };

export class Judge {
  constructor(notes, zoneLabel = (z) => z) {
    this.notes = notes; this.zoneLabel = zoneLabel;
    this.counts = Object.fromEntries(ORDER.map((g) => [g, 0]));
    Object.assign(this, { offsets: [], handErrors: 0, zoneErrors: 0, extra: 0, accentTotal: 0, accentWeak: 0, combo: 0, maxCombo: 0, score: 0 });
  }
  onStrike(zone, side, tMs, inten) {
    const cand = this.notes.filter((n) => !n.judged && Math.abs(n.tMs - tMs) <= MISS_AFTER_MS);
    if (!cand.length) { this.extra++; return { grade: "FORA DO TEMPO", hint: "Espere o anel fechar sobre a zona." }; }
    const match = cand.filter((n) => n.zone === "*" || n.zone === zone);
    const nearest = (arr) => arr.reduce((a, b) => (Math.abs(b.tMs - tMs) < Math.abs(a.tMs - tMs) ? b : a));
    if (!match.length) {
      this.zoneErrors++; this.combo = 0;
      const tg = nearest(cand);
      return { grade: "ZONA ERRADA", hint: `Era ${this.zoneLabel(tg.zone)}.`, note: tg };
    }
    const n = nearest(match), dt = tMs - n.tMs;
    let grade = "BOM";
    for (const [g, w] of WINDOWS) if (Math.abs(dt) <= w) { grade = g; break; }
    let hint = "";
    if (n.hand !== "*" && side !== n.hand) {
      this.handErrors++; grade = ORDER[Math.min(ORDER.indexOf(grade) + 1, 2)]; hint = `Use a mão ${HAND_NAME[n.hand]}!`;
    }
    if (n.accent) { this.accentTotal++; if (inten < 0.5) { this.accentWeak++; hint ||= "Acento: bata mais forte!"; } }
    if (!hint && grade !== "PERFEITO") hint = `${Math.abs(Math.round(dt))} ms ${dt < 0 ? "adiantado" : "atrasado"}`;
    this._apply(n, grade); this.offsets.push(dt);
    return { grade, dt, hint, note: n };
  }
  onPitch(nowMs, midi, amp, dtMs) {
    for (const n of this.notes) {
      if (n.judged || nowMs < n.tMs || nowMs > n.tMs + n.durMs) continue;
      if (midi == null || amp < 0.12) return null;
      const cents = (midi - noteToMidi(n.zone)) * 100;
      if (Math.abs(cents) <= 50) n.perfectMs += dtMs;
      if (Math.abs(cents) <= 100) n.goodMs += dtMs;
      return cents;
    }
    return null;
  }
  update(nowMs, pitch = false) {
    const out = [];
    for (const n of this.notes) {
      if (n.judged) continue;
      if (pitch && nowMs > n.tMs + n.durMs) {
        const q = (n.perfectMs + 0.5 * (n.goodMs - n.perfectMs)) / Math.max(n.durMs, 1);
        const grade = q >= 0.7 ? "PERFEITO" : q >= 0.5 ? "ÓTIMO" : q >= 0.25 ? "BOM" : "FALHA";
        grade === "FALHA" ? this._miss(n) : this._apply(n, grade);
        out.push({ grade, note: n, hint: `${Math.round(q * 100)}% do tempo afinado` });
      } else if (!pitch && nowMs > n.tMs + MISS_AFTER_MS) {
        this._miss(n); out.push({ grade: "FALHA", note: n, hint: `Faltou: ${this.zoneLabel(n.zone)}` });
      }
    }
    return out;
  }
  _apply(n, g) {
    n.judged = true; n.grade = g; this.counts[g]++; this.combo++;
    this.maxCombo = Math.max(this.maxCombo, this.combo);
    this.score += PTS[g] * (1 + Math.min(Math.floor(this.combo / 8), 3));
  }
  _miss(n) { n.judged = true; n.grade = "FALHA"; this.counts.FALHA++; this.combo = 0; }
  get judged() { return Object.values(this.counts).reduce((a, b) => a + b, 0); }
  get accuracy() {
    const n = this.judged; if (!n) return 0;
    const pts = Object.entries(this.counts).reduce((a, [g, c]) => a + PTS[g] * c, 0);
    return pts / (n * 300) - Math.min(this.extra * 0.01, 0.1);
  }
  get stars() { const a = this.accuracy; return a >= 0.9 ? 3 : a >= 0.75 ? 2 : a >= 0.55 ? 1 : 0; }
  diagnosis() {
    const tips = [], o = this.offsets;
    if (o.length >= 4) {
      const mean = o.reduce((a, b) => a + b, 0) / o.length;
      const sd = Math.sqrt(o.reduce((a, b) => a + (b - mean) ** 2, 0) / o.length);
      if (mean > 35) tips.push(`Você tende a ATRASAR ~${Math.round(mean)} ms. Antecipe levemente o golpe.`);
      else if (mean < -35) tips.push(`Você tende a ADIANTAR ~${Math.round(-mean)} ms. Espere o anel fechar.`);
      else tips.push(`Tempo bem centrado (média ${mean >= 0 ? "+" : ""}${Math.round(mean)} ms). Ótimo!`);
      if (sd > 70) tips.push(`Regularidade: variação de ±${Math.round(sd)} ms. Conte em voz alta ou use o metrônomo.`);
    }
    if (this.handErrors) tips.push(`${this.handErrors} golpe(s) com a mão trocada. Siga as cores: ciano = esquerda, magenta = direita.`);
    if (this.zoneErrors) tips.push(`${this.zoneErrors} golpe(s) na zona errada. Olhe a zona acesa antes de bater.`);
    if (this.accentTotal && this.accentWeak / this.accentTotal > 0.3) tips.push("Acentos fracos: nos tempos marcados bata mais rápido (velocidade = volume).");
    if (this.extra > 3) tips.push(`${this.extra} batidas extras fora do tempo. Relaxe a mão entre os golpes.`);
    if (this.counts.FALHA > this.judged * 0.3) tips.push("Muitas notas perdidas: tente a Aula de novo com calma antes do Jogo.");
    return tips.length ? tips : ["Execução limpa. Avance para o próximo exercício!"];
  }
}

export class Progress {
  constructor() {
    this.data = { lessons: {}, gameBest: {}, latencyMs: DEFAULT_LATENCY_MS };
    try { Object.assign(this.data, JSON.parse(localStorage.getItem(SAVE_KEY) || "{}")); } catch (_) {}
  }
  save() { try { localStorage.setItem(SAVE_KEY, JSON.stringify(this.data)); } catch (_) {} }
  lesson(id) { return this.data.lessons[id] || { stars: 0, best: 0, plays: 0 }; }
  record(id, acc, stars) {
    const c = this.lesson(id);
    this.data.lessons[id] = { stars: Math.max(c.stars, stars), best: Math.max(c.best, acc), plays: c.plays + 1 };
    this.save();
  }
  unlocked(lessons, i) { return i === 0 || this.lesson(lessons[i - 1].id).stars >= 1; }
  get latencyMs() { return this.data.latencyMs; }
  setLatency(ms) { this.data.latencyMs = Math.round(ms); this.save(); }
  gameBest(k) { return this.data.gameBest[k] || 0; }
  setGameBest(k, s) { if (s > this.gameBest(k)) { this.data.gameBest[k] = s; this.save(); return true; } return false; }
  reset() { this.data.lessons = {}; this.data.gameBest = {}; this.save(); }
}
