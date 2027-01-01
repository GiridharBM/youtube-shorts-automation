// Painted Story kit: the picture camera, the weather and the captions. Nothing here needs editing for a new video.
import { ctx, W, H, clamp, lerp, eio, rnd, TAU } from './lib.js';

// ---------- captions: white with an ink outline, one gold word ----------
export const CAPLOOK = { font: '900 118px Inter', y: 1400, maxW: 900, fg: '#FFFFFF', hi: '#FFD27A', ink: '#0B0D12' };
export function captionBar(words, x, y, sc = 1, look = CAPLOOK, live = []) {
  ctx.save(); ctx.translate(x, y); ctx.scale(sc, sc); ctx.font = look.font; ctx.textBaseline = 'middle'; ctx.textAlign = 'left'; ctx.lineJoin = 'round';
  const sp = 50, ws = words.map((w) => ctx.measureText(w.txt).width), tw = ws.reduce((a, b) => a + b, 0) + sp * (words.length - 1);
  const fit = Math.min(1, look.maxW / tw); ctx.scale(fit, fit);
  let cx = -tw / 2; words.forEach((w, i) => {
    const k = live[i] || 0; ctx.save(); ctx.translate(cx + ws[i] / 2, -10 * k); ctx.scale(1 + 0.12 * k, 1 + 0.12 * k); ctx.translate(-ws[i] / 2, 0);
    ctx.lineWidth = 22; ctx.strokeStyle = look.ink; ctx.strokeText(w.txt, 0, 5); ctx.strokeText(w.txt, 0, 0);
    ctx.fillStyle = w.hi ? look.hi : look.fg; ctx.fillText(w.txt, 0, 0); ctx.restore(); cx += ws[i] + sp;
  });
  ctx.restore();
}

// ---------- the camera ----------
const MOVES = {   // [zoom from, zoom to, x from, x to, y from, y to]; x and y are shares of the spare picture
  in: [1.06, 1.24, 0, 0, 0, -0.25], out: [1.26, 1.07, 0, 0, -0.25, 0], left: [1.2, 1.2, 0.85, -0.85, 0, 0],
  right: [1.2, 1.2, -0.85, 0.85, 0, 0], up: [1.2, 1.2, 0, 0, -0.85, 0.85], down: [1.2, 1.2, 0, 0, 0.85, -0.85],
};
export const MOVE_NAMES = Object.keys(MOVES);
export function picture(img, move, k, t, alpha = 1) {
  const m = MOVES[move] || MOVES.in, e = lerp(k, eio(k), 0.5), s = Math.max(W / img.width, H / img.height) * lerp(m[0], m[1], e);
  const w = img.width * s, h = img.height * s;
  ctx.globalAlpha = alpha; ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(img, (W - w) / 2 + ((w - W) / 2) * lerp(m[2], m[3], e) + Math.sin(t * 0.55) * 3, (H - h) / 2 + ((h - H) / 2) * lerp(m[4], m[5], e), w, h);
  ctx.globalAlpha = 1;
}

// ---------- weather and air: rain · snow · embers · dust · none ----------
function dots(n, t, { vx, vy, r, a, color, sway = 20 }) {
  ctx.globalCompositeOperation = 'screen';
  for (let i = 0; i < n; i++) {
    const near = i % 6 === 0 ? 2.6 : 1, sp = near * (0.7 + rnd(i + 20) * 0.6);
    const wrap = (v, m) => ((v % m) + m) % m;
    const x = wrap(rnd(i) * 1240 + t * vx * sp + Math.sin(t * 0.8 + i) * sway, 1240) - 80, y = wrap(rnd(i + 9) * 2080 + t * vy * sp, 2080) - 80;
    const R = r * near * (0.6 + rnd(i + 3)), al = (a / near) * (0.65 + 0.35 * Math.sin(t * 1.7 + i * 2));
    const g = ctx.createRadialGradient(x, y, 0, x, y, R);
    g.addColorStop(0, `rgba(${color},${al.toFixed(3)})`); g.addColorStop(1, `rgba(${color},0)`);
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, R, 0, TAU); ctx.fill();
  }
  ctx.globalCompositeOperation = 'source-over';
}
export function air(kind, t) {
  if (kind === 'snow') dots(90, t, { vx: -26, vy: 120, r: 7, a: 0.8, color: '235,244,255', sway: 34 });
  else if (kind === 'embers') dots(38, t, { vx: 10, vy: -46, r: 7, a: 0.75, color: '255,176,84', sway: 30 });
  else if (kind === 'rain') {
    ctx.lineCap = 'round';
    for (let i = 0; i < 95; i++) {
      const near = i % 5 === 0, v = near ? 2500 : 1700, len = near ? 92 : 48;
      const y = ((rnd(i + 9) * 2200 + t * v) % 2200) - 140, x = rnd(i + Math.floor((rnd(i + 9) * 2200 + t * v) / 2200) * 7) * 1280 - y * 0.12;
      ctx.strokeStyle = `rgba(205,222,240,${near ? 0.20 : 0.13})`; ctx.lineWidth = near ? 3.2 : 1.8;
      ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x - len * 0.12, y + len); ctx.stroke();
    }
  } else if (kind !== 'none') dots(34, t, { vx: 9, vy: -13, r: 5, a: 0.4, color: '255,233,196' });
}
export function shade() {
  const g = ctx.createLinearGradient(0, 0, 0, H);
  g.addColorStop(0, 'rgba(0,0,0,0.30)'); g.addColorStop(0.2, 'rgba(0,0,0,0)'); g.addColorStop(0.56, 'rgba(0,0,0,0)');
  g.addColorStop(0.73, 'rgba(0,0,0,0.40)'); g.addColorStop(1, 'rgba(0,0,0,0.60)'); ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
}
export { clamp };
