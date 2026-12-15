import * as THREE from 'three';
import { GLTFLoader } from './vendor/addons/loaders/GLTFLoader.js';
import { makeEngine, lightRig } from './engine.js';

const PALETTES = {
  mint:   { bg: 0x8ecfee, ground: 0x8fd46a, sky: '#8ecfee' },
  ember:  { bg: 0xffd9a0, ground: 0xf0b46a, sky: '#ffd9a0' },
  amber:  { bg: 0xffe9b0, ground: 0xd8c07a, sky: '#ffe9b0' },
  ultra:  { bg: 0xcfe8ff, ground: 0x9bd0a0, sky: '#cfe8ff' },
  midnight: { bg: 0x2b3d6b, ground: 0x3c5a52, sky: '#2b3d6b' }
};

const glCanvas = document.getElementById('gl');
const display = document.getElementById('cv');
const ctx = display.getContext('2d');
// Skill engine (tall-tale core/engine.js): Neutral tone mapping, soft shadows,
// RoomEnvironment light. Bloom/DOF stay off for kids renders (see E.render look).
const E = makeEngine(glCanvas, { w: 960, h: 540, samples: 0, shadowSize: 1024 });
const renderer = E.renderer;

const scene = new THREE.Scene();
scene.environment = E.envMap;
scene.environmentIntensity = 0.35;
const camera = new THREE.PerspectiveCamera(45, 960 / 540, 0.1, 1000);
lightRig(scene, { keyPos: [4, 7, 5], keyI: 2.6, rimI: 1.0, hemiI: 0.65, shadowBox: 7 });

const gltfLoader = new GLTFLoader();
const models = {};
let lines = [], words = [], total = 0, palette = PALETTES.mint;
let dynamic = new THREE.Group();
scene.add(dynamic);
let currentBeat = -1;

const M = (color, opts = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.85, metalness: 0, ...opts });
const box = (w, h, d, color, x, y, z) => {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), M(color));
  m.position.set(x, y, z); return m;
};
const ball = (r, color, x, y, z) => {
  const m = new THREE.Mesh(new THREE.SphereGeometry(r, 20, 14), M(color));
  m.position.set(x, y, z); return m;
};
const cyl = (r, h, color, x, y, z) => {
  const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, h, 20), M(color));
  m.position.set(x, y, z); return m;
};

function ground() {
  const g = new THREE.Mesh(new THREE.PlaneGeometry(80, 80), M(palette.ground));
  g.rotation.x = -Math.PI / 2; g.position.y = -0.02; return g;
}

function bus() {
  const g = new THREE.Group();
  g.add(box(3.4, 1.5, 1.6, 0xf5b301, 0, 1.05, 0));
  g.add(box(3.5, 0.25, 1.7, 0xe94b3c, 0, 1.9, 0));
  for (const x of [-1.05, -0.35, 0.35, 1.05]) {
    g.add(box(0.5, 0.55, 0.05, 0xbfe9ff, x, 1.35, 0.83));
  }
  g.add(box(0.7, 0.5, 0.05, 0xbfe9ff, 1.45, 1.35, 0.83));
  const wheels = [];
  for (const x of [-1.1, 1.1]) for (const z of [-0.85, 0.85]) {
    const w = cyl(0.42, 0.18, 0x2f3b46, x, 0.42, z);
    w.rotation.x = Math.PI / 2; wheels.push(w); g.add(w);
  }
  g.userData.wheels = wheels;
  return g;
}

function animal(kind, x, z) {
  const g = new THREE.Group();
  const bodyColor = kind === 'duck' ? 0xffe066 : kind === 'bee' ? 0xffd23f : kind === 'bird' ? 0x7ec8e3 : 0xc9a2a2;
  g.add(ball(0.5, bodyColor, 0, 0.65, 0));
  g.add(ball(0.32, bodyColor, 0, 1.25, 0.18));
  g.add(ball(0.09, 0x222222, -0.12, 1.32, 0.45));
  g.add(ball(0.09, 0x222222, 0.12, 1.32, 0.45));
  if (kind === 'duck' || kind === 'bird') g.add(box(0.28, 0.12, 0.42, 0xff9f1c, 0, 1.18, 0.5));
  if (kind === 'bee') {
    g.add(ball(0.28, 0x2f3b46, -0.15, 0.7, 0));
    g.add(ball(0.28, 0x2f3b46, 0.15, 0.7, 0));
  }
  g.position.set(x, 0, z);
  return g;
}

function tree(x, z, apples = false) {
  const g = new THREE.Group();
  g.add(cyl(0.18, 1.4, 0x8b5a2b, x, 0.7, z));
  g.add(ball(0.75, 0x4faa5a, x, 1.75, z));
  if (apples) for (let i = 0; i < 4; i++) g.add(ball(0.12, 0xe63946, x + Math.cos(i * 1.7) * 0.5, 1.6 + Math.sin(i) * 0.3, z + 0.5));
  return g;
}

function shapes() {
  const g = new THREE.Group();
  const colors = [0xe63946, 0x457b9d, 0xf4a261, 0x9b5de5];
  const geos = [
    new THREE.SphereGeometry(0.35, 12, 10),
    new THREE.BoxGeometry(0.6, 0.6, 0.6),
    new THREE.ConeGeometry(0.4, 0.7, 4),
    new THREE.TorusGeometry(0.32, 0.12, 8, 16)
  ];
  geos.forEach((geo, i) => {
    const m = new THREE.Mesh(geo, M(colors[i]));
    m.position.set(-1.5 + i, 1.1 + (i % 2) * 0.25, 0);
    g.add(m);
  });
  return g;
}

function buildBeat(index) {
  const beat = lines[index] || {};
  const text = `${beat.visual || ''} ${beat.text || ''}`.toLowerCase();
  dynamic.clear();
  dynamic.add(ground());
  dynamic.add(tree(-3.8, -2));
  dynamic.add(tree(3.6, -2.4, /apple|fruit|count/.test(text)));
  const sun = ball(0.7, palette.bg === 0x2b3d6b ? 0xffe9a0 : 0xffe066, 2.6, 4.2, -5);
  dynamic.add(sun);

  if (/bus|car|train|vehicle|wheels/.test(text)) {
    if (models.bus) {
      const m = models.bus.clone(true); m.position.set(0, 0, 0); m.rotation.y = Math.PI;
      dynamic.add(m); dynamic.userData = { type: 'bus-model', model: m };
    } else {
      const b = bus(); dynamic.add(b); dynamic.userData = { type: 'bus', bus: b };
    }
  } else if (/circle|square|triangle|shape|star/.test(text)) {
    const s = shapes(); dynamic.add(s); dynamic.userData = { type: 'shapes', shapes: s };
  } else if (/flower|garden|bee|sunshine/.test(text)) {
    for (let i = 0; i < 5; i++) dynamic.add(ball(0.16, [0xe63946, 0xf4a261, 0x9b5de5][i % 3], -1.6 + i * 0.8, 0.55, 1));
    dynamic.add(models.mouse ? models.mouse.clone(true) : animal('bee', 1.2, 1.5));
    if (models.mouse) { const mm = dynamic.children.at(-1); mm.position.set(1.2, 0, 1.5); mm.rotation.y = Math.PI; }
    dynamic.userData = { type: 'garden' };
  } else {
    const m = models.mouse ? models.mouse.clone(true) : animal('mouse', 0, 1);
    if (models.mouse) { m.position.set(0, 0, 1); m.rotation.y = Math.PI - 0.2; }
    dynamic.add(m); dynamic.userData = { type: 'animal' };
  }
  dynamic.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  currentBeat = index;
}

function wrap(text, maxChars) {
  const out = []; let line = '';
  for (const w of String(text).split(/\s+/)) {
    if ((line + ' ' + w).trim().length > maxChars) { out.push(line.trim()); line = w; }
    else line = `${line} ${w}`.trim();
  }
  if (line) out.push(line);
  return out;
}

function drawCaptions(t, beat) {
  const W = 1920, H = 1080;
  ctx.clearRect(0, 0, W, H);
  ctx.imageSmoothingEnabled = true;
  ctx.drawImage(glCanvas, 0, 0, W, H);

  ctx.textAlign = 'center';
  ctx.lineJoin = 'round';
  ctx.font = '900 76px sans-serif';
  ctx.strokeStyle = 'rgba(0,0,0,0.65)'; ctx.lineWidth = 14;
  ctx.fillStyle = '#ffffff';
  const overlay = String(beat.overlay || '').toUpperCase();
  ctx.strokeText(overlay, W / 2, 820); ctx.fillText(overlay, W / 2, 820);

  const lineWords = wrap(beat.text || '', 48).slice(0, 2);
  ctx.font = '700 44px sans-serif'; ctx.lineWidth = 8;
  lineWords.forEach((l, i) => {
    ctx.strokeText(l, W / 2, 900 + i * 54); ctx.fillText(l, W / 2, 900 + i * 54);
  });

  const word = words.find(w => w.line === currentBeat && t >= w.s && t <= w.e);
  if (word) {
    ctx.font = '900 56px sans-serif'; ctx.lineWidth = 10;
    ctx.strokeText(word.w.toUpperCase(), W / 2, 1000); ctx.fillStyle = '#ffd23f';
    ctx.fillText(word.w.toUpperCase(), W / 2, 1000);
  }
}

function beatAt(t) {
  if (!lines.length) return 0;
  for (let i = 0; i < lines.length; i++) {
    if (t >= lines[i].start && t < lines[i].end) return i;
  }
  return lines.length - 1;
}

window.K3D = {
  ready: false,
  bootError: '',
  duration: () => total,
  shots: () => lines.map((l, i) => ({ id: `b${i}`, at: l.start, end: l.end, scene: l.overlay || '', note: l.text || '' })),
  frame(t) {
    const time = Math.max(0, Math.min(t, total));
    const index = beatAt(time);
    if (index !== currentBeat) {
      const style = (window.K3D.style || 'mint').toLowerCase();
      palette = PALETTES[style] || PALETTES.mint;
      renderer.setClearColor(palette.bg, 1);
      buildBeat(index);
    }
    const beat = lines[index] || {};
    const local = Math.max(0, time - (beat.start || 0));
    const u = dynamic.userData || {};
    if (u.type === 'bus' && u.bus) {
      u.bus.userData.wheels.forEach(w => { w.rotation.y = time * 3; });
      u.bus.position.x = Math.sin(time * 0.35) * 0.6;
    }
    if (u.type === 'bus-model' && u.model) {
      u.model.position.x = Math.sin(time * 0.35) * 0.6;
      u.model.rotation.y = Math.PI + Math.sin(time * 0.25) * 0.08;
    }
    if (u.type === 'animal') {
      const m = dynamic.children.at(-1);
      if (m) m.position.y = Math.sin(time * 3) * 0.05;
    }
    if (u.type === 'garden') dynamic.children.forEach((c, i) => { if (c.isMesh) c.rotation.z = Math.sin(time * 2 + i) * 0.08; });
    camera.position.set(Math.sin(time * 0.18) * 0.7, 1.6 + Math.sin(time * 0.12) * 0.2, 6.8 + Math.cos(time * 0.15) * 0.3);
    camera.lookAt(0, 1.25, 0);
    E.render(scene, camera, { aperture: 0, bloom: 0, vignette: 0.06, grain: 0, sat: 1.15, exposure: 1.0, t: time });
    drawCaptions(time, beat);
    return display.toDataURL('image/jpeg', 0.8);
  }
};

(async () => {
  try {
    const [l, w] = await Promise.all([
      fetch('./data/lines.json').then(r => r.json()),
      fetch('./data/words.json').then(r => r.json())
    ]);
    lines = l.lines || []; words = w || []; total = Number(l.duration) || 0;
    window.K3D.style = l.style || 'mint';
    if (!lines.length || !total) throw new Error('no lines.json data');
    await Promise.allSettled(['mouse', 'bus'].map(async name => {
      models[name] = (await gltfLoader.loadAsync(`./models/${name}.glb`)).scene;
    }));
    window.K3D.ready = true;
  } catch (e) {
    window.K3D.bootError = String(e.message || e);
  }
})();
