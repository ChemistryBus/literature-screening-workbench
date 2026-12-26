// HTML / SVG → PNG（Chrome headless），按页面的完整高度截图。用法: node svg2png.mjs <in.svg|in.html> <out.png> [宽]
import { spawn } from 'node:child_process'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { pathToFileURL } from 'node:url';
const [inp, outp, w, h] = process.argv.slice(2);
if (!inp || !outp) { console.error('用法: node svg2png.mjs <in.svg> <out.png> [宽] [高]'); process.exit(2); }
const port = 9700 + Math.floor(Math.random() * 200), prof = fs.mkdtempSync(path.join(os.tmpdir(), 'zc_svg_'));
const chrome = spawn((process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'), ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, `--window-size=${w || 1500},${h || 730}`, '--hide-scrollbars', '--force-device-scale-factor=1', pathToFileURL(path.resolve(inp)).href], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
try {
  let list; for (let i = 0; i < 40; i++) { try { list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json(); if (list.find(t => t.type === 'page')) break; } catch (e) {} await sleep(200); }
  const ws = new WebSocket(list.find(t => t.type === 'page').webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
  let seq = 0; const pend = new Map(); ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } };
  const send = (m, p = {}) => new Promise(r => { const id = ++seq; pend.set(id, r); ws.send(JSON.stringify({ id, method: m, params: p })); });
  await sleep(500); const shot = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true });
  fs.writeFileSync(outp, Buffer.from(shot.result.data, 'base64')); console.log('png', outp);
} finally { try { chrome.kill('SIGKILL'); } catch (e) {} await sleep(300); try { fs.rmSync(prof, { recursive: true, force: true }); } catch (e) {} }
