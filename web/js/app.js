// Laço principal: webcam → MediaPipe → gestos/ritmo → som + interface (porte de tocaar/app.py).
import { W, H, C, HAND_COLOR, DWELL_S, FONT } from "./config.js";
import * as g from "./gfx.js";
import { Audio } from "./audio.js";
import { Camera, HandTracker, CONNECTIONS, TIPS } from "./tracking.js";
import { DwellPointer } from "./gestures.js";
import { MenuScene, PlayScene } from "./scenes.js";
import { Progress } from "./scoring.js";

// Traduz o erro da câmera em uma instrução clara para o usuário.
function cameraError(e) {
  const tips = {
    NotAllowedError: "Permissão da câmera negada. Clique no ícone de câmera (ou de cadeado) na barra de endereço, escolha Permitir e recarregue a página. No Windows, confira também Configurações > Privacidade > Câmera > permitir que aplicativos da área de trabalho acessem a câmera.",
    NotReadableError: "A câmera está em uso por outro programa (app Python do TocaAR, Teams, Zoom, Câmera do Windows...). Feche-o e tente de novo.",
    NotFoundError: "Nenhuma câmera encontrada. Confira o cabo USB e tente de novo.",
    OverconstrainedError: "A câmera não aceitou a configuração pedida.",
    AbortError: "A câmera não iniciou (o Windows abortou o acesso). Desconecte e reconecte a câmera.",
    InsecureContext: e.message,
  };
  const msg = tips[e.name] || `Erro ao abrir a câmera: ${e.name || ""} ${e.message || e}`;
  const err = new Error(msg); err.name = e.name; return err;
}

export class App {
  constructor(canvas, { autoplay = false } = {}) {
    this.canvas = canvas; this.ctx = canvas.getContext("2d");
    canvas.width = W; canvas.height = H;
    this.autoplay = autoplay;
    this.progress = new Progress();
    this.glow = new g.Glow(); this.particles = new g.Particles(); this.ripples = new g.Ripples();
    this.pointer = new DwellPointer(DWELL_S);
    this.dwellTarget = null; this.dwellProgress = 0;
    this.hands = {}; this.hasHands = false; this.freshHands = false;
    this.camera = null; this.tracker = null; this.hasCamera = false;
    this.now = performance.now() / 1000;
    this.fps = 0; this.detMs = 0; this._lastVideoTime = -1;
    this.toastMsg = ""; this.toastT = -9;
    this.mask = document.createElement("canvas"); this.mask.width = W; this.mask.height = H;
    this.mctx = this.mask.getContext("2d");
  }

  async init({ useCamera, onStatus }) {
    this.audio = new Audio();
    this.audio.resume().catch(() => {});   // sem gesto do usuário o áudio fica suspenso até o 1º clique
    onStatus("Gerando os sons dos instrumentos…");
    await this.audio.prewarm((p) => onStatus(`Gerando os sons dos instrumentos… ${Math.round(p * 100)}%`));
    await document.fonts.load(`700 24px ${FONT}`).catch(() => {});
    if (useCamera) {
      onStatus("Pedindo acesso à câmera… (clique em Permitir no aviso do navegador)");
      this.camera = new Camera();
      try { await this.camera.start(); }
      catch (e) { this.camera = null; throw cameraError(e); }
      this.tracker = new HandTracker();
      try { await this.tracker.init(onStatus); }
      catch (e) { const err = new Error("A câmera ligou, mas o detector de mãos (MediaPipe) não carregou: " + (e.message || e) + ". Verifique a internet ou um bloqueador de conteúdo."); throw err; }
      this.hasCamera = true;
    }
    this.stack = [new MenuScene(this)];
    this._bindInput();
    requestAnimationFrame((ts) => this._frame(ts));
  }

  get scene() { return this.stack[this.stack.length - 1]; }
  push(s) { this.stack.push(s); }
  pop() { if (this.stack.length > 1) this.stack.pop(); }
  replace(s) { this.stack[this.stack.length - 1] = s; }
  toast(msg) { this.toastMsg = msg; this.toastT = performance.now() / 1000; }

  // ------------------------------------------------------------ entrada
  _toCanvas(e) {
    const r = this.canvas.getBoundingClientRect();
    return [((e.clientX - r.left) / r.width) * W, ((e.clientY - r.top) / r.height) * H];
  }
  _bindInput() {
    window.addEventListener("keydown", (e) => {
      if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", " "].includes(e.key)) e.preventDefault();
      if (e.repeat) return;
      if (e.key.toLowerCase() === "i" && this.tracker) {
        this.tracker.swap = !this.tracker.swap;
        this.toast(this.tracker.swap ? "Mãos invertidas" : "Mãos normais");
        return;
      }
      this.scene.onKey(e.key);
    });
    this.canvas.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      this.audio.resume();
      const p = this._toCanvas(e), s = this.scene;
      if (s instanceof PlayScene) s.onPointer(p);
      else { const id = s.hitButton(p); if (id) s.onClick(id); }
    });
  }

  // ------------------------------------------------------------ desenho da câmera
  _stage(ctx) {
    if (this.camera) {
      ctx.save(); ctx.filter = "saturate(0.45) brightness(0.62) contrast(1.05)";
      this.camera.draw(ctx); ctx.restore();
      ctx.save(); ctx.globalCompositeOperation = "multiply"; ctx.fillStyle = "#A890C0"; ctx.fillRect(0, 0, W, H); ctx.restore();
    } else {
      const gr = ctx.createLinearGradient(0, 0, 0, H); gr.addColorStop(0, "#16102A"); gr.addColorStop(1, "#0B0A0E");
      ctx.fillStyle = gr; ctx.fillRect(0, 0, W, H);
    }
    const v = ctx.createRadialGradient(W / 2, H / 2, H * 0.3, W / 2, H / 2, W * 0.75);
    v.addColorStop(0, "rgba(11,10,26,0)"); v.addColorStop(1, "rgba(11,10,26,0.8)");
    ctx.fillStyle = v; ctx.fillRect(0, 0, W, H);
  }
  // recoloca as mãos reais por cima do instrumento (efeito de realidade aumentada)
  _handsOver(ctx) {
    const hs = Object.values(this.hands); if (!hs.length || !this.camera) return;
    const m = this.mctx;
    m.clearRect(0, 0, W, H);
    m.save(); m.filter = "blur(4px)"; m.fillStyle = "#fff"; m.strokeStyle = "#fff"; m.lineCap = "round"; m.lineJoin = "round";
    for (const h of hs) {
      const p = h.lm;
      m.beginPath(); for (const i of [0, 1, 2, 5, 9, 13, 17]) m.lineTo(p[i][0], p[i][1]); m.closePath(); m.fill();
      m.lineWidth = Math.max(6, h.scale * 0.32);
      for (const [a, b] of CONNECTIONS) { m.beginPath(); m.moveTo(p[a][0], p[a][1]); m.lineTo(p[b][0], p[b][1]); m.stroke(); }
    }
    m.restore();
    m.save(); m.globalCompositeOperation = "source-in"; m.filter = "brightness(1.08)"; this.camera.draw(m); m.restore();
    ctx.save(); ctx.globalAlpha = 0.92; ctx.drawImage(this.mask, 0, 0); ctx.restore();
  }
  _skeleton(ctx, light = false) {
    for (const [side, h] of Object.entries(this.hands)) {
      const col = HAND_COLOR[side], p = h.lm;
      for (const [a, b] of CONNECTIONS) g.line(ctx, p[a][0], p[a][1], p[b][0], p[b][1], col, light ? 1 : 2, light ? 1 : 0.8);
      if (light) continue;
      for (const i of TIPS) { g.circle(ctx, p[i][0], p[i][1], 6, col); this.glow.circle(p[i][0], p[i][1], 16, col, 0.6); }
      g.circle(ctx, h.points.strike[0], h.points.strike[1], 9, col, 0.9, 2);
      g.text(ctx, side, p[0][0], p[0][1] + 22, 18, col, "mm");
    }
  }

  // ------------------------------------------------------------ quadro
  _frame() {
    const t = performance.now() / 1000, dt = Math.max(1e-3, Math.min(0.1, t - this.now));
    this.now = t;
    this.freshHands = false;
    if (this.tracker && this.camera.video.readyState >= 2 && this.camera.video.currentTime !== this._lastVideoTime) {
      this._lastVideoTime = this.camera.video.currentTime;
      const t0 = performance.now();
      this.hands = this.tracker.process(this.camera, t);
      this.detMs = 0.9 * this.detMs + 0.1 * (performance.now() - t0);
      this.freshHands = true;
    }
    this.hasHands = Object.keys(this.hands).length > 0;
    const ctx = this.ctx, play = this.scene instanceof PlayScene;
    this._stage(ctx);

    if (!play && this.scene.buttons.length) {
      const [clicked, prog] = this.pointer.update(this.hands, t, (p) => this.scene.hitButton(p));
      if (this.pointer.target !== this.dwellTarget && this.pointer.target) this.audio.play("ui_hover", 0.6);
      this.dwellTarget = this.pointer.target; this.dwellProgress = prog;
      if (clicked) this.scene.onClick(clicked);
    } else { this.dwellTarget = null; this.dwellProgress = 0; }

    this.scene.update(t, dt, this.hands);
    const scene = this.scene, isPlay = scene instanceof PlayScene;
    scene.drawWorld(ctx, this.glow, t);
    if (isPlay) { this._handsOver(ctx); this._skeleton(ctx); }
    this.ripples.draw(ctx, dt);
    this.particles.draw(ctx, this.glow, dt);
    this.glow.apply(ctx);
    scene.drawHud(ctx, t);
    this.glow.apply(ctx);
    if (!isPlay) this._skeleton(ctx, true);
    if (this.pointer.pos && !isPlay) {
      const [x, y] = this.pointer.pos;
      g.circle(ctx, x, y, 16, C.text, 0.9, 2); g.arc(ctx, x, y, 24, this.dwellProgress, C.good, 5);
    }
    if (t - this.toastT < 2.2) {
      const w = g.textW(ctx, this.toastMsg, 18) + 40;
      g.rrect(ctx, W / 2 - w / 2, H - 70, w, 40, C.panel2, 0.95, 20);
      g.text(ctx, this.toastMsg, W / 2, H - 50, 18, C.text, "mm");
    }
    this.fps = 0.9 * this.fps + 0.1 / dt;
    g.text(ctx, `${Math.round(this.fps)} fps${this.tracker ? ` · mãos ${this.detMs.toFixed(0)} ms (${this.tracker.delegate})` : ""}`, 12, H - 8, 12, C.line, "lb", false);
    requestAnimationFrame(() => this._frame());
  }
}
