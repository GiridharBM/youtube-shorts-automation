// Frame-exact capture of the kids 2.5D three.js renderer. No video API.
//   node capture3d.mjs check
//   node capture3d.mjs video --out chunk.mp4 --start 0 --end 120 --fps 12 --q 0.8
// WEB3D_ROOT overrides the served web3d directory.
import { spawn } from 'node:child_process';
import http from 'node:http';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(process.env.WEB3D_ROOT || path.join(HERE, 'web3d'));
const argv = process.argv.slice(2);
const mode = argv[0] || 'check';
const args = {};
for (let i = 1; i < argv.length; i += 2) args[argv[i].replace(/^--/, '')] = argv[i + 1];
const FPS = +(args.fps || 12);
const Q = +(args.q || 0.8);
const START = +(args.start || 0);
const END = +(args.end || 0);

const CHROME = [
  process.env.CHROME, '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable',
  '/usr/bin/chromium', '/usr/bin/chromium-browser'
].find(p => p && fs.existsSync(p));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json' };

function serve() {
  return new Promise(res => {
    const srv = http.createServer((req, r) => {
      const u = decodeURIComponent(req.url.split('?')[0]);
      const f = path.join(ROOT, u === '/' ? 'index.html' : u);
      if (!f.startsWith(ROOT) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); r.end(); return; }
      r.writeHead(200, { 'Content-Type': MIME[path.extname(f)] || 'application/octet-stream', 'Cache-Control': 'no-store' });
      fs.createReadStream(f).pipe(r);
    });
    srv.listen(0, '127.0.0.1', () => res(srv));
  });
}

async function openPage(port) {
  if (!CHROME) throw new Error('Chrome not found');
  const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'k3d-chrome-'));
  const chrome = spawn(CHROME, [
    '--headless=new', '--remote-debugging-port=0', `--user-data-dir=${prof}`,
    '--no-first-run', '--no-default-browser-check', '--hide-scrollbars',
    '--window-size=1920,1080', '--force-device-scale-factor=1',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding',
    '--disable-dev-shm-usage', '--ignore-gpu-blocklist',
    ...(process.env.SOFTWARE_GL === '1' ? ['--enable-unsafe-swiftshader', '--use-angle=swiftshader'] : []),
    ...(process.getuid?.() === 0 ? ['--no-sandbox'] : []), 'about:blank'
  ], { stdio: 'ignore' });
  let dbg;
  for (let i = 0; i < 300 && !dbg; i++) {
    try { dbg = fs.readFileSync(path.join(prof, 'DevToolsActivePort'), 'utf8').split('\n')[0].trim(); }
    catch { await sleep(100); }
  }
  if (!dbg) throw new Error('Chrome did not start');
  const url = `http://127.0.0.1:${port}/index.html?capture=1&shadow=1024&res=1&aa=0`;
  const r = await fetch(`http://127.0.0.1:${dbg}/json/new?${encodeURIComponent(url)}`, { method: 'PUT' });
  const target = await r.json();
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.onopen = res; ws.onerror = rej; });
  let id = 0; const pend = new Map(), logs = [];
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.id && pend.has(m.id)) {
      const p = pend.get(m.id); pend.delete(m.id);
      m.error ? p.rej(new Error(m.error.message)) : p.res(m.result);
    } else if (m.method === 'Runtime.exceptionThrown') {
      logs.push('EXCEPTION ' + (m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text));
    } else if (m.method === 'Runtime.consoleAPICalled') {
      logs.push(`${m.params.type.toUpperCase()} ` + m.params.args.map(a => a.value ?? a.description).join(' '));
    } else if (m.method === 'Network.loadingFailed') {
      logs.push('NETWORK ' + (m.params.errorText || 'failed'));
    } else if (m.method === 'Network.responseReceived' && m.params.response.status >= 400) {
      logs.push('HTTP ' + m.params.response.status + ' ' + m.params.response.url);
    }
  };
  const send = (method, params = {}) => new Promise((res, rej) => {
    const i = ++id; pend.set(i, { res, rej }); ws.send(JSON.stringify({ id: i, method, params }));
  });
  const ev = async expr => {
    const x = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true });
    if (x.exceptionDetails) throw new Error(x.exceptionDetails.exception?.description || x.exceptionDetails.text);
    return x.result.value;
  };
  await send('Runtime.enable');
  await send('Network.enable');
  for (let i = 0; ; i++) {
    const st = await ev('window.K3D ? (K3D.bootError ? "ERR:" + K3D.bootError : K3D.ready) : false').catch(() => false);
    if (st === true) break;
    if (typeof st === 'string') throw new Error(`boot failed: ${st}\n${logs.join('\n')}`);
    if (i > 300) {
      const diag = await ev('JSON.stringify({k3d:!!window.K3D, three:!!window.__THREE__, resources:performance.getEntriesByType("resource").map(r=>r.name)})').catch(e => String(e));
      throw new Error(`boot timeout\n${logs.join('\n')}\nDIAG ${diag}`);
    }
    await sleep(100);
  }
  const close = () => {
    try { ws.close(); } catch {}
    chrome.kill('SIGKILL');
    setTimeout(() => { try { fs.rmSync(prof, { recursive: true, force: true }); } catch {} }, 300);
  };
  return { ev, logs, close };
}

const srv = await serve();
const port = srv.address().port;
let P;
try { P = await openPage(port); }
catch (e) { console.error('k3d boot error:', e.message); srv.close(); process.exit(1); }

try {
  const dur = await P.ev('K3D.duration()');
  if (mode === 'check') {
    console.log(`duration ${dur.toFixed(2)} s, ${(await P.ev('K3D.shots()')).length} beats`);
  } else if (mode === 'video') {
    const out = path.resolve(args.out || 'build/visual.mp4');
    const start = Math.max(0, START);
    const end = Math.min(END || dur, dur);
    if (start >= end) { console.log(`skip chunk ${start}-${END} (past duration ${dur.toFixed(2)})`); }
    else {
      fs.mkdirSync(path.dirname(out), { recursive: true });
      const n = Math.max(1, Math.round((end - start) * FPS));
      const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', String(FPS), '-i', '-',
        '-an', '-c:v', 'libx264', '-preset', 'ultrafast', '-crf', '26', '-pix_fmt', 'yuv420p', out],
        { stdio: ['pipe', 'inherit', 'inherit'] });
      const t0 = Date.now();
      for (let i = 0; i < n; i++) {
        const url = await P.ev(`K3D.frame(${start + i / FPS}, ${Q})`);
        const b = Buffer.from(url.slice(url.indexOf(',') + 1), 'base64');
        if (!ff.stdin.write(b)) await new Promise(r => ff.stdin.once('drain', r));
        if (i % 120 === 0) console.log(`chunk ${start}-${end}: ${i}/${n} frames, ${((Date.now() - t0) / 1000).toFixed(0)}s`);
      }
      ff.stdin.end();
      const code = await new Promise(r => ff.on('close', r));
      if (code) throw new Error(`ffmpeg exited ${code}`);
      console.log(`chunk ${out}: ${n} frames at ${FPS}fps in ${((Date.now() - t0) / 1000).toFixed(0)}s`);
    }
  } else {
    console.log('modes: check | video');
  }
} catch (e) {
  console.error('k3d error:', e.message);
  process.exitCode = 1;
} finally {
  P.close(); srv.close();
}
