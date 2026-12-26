// 通用截图：解锁（口令来自 config 或测试配置）→ 选身份 → 可选跳到编号 / 填搜索框 / 切到某个页面 → 截图
// 用法: node shot_generic.mjs <html> <config.json> <out.png> [编号] [搜索关键词] [页面 review|ops|guide|design|cmp]
// 一次性临时浏览器配置，不碰用户自己的 Chrome。
import { spawn } from 'node:child_process';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { pathToFileURL } from 'node:url';
const [html, cfgPath, outPng, no, kw, page] = process.argv.slice(2);
if (!html || !cfgPath || !outPng) { console.error('用法: node shot_generic.mjs <html> <config.json> <out.png> [编号] [搜索词] [页面]'); process.exit(2); }
const C = JSON.parse(fs.readFileSync(cfgPath, 'utf-8'));
const PORT = 9800 + Math.floor(Math.random() * 300), profile = fs.mkdtempSync(path.join(os.tmpdir(), 'zc_shot_'));
const chrome = spawn((process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'), ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`, '--window-size=1440,1000', '--no-first-run', pathToFileURL(path.resolve(html)).href], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
try {
  let list; for (let i = 0; i < 40; i++) { try { list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json(); if (list.find(t => t.type === 'page')) break; } catch (e) {} await sleep(250); }
  const ws = new WebSocket(list.find(t => t.type === 'page').webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
  let seq = 0; const pend = new Map(); ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } };
  const send = (method, params = {}) => new Promise(r => { const id = ++seq; pend.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
  const ev = async expr => (await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true })).result.result.value;
  await sleep(800);
  await ev(`(()=>{const i=document.querySelector('input[type=password]');i.value=${JSON.stringify(C.password)};i.form?i.form.requestSubmit():[...document.querySelectorAll('button')].find(b=>/解锁/.test(b.textContent)).click()})()`);
  await sleep(500);
  await ev(`setWho(${JSON.stringify(C.reviewerA || (C.reviewers || [{ name: '复核人甲' }])[0].name)})`); await sleep(300);
  if (page) await ev(`showPage(${JSON.stringify(page)})`); await sleep(400);
  if (no) await ev(`jumpTo('${no}')`); await sleep(400);
  if (kw) { await ev(`document.getElementById('search').value=${JSON.stringify(kw)};renderList()`); await sleep(300); }
  const shot = await send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(outPng, Buffer.from(shot.result.data, 'base64'));
  console.log('saved', outPng, '| errors:', await ev(`window.__errs?window.__errs.length:0`));
} finally { try { ws && ws.close(); } catch (e) {} chrome.kill('SIGKILL'); await sleep(400); try { fs.rmSync(profile, { recursive: true, force: true }); } catch (e) {} }
