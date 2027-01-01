// The painted pictures: slow camera moves, soft dissolves, dust in the light.
import { W, H, ctx, C, TAU, clamp, lerp, seg, eio, rnd, rgba } from './lib.js';
import { scene3d, liveliness } from './depth.js';   // copied in by scripts/stage.py

const cache = new Map();
const PATHS = ['in', 'left', 'out', 'up', 'right', 'in'];   // camera moves when there is a depth map
const MOVES = [               // [zoom from, zoom to, pan x, pan y]; pan is a share of the spare width
  [1.06, 1.22, 0.0, -0.5], [1.22, 1.08, 0.5, 0.2], [1.12, 1.20, -0.8, 0.0],
  [1.08, 1.26, 0.2, 0.5], [1.20, 1.10, -0.4, -0.4], [1.12, 1.20, 0.8, 0.1],
];

export async function loadPictures(lines) {
  await Promise.all(lines.flatMap((l) => l.art || []).map(async (f) => {
    const im = new Image();
    im.src = `data/art/${f}`;
    try { await im.decode(); cache.set(f, im); } catch { return; /* that moment falls back */ }
    const dm = new Image();
    dm.src = `data/art/${f.replace('.jpg', '_depth.jpg')}`;
    try { await dm.decode(); im.depth = dm; } catch { /* no depth: a flat pan */ }
  }));
  for (const l of lines) l.art = (l.art || []).filter((f) => cache.has(f));
}

/** Give each picture its share of the beat, changing on a word, not mid-word. */
export function planPictures(sh, words, n0) {
  const list = sh.line.art, d = sh.end - sh.at;
  sh.pics = list.map((f, j) => {
    const want = sh.at + (d * j) / list.length;
    const starts = words.map((w) => w.s).filter((s) => s > sh.at + 0.8 && s < sh.end - 0.8);
    const at = j === 0 ? sh.at : starts.length
      ? starts.reduce((a, b) => (Math.abs(b - want) < Math.abs(a - want) ? b : a)) : want;
    return { img: cache.get(f), at, move: MOVES[(n0 + j) % MOVES.length], path: PATHS[(n0 + j) % PATHS.length],
      live: liveliness((sh.line.scenes || [])[j] || '', 'auto') };
  });
  sh.pics.forEach((p, j) => { p.end = j + 1 < sh.pics.length ? sh.pics[j + 1].at : sh.end; });
}

function paint(p, t, alpha) {
  const cv = p.img.depth && scene3d(p.img, p.img.depth, p.path, clamp((t - p.at) / (p.end - p.at + 0.4)), t, p.live);
  if (cv) { ctx.globalAlpha = alpha; ctx.imageSmoothingQuality = 'high'; ctx.drawImage(cv, 0, 0, W, H); ctx.globalAlpha = 1; return; }
  const k = eio(clamp((t - p.at) / (p.end - p.at + 0.4))) * 0.5 + clamp((t - p.at) / (p.end - p.at + 0.4)) * 0.5;
  const [z0, z1, px, py] = p.move;
  const base = Math.max(W / p.img.width, H / p.img.height);
  const s = base * lerp(z0, z1, k);
  const w = p.img.width * s, h = p.img.height * s;
  const sway = Math.sin(t * 0.55) * 3;
  ctx.globalAlpha = alpha;
  ctx.imageSmoothingQuality = 'high';
  ctx.drawImage(p.img, (W - w) / 2 + ((w - W) / 2) * px * (k * 2 - 1) * 0.9 + sway,
    (H - h) / 2 + ((h - H) / 2) * py * (k * 2 - 1) * 0.9, w, h);
  ctx.globalAlpha = 1;
}

export function pictures(sh, t) {
  let j = sh.pics.length - 1;
  while (j > 0 && sh.pics[j].at > t) j--;
  const p = sh.pics[j], mix = j > 0 ? seg(t, p.at, p.at + 0.35) : 1;
  if (mix < 1) paint(sh.pics[j - 1], t, 1);
  paint(p, t, mix);

  // Dust catching the light, in two depths.
  ctx.globalCompositeOperation = 'screen';
  for (let i = 0; i < 34; i++) {
    const near = i % 5 === 0, v = near ? 34 : 13;
    const x = (rnd(i) * (W + 80) + t * v * (rnd(i + 50) - 0.3) + Math.sin(t * 0.5 + i) * 22) % (W + 80) - 40;
    const y = H + 40 - ((rnd(i + 9) * H + t * v) % (H + 80));
    const r = (near ? 15 : 4) * (0.6 + rnd(i + 3)), a = (near ? 0.10 : 0.34) * (0.6 + 0.4 * Math.sin(t * 1.3 + i * 2));
    const g = ctx.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, rgba('#ffe9c4', Math.round(a * 50) / 50)); g.addColorStop(1, 'rgba(255,233,196,0)');
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill();
  }
  ctx.globalCompositeOperation = 'source-over';

  // Darken the edges so captions read on any picture.
  const v = ctx.createLinearGradient(0, 0, 0, H);
  v.addColorStop(0, 'rgba(0,0,0,0.50)'); v.addColorStop(0.24, 'rgba(0,0,0,0)');
  v.addColorStop(0.58, 'rgba(0,0,0,0)'); v.addColorStop(0.76, 'rgba(0,0,0,0.42)'); v.addColorStop(1, 'rgba(0,0,0,0.62)');
  ctx.fillStyle = v; ctx.fillRect(0, 0, W, H);
}
