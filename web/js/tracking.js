// Webcam + MediaPipe Hand Landmarker (21 pontos por mão) + filtro One Euro.
// Porte de tocaar/tracking.py. O vídeo é exibido espelhado (como um espelho);
// o detector recebe o vídeo original, então "Left/Right" já é a mão real do usuário.
import { W, H, MP_BASE, MODEL_LOCAL, MODEL_REMOTE } from "./config.js";
import { IS_MOBILE } from "./device.js";

export const TIPS = [4, 8, 12, 16, 20];
const PALM = [0, 5, 9, 13, 17];
export const CONNECTIONS = [[0, 1], [1, 2], [2, 3], [3, 4], [0, 5], [5, 6], [6, 7], [7, 8], [5, 9], [9, 10], [10, 11],
  [11, 12], [9, 13], [13, 14], [14, 15], [15, 16], [13, 17], [17, 18], [18, 19], [19, 20], [0, 17]];

// Filtro One Euro (Casiez et al., 2012): tira o tremor parado sem atrasar golpes rápidos.
class OneEuro {
  constructor(minCutoff = 1.2, beta = 0.02, dCutoff = 1.0) {
    Object.assign(this, { minCutoff, beta, dCutoff, x: null, dx: [0, 0] });
  }
  static a(cut, dt) { const tau = 1 / (2 * Math.PI * cut); return 1 / (1 + tau / dt); }
  step(x, dt) {
    if (!this.x || dt <= 0) { this.x = [...x]; this.dx = [0, 0]; return this.x; }
    const ad = OneEuro.a(this.dCutoff, dt);
    this.dx = this.dx.map((d, i) => ad * ((x[i] - this.x[i]) / dt) + (1 - ad) * d);
    const cut = this.minCutoff + this.beta * Math.hypot(...this.dx);
    const a = OneEuro.a(cut, dt);
    this.x = this.x.map((v, i) => a * x[i] + (1 - a) * v);
    return this.x;
  }
}

class Track {
  constructor() { this.filters = {}; this.prev = {}; this.lastT = null; this.firstT = null; }
}

export class Camera {
  constructor() { this.video = document.createElement("video"); this.video.playsInline = true; this.video.muted = true; }
  async start() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      const e = new Error("Este endereço não pode usar a câmera. Abra por http://localhost:8765 ou https://");
      e.name = "InsecureContext"; throw e;
    }
    let stream;
    try {
      const video = { width: { ideal: 1280 }, height: { ideal: 720 } };
      if (IS_MOBILE) video.facingMode = { ideal: "user" };   // celular: câmera da frente (selfie)
      stream = await navigator.mediaDevices.getUserMedia({ video, audio: false });
    } catch (e) {
      if (e.name === "NotAllowedError" || e.name === "SecurityError") throw e;
      stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });   // 2ª tentativa, sem exigências
    }
    this.video.srcObject = stream;
    await this.video.play();
    await new Promise((r) => (this.video.videoWidth ? r() : this.video.addEventListener("loadedmetadata", r, { once: true })));
  }
  // recorte "cover" para 16:9 (câmeras 4:3 não ficam esticadas)
  get crop() {
    const vw = this.video.videoWidth, vh = this.video.videoHeight;
    const s = Math.max(W / vw, H / vh);
    return { vw, vh, s, dx: (W - vw * s) / 2, dy: (H - vh * s) / 2 };
  }
  // desenha o quadro espelhado ocupando a tela
  draw(ctx) {
    const { vw, vh, s, dx, dy } = this.crop;
    ctx.save();
    ctx.translate(W, 0); ctx.scale(-1, 1);
    ctx.drawImage(this.video, dx, dy, vw * s, vh * s);
    ctx.restore();
  }
}

export class HandTracker {
  async init(onStatus = () => {}) {
    onStatus("Carregando MediaPipe…");
    const { FilesetResolver, HandLandmarker } = await import(`${MP_BASE}/vision_bundle.mjs`);
    const files = await FilesetResolver.forVisionTasks(`${MP_BASE}/wasm`);
    const opts = (path, delegate) => ({
      baseOptions: { modelAssetPath: path, delegate }, runningMode: "VIDEO", numHands: 2,
      minHandDetectionConfidence: 0.55, minHandPresenceConfidence: 0.5, minTrackingConfidence: 0.5 });
    onStatus("Carregando modelo de mãos…");
    let lastErr;
    for (const [path, del] of [[MODEL_LOCAL, "GPU"], [MODEL_REMOTE, "GPU"], [MODEL_LOCAL, "CPU"], [MODEL_REMOTE, "CPU"]]) {
      try { this.det = await HandLandmarker.createFromOptions(files, opts(path, del)); this.delegate = del; break; }
      catch (e) { lastErr = e; }
    }
    if (!this.det) throw lastErr;
    this.tracks = { E: new Track(), D: new Track() };
    this.lastTs = -1;
    this.swap = false;
  }

  process(camera, t) {
    let ts = Math.round(t * 1000);
    if (ts <= this.lastTs) ts = this.lastTs + 1;
    this.lastTs = ts;
    const res = this.det.detectForVideo(camera.video, ts);
    const { vw, vh, s, dx, dy } = camera.crop;
    const raw = [];
    (res.landmarks || []).forEach((lms, i) => {
      // coordenadas normalizadas → pixels da interface, espelhadas
      const pts = lms.map((p) => [W - (p.x * vw * s + dx), p.y * vh * s + dy, p.z * vw * s]);
      let label = res.handedness[i][0].categoryName === "Left" ? "E" : "D";
      if (this.swap) label = label === "E" ? "D" : "E";
      raw.push([label, pts]);
    });
    if (raw.length === 2 && raw[0][0] === raw[1][0]) {
      raw.sort((a, b) => a[1][0][0] - b[1][0][0]);
      raw[0][0] = "E"; raw[1][0] = "D";
    }
    const hands = {};
    for (const [label, pts] of raw) hands[label] = this._update(label, pts, t);
    for (const l of ["E", "D"]) if (!hands[l]) this.tracks[l] = new Track();
    return hands;
  }

  _update(label, lm, t) {
    const tr = this.tracks[label];
    const dt = tr.lastT == null ? 0 : t - tr.lastT;
    if (tr.firstT == null) tr.firstT = t;
    tr.lastT = t;
    const scale = Math.hypot(lm[0][0] - lm[9][0], lm[0][1] - lm[9][1]) || 1;
    const avg = (idx) => [idx.reduce((a, i) => a + lm[i][0], 0) / idx.length, idx.reduce((a, i) => a + lm[i][1], 0) / idx.length];
    const keys = { palm: avg(PALM) };
    for (const i of TIPS) { keys["t" + i] = [lm[i][0], lm[i][1]]; keys["m" + i] = [lm[i - 2][0], lm[i - 2][1]]; }
    const tipsMid = avg([8, 12, 16]);
    keys.strike = [0.45 * keys.palm[0] + 0.55 * tipsMid[0], 0.45 * keys.palm[1] + 0.55 * tipsMid[1]];
    const hand = { side: label, lm, t, scale, points: {}, vel: {}, presentFor: t - tr.firstT };
    for (const [k, v] of Object.entries(keys)) {
      const f = (tr.filters[k] ||= new OneEuro());
      const p = [...f.step(v, dt)];
      hand.points[k] = p;
      hand.vel[k] = tr.prev[k] && dt > 0 ? [(p[0] - tr.prev[k][0]) / dt, (p[1] - tr.prev[k][1]) / dt] : [0, 0];
      tr.prev[k] = p;
    }
    return hand;
  }
}
