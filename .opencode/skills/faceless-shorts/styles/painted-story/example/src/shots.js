// Painted Story shots are built from script.json, so there is nothing to rewrite here for a new video.
// Each line with "art" starts a new picture (data/art/line_00.jpg ...); a line without it stays on the last one.
import { L, T } from './core/timing.js';
import { seg, clamp } from './core/lib.js';
import * as K from './core/kit.js';
import { ctx, W, H } from './core/lib.js';
import { scene3d, liveliness } from './core/depth.js';

export async function buildShots(script) {
  const S = [], CUES = [], DISSOLVE = 0.45;
  for (const [i, ln] of script.lines.entries()) {
    const at = i === 0 ? 0 : L(i) - 0.12;
    if (ln.sound) CUES.push({ t: +(at + 0.05).toFixed(3), type: ln.sound, gain: 0.8 });
    if (!ln.art) { if (i === 0) throw new Error('line 0 needs "art"'); continue; }
    if (ln.move && !K.MOVE_NAMES.includes(ln.move)) throw new Error(`line ${i}: unknown move "${ln.move}" (${K.MOVE_NAMES.join(' ')})`);
    const file = `data/art/line_${String(i).padStart(2, '0')}.jpg`, img = new Image(); img.src = file;
    try { await img.decode(); } catch { throw new Error(`missing ${file}: run  node tools/art.mjs`); }
    // the depth map turns the picture into a 3D scene; without one it is a flat pan as before
    const dm = new Image(); dm.src = file.replace('.jpg', '_depth.jpg'); const deep = await dm.decode().then(() => dm, () => null);
    S.push({ deep, hit: /thud|slam/.test(ln.sound || ''), live: liveliness(ln.art, ln.fx), id: `L${i}`, at, img, move: ln.move || K.MOVE_NAMES[S.length % 2], fx: ln.fx || 'dust', note: ln.art.slice(0, 60) });
  }
  S.forEach((s, k) => {
    const end = k + 1 < S.length ? S[k + 1].at : T.dur, span = end - s.at + DISSOLVE, prev = S[k - 1];
    const paint = (t, a) => {
      const k = clamp((t - s.at) / span), cv = s.deep && scene3d(s.img, s.deep, s.move, k, t, s.live, s.hit ? Math.exp(-(t - s.at) * 5) : 0);
      if (!cv) return K.picture(s.img, s.move, k, t, a);
      ctx.globalAlpha = a; ctx.drawImage(cv, 0, 0, W, H); ctx.globalAlpha = 1;
    };
    s.paint = paint;
    s.draw = (lt, d, t) => {
      const mix = prev ? seg(lt, 0, DISSOLVE) : 1;
      if (mix < 1) prev.paint(t, 1);
      paint(t, mix); K.air(s.fx, t); K.shade();
    };
  });
  return { shots: S, cues: CUES };
}
