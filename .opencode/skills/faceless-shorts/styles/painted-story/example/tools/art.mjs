// Paints the pictures for script.json with Cloudflare's free Workers AI plan (FLUX.2 klein). No npm packages.
//
//   node tools/art.mjs             paint what is missing or was reworded (safe to repeat)
//   node tools/art.mjs --redo 3,5  repaint those lines, after changing their "art" or "seed"
//   node tools/art.mjs --test      exit 0 if the picture service answers (paints one small picture)
//   node tools/art.mjs --list      print the full prompts, paint nothing
//
// "hero" in script.json is painted once and used as a reference, so the main character keeps the same face and clothes.
// Needs CF_ACCOUNT_ID and CF_API_TOKEN (permissions: Workers AI Read and Edit). The free plan covers about 95 pictures a day.
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..'), OUT = path.join(ROOT, 'data/art');
// The look of every picture: ART_LOOK (set by the workflow), else "look" in script.json, else anime-film. See looks.json.
const LOOKS = JSON.parse(fs.readFileSync(path.join(ROOT, 'tools/looks.json'), 'utf8'));
const script = JSON.parse(fs.readFileSync(path.join(ROOT, 'script.json'), 'utf8'));
const lookName = [process.env.ART_LOOK, script.look, 'anime-film'].find((n) => LOOKS[n]);
const LOOK = `${LOOKS[lookName]} Main subject large and well lit in the middle of a tall vertical frame. No text, no letters, no numbers, no watermark.`;
const MODEL = '@cf/black-forest-labs/flux-2-klein-4b', MAX = 8;
const { CF_ACCOUNT_ID: ID, CF_API_TOKEN: KEY } = process.env;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function paint(prompt, { width = 752, height = 1328, seed = 1, ref } = {}) {
  let last;
  for (let k = 0; k < 3; k++) {
    const form = new FormData();
    for (const [a, b] of Object.entries({ prompt, width, height, seed: seed + k })) form.append(a, String(b));
    if (ref) form.append('input_image_0', new Blob([ref], { type: 'image/jpeg' }), 'hero.jpg');
    try {
      const r = await fetch(`https://api.cloudflare.com/client/v4/accounts/${ID.trim()}/ai/run/${MODEL}`,
        { method: 'POST', headers: { Authorization: `Bearer ${KEY.trim()}` }, body: form, signal: AbortSignal.timeout(120000) });
      const text = await r.text();
      if (!r.ok) { last = `HTTP ${r.status} ${text.slice(0, 200)}`; if ([401, 403, 404].includes(r.status)) break; }
      else {
        const d = JSON.parse(text), img = Buffer.from((d.result || d).image || '', 'base64');
        if (img.length > 5000) return img;
        last = 'empty picture';
      }
    } catch (e) { last = String(e.message || e); }
    await sleep(3000 * (k + 1));
  }
  throw new Error(last);
}

const args = process.argv.slice(2);
if (!args.includes('--list') && !(ID && KEY)) { console.error('CF_ACCOUNT_ID / CF_API_TOKEN not set'); process.exit(1); }
if (args.includes('--test')) {
  try { await paint('a small lantern on a table', { width: 256, height: 256 }); console.log('PICTURES OK'); }
  catch (e) { console.error('pictures unavailable: ' + e.message); process.exitCode = 1; }
} else await main();

async function main() {
const hero = (script.hero || '').trim();
const name = hero.split(/[ ,]/)[0], inShot = (s) => name && new RegExp(`\\b${name.replace(/\W/g, '')}\\b`, 'i').test(s);
const jobs = script.lines.map((l, i) => ({ i, l })).filter(({ l }) => l.art);
if (jobs.length > MAX) { console.error(`${jobs.length} pictures planned; keep it to ${MAX} so the free daily allowance lasts`); process.exitCode = 1; return; }
const prompt = ({ l }) => `${l.art.trim().replace(/\.$/, '')}.${inShot(l.art) ? ` ${hero}.` : ''} ${LOOK}`;
if (args.includes('--list')) { for (const j of jobs) console.log(`line_${String(j.i).padStart(2, '0')}\t${prompt(j)}`); return; }

fs.mkdirSync(OUT, { recursive: true });
// Which description each picture was painted from. A picture whose description changed (or that came with the example
// this project was copied from) is thrown away and painted again.
const LOG = path.join(OUT, 'prompts.json'), log = fs.existsSync(LOG) ? JSON.parse(fs.readFileSync(LOG, 'utf8')) : {};
const fresh = (f, text) => { const k = path.basename(f); if (fs.existsSync(f) && log[k] === text) return true; fs.rmSync(f, { force: true }); fs.rmSync(f.replace('.jpg', '_depth.jpg'), { force: true }); return false; };
const save = (f, img, text) => { fs.rmSync(f.replace('.jpg', '_depth.jpg'), { force: true }); fs.writeFileSync(f, img); log[path.basename(f)] = text; fs.writeFileSync(LOG, JSON.stringify(log, null, 1)); };
const redo = args.includes('--redo') ? args[args.indexOf('--redo') + 1].split(',').map(Number) : [];
let ref;
if (hero && jobs.some((j) => inShot(j.l.art))) {
  const f = path.join(OUT, 'hero.jpg');
  if (!fresh(f, `${lookName} ${hero}`)) save(f, await paint(`${hero}. Waist-up portrait, facing the viewer, plain softly lit background. ${LOOK}`, { width: 496, height: 496, seed: 7 }), `${lookName} ${hero}`);
  ref = fs.readFileSync(f);
}
let bad = 0;
const made = [];
const make = async (j, extra = 0, more = '') => {
  const f = path.join(OUT, `line_${String(j.i).padStart(2, '0')}.jpg`), useRef = ref && inShot(j.l.art);
  save(f, await paint((useRef ? `The same person as in image 0, in a new scene: ${prompt(j)}` : prompt(j)) + more, { seed: (j.l.seed || 100 + j.i) + extra, ref: useRef ? ref : undefined }), prompt(j));
};
for (const j of jobs) {
  const f = path.join(OUT, `line_${String(j.i).padStart(2, '0')}.jpg`);
  if (!redo.includes(j.i) && fresh(f, prompt(j))) continue;
  try {
    await make(j); made.push(path.basename(f, '.jpg'));
    console.log('painted', path.basename(f));
  } catch (e) { bad++; console.error(`${path.basename(f)}: ${e.message}`); }
}
const venv = path.join(os.homedir(), '.faceless-shorts/venv'), py = [`${venv}/bin/python`, `${venv}/Scripts/python.exe`].find((p) => fs.existsSync(p)) || (process.platform === 'win32' ? 'python' : 'python3');
const tool = (name, ...more) => spawnSync(py, [path.join(ROOT, 'tools', name), OUT, ...more], { encoding: 'utf8', timeout: 400000 });
// Count arms and hands. Wrong pictures are painted again, twice at most.
const wrong = (names) => { const out = tool('check.py', ...names).stdout || ''; console.log(out.trim()); return [...out.matchAll(/^BAD (\w+):/gm)].map((m) => m[1]); };
let odd = made.length ? wrong(made) : [];
for (let again = 1; again <= 2 && odd.length; again++) {
  for (const j of jobs.filter((j) => odd.includes(`line_${String(j.i).padStart(2, '0')}`)).slice(0, 4)) {
    try { await make(j, 100 * again, ' Correct human anatomy: each person has one head, exactly two arms and two hands, five fingers on each hand.'); } catch (e) { console.error(e.message); }
  }
  odd = wrong(odd);
}
if (odd.length) console.log(`STILL WRONG: ${odd.join(' ')}. Rewrite that "art" so the hands are not seen, then run --redo with its line number.`);
// Depth for the 3D camera. If it fails the pictures are panned instead, so it never stops a video.
const depth = tool('depth.py');
console.log(depth.status === 0 ? depth.stdout.trim() : `no depth, flat camera instead: ${(depth.stderr || String(depth.error)).trim().split('\n').pop()}`);
console.log(bad ? `ART FAILED for ${bad}` : 'ART OK');
process.exitCode = bad ? 1 : 0;   // not process.exit(): on Windows that can crash while a connection closes
}
