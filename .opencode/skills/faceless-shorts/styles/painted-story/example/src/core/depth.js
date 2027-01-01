// A painted picture as a small 3D scene. Its depth map (near = white) lets the camera move *through* it: near things
// slide and grow faster than far ones. On the same pass: moving water, a rocking boat, drifting fog, flickering light,
// and far snow / rain / embers that pass behind the subject. One WebGL canvas, drawn into the film's 2D canvas.
import { W, H } from './lib.js';

const GW = 756, GH = 1344;   // the pictures are 752 x 1328; drawing larger only costs time

const VERT = 'attribute vec2 a; varying vec2 uv; void main(){ uv = vec2(a.x, -a.y) * .5 + .5; gl_Position = vec4(a, 0., 1.); }';
const FRAG = `precision highp float;
varying vec2 uv;
uniform sampler2D img, dep;
uniform vec2 cover, cam;
uniform float zoom, dolly, focus, roll, t, water, fog, flame, fall, kind;
float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y); }
float fbm(vec2 p){ return noise(p) * .55 + noise(p * 2.1 + 7.) * .3 + noise(p * 4.3 + 3.) * .15; }
vec2 tc(vec2 s){ return s * cover + .5; }
// one layer of falling or rising specks
float specks(vec2 p, float size, float speed, float slant, float stretch, float rare){
  p.x += p.y * slant + sin(t * .7 + p.y * 5.) * .012 * (1. - step(1.5, stretch));
  vec2 g = vec2(p.x * 1.0, p.y / stretch - t * speed) / size, id = floor(g), f = fract(g) - .5;
  vec2 o = (vec2(hash(id), hash(id + 9.)) - .5) * .7;
  float big = .07 + .10 * hash(id + 17.) * hash(id + 23.);          // mostly small, a few large
  return smoothstep(big, big * .2, length(f - o)) * step(rare, hash(id + 4.)) * (.45 + .55 * hash(id + 31.));
}
void main(){
  float asp = ${(H / W).toFixed(5)};
  vec2 p = uv - .5;
  float c = cos(roll), n = sin(roll); p = vec2(p.x * c - p.y * asp * n, p.x * n / asp + p.y * c);
  vec2 s = p / zoom; float d = 0.;
  for (int i = 0; i < 9; i++) {                       // find the point of the picture this pixel looks at
    d = texture2D(dep, tc(s)).r; float k = d - focus;
    s = mix(s, p / (zoom * (1. + dolly * k)) - cam * k, .8);
  }
  vec3 col = texture2D(img, tc(s)).rgb;
  float lum = dot(col, vec3(.3, .59, .11));
  if (water > 0.) {                                   // only cool-coloured pixels below the middle count as sea
    float sea = smoothstep(.0, .10, col.b - col.r * 1.02) * smoothstep(-.02, .14, s.y) * water;
    float deep = 1. / (.25 + max(s.y, 0.) * 1.6);
    vec2 w = vec2(fbm(vec2(s.x * 9. * deep * .35 + t * .55, s.y * 46. - t * .35)) - .5,
                  fbm(vec2(s.x * 11. + 4. - t * .3, s.y * 38. + t * .9)) - .5);
    vec3 moved = texture2D(img, tc(s + w * vec2(.030, .016) * (.35 + s.y))).rgb;
    col = mix(col, moved, sea);
    col += sea * smoothstep(.70, .86, fbm(vec2(s.x * 20. + t * .6, s.y * 90. - t * 1.1))) * .16;
  }
  float warm = smoothstep(.10, .45, col.r - col.b) * smoothstep(.45, .9, lum);
  float fl = .5 + .5 * sin(t * 9.) * sin(t * 5.3 + 1.) + .35 * (noise(vec2(t * 7., 2.)) - .5);
  col *= 1. + flame * (warm * .55 + .05) * (fl - .45);
  float far = smoothstep(.62, .05, d);
  float mist = fbm(vec2(s.x * 2.6 - t * .07, s.y * 3.4 + t * .02)) * fbm(vec2(s.x * 1.7 + t * .05 + 9., s.y * 2.2));
  col = mix(col, vec3(.55, .66, .74), fog * far * smoothstep(.16, .52, mist) * .55);
  if (kind > .5) {                                    // 1 snow, 2 rain, 3 embers: two far layers, hidden by what is near
    vec2 q = vec2(uv.x, uv.y * asp); float a = 0.; vec3 tint = vec3(.90, .95, 1.);
    if (kind < 1.5) a = specks(q + cam * .3, .050, .13, .10, 1., .35) * .8 + specks(q + cam * .6 + 3., .085, .20, .16, 1., .45);
    else if (kind < 2.5) { a = specks(q, .034, .14, .12, 9., .40) * .45 + specks(q + 5., .05, .16, .12, 11., .45) * .55; tint = vec3(.75, .84, .92); }
    else { a = specks(q, .10, -.045, .08, 1., .72) * (.6 + .4 * sin(t * 5. + q.x * 40.)) + specks(q + 4., .07, -.03, -.05, 1., .80) * .6; tint = vec3(1., .66, .28); }
    col = mix(col, tint, a * mix(.15, 1., far) * fall);
  }
  gl_FragColor = vec4(col, 1.);
}`;

let cv, gl, U, off = false, tex = new Map();
function setup() {
  cv = document.createElement('canvas'); cv.width = GW; cv.height = GH;
  gl = cv.getContext('webgl', { preserveDrawingBuffer: true, antialias: false });
  if (!gl) { off = true; return false; }
  const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; };
  const p = gl.createProgram(); gl.attachShader(p, sh(gl.VERTEX_SHADER, VERT)); gl.attachShader(p, sh(gl.FRAGMENT_SHADER, FRAG)); gl.linkProgram(p); gl.useProgram(p);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
  const a = gl.getAttribLocation(p, 'a'); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0);
  U = Object.fromEntries(['img', 'dep', 'cover', 'cam', 'zoom', 'dolly', 'focus', 'roll', 't', 'water', 'fog', 'flame', 'fall', 'kind'].map((n) => [n, gl.getUniformLocation(p, n)]));
  gl.uniform1i(U.img, 0); gl.uniform1i(U.dep, 1); gl.viewport(0, 0, GW, GH); return true;
}
function bind(unit, im) {
  gl.activeTexture(gl.TEXTURE0 + unit);
  if (!tex.has(im)) {
    const x = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, x); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, im);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    tex.set(im, x);
  }
  gl.bindTexture(gl.TEXTURE_2D, tex.get(im));
}
/** What should be alive in this picture, read from its description. */
export function liveliness(art, fx) {
  if (fx === 'auto') fx = /\b(snow|blizzard|avalanche|arctic|ice storm)/i.test(art) ? 'snow' : /\b(rain|storm|hurricane|downpour)/i.test(art) ? 'rain' : /\b(fire|flames?|lava|ember|volcano|burning)/i.test(art) ? 'embers' : 'dust';
  const has = (re) => re.test(art);
  return {
    water: has(/\b(sea|ocean|water|river|lake|waves?|flood|harbou?r)\b/i) ? 1 : 0, rock: has(/\b(boat|ship|raft|kayak|canoe|rowing)\b/i) ? 1 : 0,
    flame: has(/\b(fire|flame|candle|lantern|lamp|torch|ember|lava|burning)/i) ? 1 : 0.35, fog: has(/\b(indoors|inside|room)\b/i) ? 0.35 : 0.9,
    kind: { snow: 1, rain: 2, embers: 3 }[fx] || 0,
  };
}
const PATH = {   // camera path: [dolly from, to, x from, to, y from, to]
  in: [0.00, 0.34, -0.012, 0.014, 0.010, -0.012], out: [0.34, 0.02, 0.014, -0.012, -0.012, 0.010], left: [0.10, 0.20, 0.042, -0.042, 0, 0],
  right: [0.10, 0.20, -0.042, 0.042, 0, 0], up: [0.08, 0.22, 0, 0, -0.055, 0.045], down: [0.08, 0.22, 0, 0, 0.055, -0.045],
};
/** Draw picture `im` with its depth `dm` at progress k (0..1). Returns the canvas to copy, or null without WebGL. */
export function scene3d(im, dm, move, k, t, live, shake = 0) {
  if (off || (!gl && !setup())) return null;
  const m = PATH[move] || PATH.in, e = k * k * (3 - 2 * k) * 0.45 + k * 0.55, mix = (a, b) => a + (b - a) * e;
  const s = Math.max(W / im.width, H / im.height);
  bind(0, im); bind(1, dm);
  gl.uniform2f(U.cover, W / (im.width * s), H / (im.height * s));
  gl.uniform2f(U.cam, mix(m[2], m[3]) + Math.sin(t * 0.9) * 0.004 + Math.sin(t * 41) * 0.010 * shake, mix(m[4], m[5]) + Math.sin(t * 0.7 + 1) * 0.004 + live.rock * Math.sin(t * 1.25) * 0.016 + Math.cos(t * 37) * 0.010 * shake);
  const d = mix(m[0], m[1]);
  gl.uniform1f(U.dolly, d); gl.uniform1f(U.zoom, 1.07 + d * 0.16 + 0.02 * live.rock + 0.03 * shake); gl.uniform1f(U.focus, 0.28);
  gl.uniform1f(U.roll, live.rock * Math.sin(t * 1.25 + 0.8) * 0.022 + Math.sin(t * 0.5) * 0.002 + Math.sin(t * 33) * 0.006 * shake);
  gl.uniform1f(U.t, t); for (const n of ['water', 'fog', 'flame', 'kind']) gl.uniform1f(U[n], live[n]); gl.uniform1f(U.fall, 1);
  gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
  return cv;
}
