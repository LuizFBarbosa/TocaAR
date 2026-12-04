// Primitivas gráficas em Canvas 2D: texto, formas translúcidas, brilho neon,
// partículas e ondas (porte de tocaar/gfx.py).
import { W, H, FONT } from "./config.js";

export function hexA(hex, a = 1) {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`;
}
export function mix(a, b, t) {
  const p = (h) => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];
  const x = p(a), y = p(b);
  return "#" + x.map((v, i) => Math.round(v + (y[i] - v) * t).toString(16).padStart(2, "0")).join("");
}

export function text(ctx, s, x, y, size = 24, color = "#fff", anchor = "lt", bold = true, alpha = 1) {
  if (s === "" || s == null) return [0, 0];
  ctx.save();
  ctx.globalAlpha *= alpha;
  ctx.font = `${bold ? 700 : 500} ${size}px ${FONT}`;
  ctx.fillStyle = color;
  ctx.textAlign = { l: "left", m: "center", r: "right" }[anchor[0]];
  ctx.textBaseline = { t: "top", m: "middle", b: "bottom" }[anchor[1]];
  ctx.fillText(String(s), x, y);
  const w = ctx.measureText(String(s)).width;
  ctx.restore();
  return [w, size];
}
export function textW(ctx, s, size, bold = true) {
  ctx.save();
  ctx.font = `${bold ? 700 : 500} ${size}px ${FONT}`;
  const w = ctx.measureText(s).width;
  ctx.restore();
  return w;
}
export function wrap(ctx, s, size, maxW, bold = false) {
  const words = s.split(/\s+/), lines = [];
  let cur = "";
  for (const w of words) {
    const t = (cur + " " + w).trim();
    if (textW(ctx, t, size, bold) > maxW && cur) { lines.push(cur); cur = w; } else cur = t;
  }
  if (cur) lines.push(cur);
  return lines;
}

function rrPath(ctx, x, y, w, h, r) {
  r = Math.max(0, Math.min(r, w / 2, h / 2));
  ctx.beginPath();
  ctx.roundRect ? ctx.roundRect(x, y, w, h, r) : ctx.rect(x, y, w, h);
}
export function rrect(ctx, x, y, w, h, color, alpha = 1, r = 14, stroke = 0) {
  if (w <= 0 || h <= 0) return;
  ctx.save();
  ctx.globalAlpha *= alpha;
  rrPath(ctx, x, y, w, h, r);
  if (stroke) { ctx.lineWidth = stroke; ctx.strokeStyle = color; ctx.stroke(); }
  else { ctx.fillStyle = color; ctx.fill(); }
  ctx.restore();
}
export function circle(ctx, x, y, r, color, alpha = 1, stroke = 0) {
  ellipse(ctx, x, y, r, r, color, alpha, stroke);
}
export function ellipse(ctx, x, y, rx, ry, color, alpha = 1, stroke = 0) {
  if (rx <= 0 || ry <= 0) return;
  ctx.save();
  ctx.globalAlpha *= alpha;
  ctx.beginPath();
  ctx.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2);
  if (stroke) { ctx.lineWidth = stroke; ctx.strokeStyle = color; ctx.stroke(); }
  else { ctx.fillStyle = color; ctx.fill(); }
  ctx.restore();
}
export function line(ctx, x0, y0, x1, y1, color, width = 2, alpha = 1) {
  ctx.save();
  ctx.globalAlpha *= alpha;
  ctx.strokeStyle = color; ctx.lineWidth = width; ctx.lineCap = "round";
  ctx.beginPath(); ctx.moveTo(x0, y0); ctx.lineTo(x1, y1); ctx.stroke();
  ctx.restore();
}
export function arc(ctx, x, y, r, frac, color, width = 6) {
  if (frac <= 0) return;
  ctx.save();
  ctx.strokeStyle = color; ctx.lineWidth = width; ctx.lineCap = "round";
  ctx.beginPath(); ctx.arc(x, y, r, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * Math.min(frac, 1)); ctx.stroke();
  ctx.restore();
}
export function star(ctx, x, y, r, color, filled = true) {
  ctx.save();
  ctx.beginPath();
  for (let i = 0; i < 10; i++) {
    const a = -Math.PI / 2 + (i * Math.PI) / 5, rr = i % 2 ? r * 0.45 : r;
    ctx.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr);
  }
  ctx.closePath();
  if (filled) { ctx.fillStyle = color; ctx.fill(); } else { ctx.strokeStyle = color; ctx.lineWidth = 2; ctx.stroke(); }
  ctx.restore();
}

// Brilho neon: desenhado em 1/4 da resolução, borrado e somado (modo "lighter").
export class Glow {
  constructor() {
    this.F = 4;
    this.c = document.createElement("canvas");
    this.c.width = W / this.F; this.c.height = H / this.F;
    this.g = this.c.getContext("2d");
    this.dirty = false;
  }
  _s(fn) { const g = this.g; g.save(); g.scale(1 / this.F, 1 / this.F); fn(g); g.restore(); this.dirty = true; }
  circle(x, y, r, color, alpha = 1, stroke = 0) {
    this._s((g) => { g.globalAlpha = alpha; g.beginPath(); g.arc(x, y, Math.max(1, r), 0, 7);
      if (stroke) { g.lineWidth = stroke; g.strokeStyle = color; g.stroke(); } else { g.fillStyle = color; g.fill(); } });
  }
  line(x0, y0, x1, y1, color, width = 4, alpha = 1) {
    this._s((g) => { g.globalAlpha = alpha; g.strokeStyle = color; g.lineWidth = width; g.lineCap = "round";
      g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke(); });
  }
  rect(x, y, w, h, color, alpha = 1) {
    this._s((g) => { g.globalAlpha = alpha; g.fillStyle = color; g.fillRect(x, y, w, h); });
  }
  apply(ctx, strength = 0.75) {
    if (!this.dirty) return;
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    ctx.globalAlpha = strength;
    ctx.filter = "blur(16px)";
    ctx.drawImage(this.c, 0, 0, W, H);
    ctx.restore();
    this.g.clearRect(0, 0, this.c.width, this.c.height);
    this.dirty = false;
  }
}

export class Particles {
  constructor() { this.p = []; }
  burst(x, y, color, n = 18, speed = 380, size = 5) {
    for (let i = 0; i < n; i++) {
      const a = Math.random() * Math.PI * 2, s = (0.3 + Math.random() * 0.7) * speed, life = 0.35 + Math.random() * 0.45;
      this.p.push({ x, y, vx: Math.cos(a) * s, vy: Math.sin(a) * s - 120, life, max: life, color, size: (0.6 + Math.random() * 0.6) * size });
    }
  }
  draw(ctx, glow, dt) {
    this.p = this.p.filter((q) => (q.life -= dt) > 0);
    for (const q of this.p) {
      q.x += q.vx * dt; q.y += q.vy * dt; q.vy += 520 * dt; q.vx *= 0.98;
      const k = q.life / q.max, r = Math.max(1, q.size * k);
      circle(ctx, q.x, q.y, r, q.color);
      if (r > 3) glow.circle(q.x, q.y, r * 2.5, q.color, 0.6 * k);
    }
  }
}

export class Ripples {
  constructor() { this.r = []; }
  add(x, y, r0, color, squash = 1, life = 0.45) { this.r.push({ x, y, r0, color, squash, life, max: life }); }
  draw(ctx, dt) {
    this.r = this.r.filter((q) => (q.life -= dt) > 0);
    for (const q of this.r) {
      const k = 1 - q.life / q.max, r = q.r0 * (1 + 0.7 * k);
      ellipse(ctx, q.x, q.y, r, r * q.squash, q.color, 0.9 * (1 - k), 3);
    }
  }
}
