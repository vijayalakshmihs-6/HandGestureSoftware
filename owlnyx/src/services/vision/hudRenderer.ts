/** Draws the tracking overlay: hand skeleton + web between fingers, and eye contours with iris reticles. */
export interface Pt { x: number; y: number }
export interface HudFrame { hands: Pt[][]; faces: Pt[][] }
export interface HudOptions { hands: boolean; eyes: boolean }

const HUD = '127,178,224'; // muted ice blue — keep in sync with --c-hud
const a = (alpha: number) => `rgba(${HUD},${alpha})`;
const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));
const dist = (p: Pt, q: Pt) => Math.hypot(p.x - q.x, p.y - q.y);

const HAND_BONES: [number, number][] = [
  [0, 1], [1, 2], [2, 3], [3, 4], [0, 5], [5, 6], [6, 7], [7, 8],
  [9, 10], [10, 11], [11, 12], [13, 14], [14, 15], [15, 16],
  [0, 17], [17, 18], [18, 19], [19, 20], [5, 9], [9, 13], [13, 17],
];
const HAND_WEB: [number, number][] = [
  [1, 5], [2, 6], [6, 10], [10, 14], [14, 18], [7, 11], [11, 15], [15, 19],
  [8, 12], [12, 16], [16, 20], [0, 9], [0, 13],
];
const TIPS = [4, 8, 12, 16, 20];
const PALM = [0, 5, 9, 13, 17];

// MediaPipe face mesh indices. Irises exist only when the model returns 478 points.
const RIGHT_EYE = [33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246];
const LEFT_EYE = [263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466];
const RIGHT_IRIS = 468;
const LEFT_IRIS = 473;

function brackets(ctx: CanvasRenderingContext2D, x0: number, y0: number, x1: number, y1: number, len: number) {
  const corners: [number, number, number, number][] = [[x0, y0, 1, 1], [x1, y0, -1, 1], [x0, y1, 1, -1], [x1, y1, -1, -1]];
  for (const [x, y, sx, sy] of corners) {
    ctx.beginPath(); ctx.moveTo(x + sx * len, y); ctx.lineTo(x, y); ctx.lineTo(x, y + sy * len); ctx.stroke();
  }
}

function dot(ctx: CanvasRenderingContext2D, p: Pt, r: number) { ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, Math.PI * 2); ctx.fill(); }
function ring(ctx: CanvasRenderingContext2D, p: Pt, r: number) { ctx.beginPath(); ctx.arc(p.x, p.y, r, 0, Math.PI * 2); ctx.stroke(); }
function line(ctx: CanvasRenderingContext2D, p: Pt, q: Pt) { ctx.beginPath(); ctx.moveTo(p.x, p.y); ctx.lineTo(q.x, q.y); ctx.stroke(); }

function drawHand(ctx: CanvasRenderingContext2D, w: number, h: number, s: number, lm: Pt[], t: number) {
  const P = lm.map((p) => ({ x: p.x * w, y: p.y * h }));
  ctx.shadowBlur = 0;

  // Web between neighbouring fingers.
  ctx.strokeStyle = a(0.22); ctx.lineWidth = 1 * s;
  for (const [i, j] of HAND_WEB) line(ctx, P[i], P[j]);

  // Fingertip network — links brighten as the fingertips come closer together.
  ctx.lineWidth = 1 * s;
  for (let i = 0; i < TIPS.length; i++) {
    for (let j = i + 1; j < TIPS.length; j++) {
      const d = dist(P[TIPS[i]], P[TIPS[j]]);
      ctx.strokeStyle = a(clamp(0.6 - d / (w * 0.5), 0.1, 0.6));
      line(ctx, P[TIPS[i]], P[TIPS[j]]);
    }
  }

  // Palm reticle (dashed ring that slowly turns).
  const palm = { x: PALM.reduce((n, i) => n + P[i].x, 0) / PALM.length, y: PALM.reduce((n, i) => n + P[i].y, 0) / PALM.length };
  ctx.strokeStyle = a(0.4); ctx.lineWidth = 1 * s; ctx.setLineDash([5 * s, 7 * s]); ctx.lineDashOffset = -t / 40;
  ring(ctx, palm, dist(P[0], P[9]) * 0.5);
  ctx.setLineDash([]);
  ctx.strokeStyle = a(0.14);
  for (const i of TIPS) line(ctx, palm, P[i]);

  // Skeleton and joints, with a restrained glow.
  ctx.shadowColor = a(0.45); ctx.shadowBlur = 6 * s;
  ctx.strokeStyle = a(0.9); ctx.lineWidth = 1.8 * s;
  for (const [i, j] of HAND_BONES) line(ctx, P[i], P[j]);
  ctx.fillStyle = a(0.95);
  P.forEach((p) => dot(ctx, p, 2.6 * s));
  ctx.lineWidth = 1.2 * s; ctx.strokeStyle = a(0.7);
  for (const i of TIPS) { dot(ctx, P[i], 4 * s); ring(ctx, P[i], 8 * s); }
  ctx.shadowBlur = 0;

  // Corner brackets around the whole hand.
  const pad = 20 * s;
  const xs = P.map((p) => p.x), ys = P.map((p) => p.y);
  ctx.strokeStyle = a(0.7); ctx.lineWidth = 1.5 * s;
  brackets(ctx, Math.min(...xs) - pad, Math.min(...ys) - pad, Math.max(...xs) + pad, Math.max(...ys) + pad, 16 * s);
}

function drawEyes(ctx: CanvasRenderingContext2D, w: number, h: number, s: number, lm: Pt[], t: number) {
  const P = (i: number): Pt => ({ x: lm[i].x * w, y: lm[i].y * h });
  const hasIris = lm.length >= 478;
  const centres: Pt[] = [];

  for (const [contour, irisBase] of [[RIGHT_EYE, RIGHT_IRIS], [LEFT_EYE, LEFT_IRIS]] as const) {
    const pts = contour.map(P);
    const centroid = { x: pts.reduce((n, p) => n + p.x, 0) / pts.length, y: pts.reduce((n, p) => n + p.y, 0) / pts.length };
    const c = hasIris ? P(irisBase) : centroid;
    const r = hasIris
      ? [1, 2, 3, 4].reduce((n, k) => n + dist(c, P(irisBase + k)), 0) / 4
      : dist(pts[0], pts[8]) * 0.18;
    centres.push(c);

    ctx.shadowBlur = 0;
    ctx.strokeStyle = a(0.16); ctx.lineWidth = 1 * s;
    for (const p of pts) line(ctx, c, p); // web from the iris to the eyelid

    ctx.shadowColor = a(0.45); ctx.shadowBlur = 5 * s;
    ctx.strokeStyle = a(0.9); ctx.lineWidth = 1.5 * s;
    ctx.beginPath(); pts.forEach((p, i) => (i ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y))); ctx.closePath(); ctx.stroke();
    ctx.fillStyle = a(0.95);
    for (const p of pts) dot(ctx, p, 1.8 * s);
    ring(ctx, c, r); dot(ctx, c, 2 * s);
    ctx.shadowBlur = 0;

    // Outer reticle: dashed ring plus four ticks.
    const outer = r * 2.2;
    ctx.strokeStyle = a(0.45); ctx.lineWidth = 1 * s; ctx.setLineDash([4 * s, 6 * s]); ctx.lineDashOffset = t / 50;
    ring(ctx, c, outer);
    ctx.setLineDash([]);
    ctx.strokeStyle = a(0.7);
    for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      line(ctx, { x: c.x + dx * outer, y: c.y + dy * outer }, { x: c.x + dx * outer * 1.25, y: c.y + dy * outer * 1.25 });
    }
  }

  // Link between the eyes.
  ctx.strokeStyle = a(0.3); ctx.lineWidth = 1 * s;
  line(ctx, centres[0], centres[1]);
  ctx.fillStyle = a(0.6);
  dot(ctx, { x: (centres[0].x + centres[1].x) / 2, y: (centres[0].y + centres[1].y) / 2 }, 2.4 * s);
}

export function drawHud(ctx: CanvasRenderingContext2D, w: number, h: number, frame: HudFrame, opts: HudOptions, t: number) {
  ctx.clearRect(0, 0, w, h);
  ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  const s = Math.max(w / 960, 0.8); // keep strokes readable at any camera resolution
  if (opts.eyes) for (const face of frame.faces) if (face.length >= 468) drawEyes(ctx, w, h, s, face, t);
  if (opts.hands) for (const hand of frame.hands) if (hand.length >= 21) drawHand(ctx, w, h, s, hand, t);
}
