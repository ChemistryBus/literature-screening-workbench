// 双人端到端演示测试（小池子版），两个子命令分两个独立进程跑：
//   node e2e_demo.mjs judge  <html> <config.json> <甲|乙> <CSV输出路径>
//       → 该复核人逐条判定（pick/pickCode/saveAndNext）→ exportCSV 真实产物捕获 → 写出 CSV
//   node e2e_demo.mjs compare <html> <config.json> <对方CSV> <输出目录>
//       → 打开一致性复核页，通过真实文件输入导入对方 CSV → 页面给出 κ → 刷新后本机判定保持
// 说明：一次性临时 Chrome 配置；输出目录必须在项目外。
import { spawn } from 'node:child_process';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { pathToFileURL } from 'node:url';
const [cmd, html, cfgPath, arg4, arg5] = process.argv.slice(2);
if (!cmd || !html || !cfgPath) { console.error('用法见文件头'); process.exit(2); }
const C = JSON.parse(fs.readFileSync(cfgPath, 'utf-8'));
const PORT = 9800 + Math.floor(Math.random() * 300);
let out = []; const rec = (name, ok, info = '') => { out.push({ name, ok }); console.log((ok ? '✓ ' : '✗ ') + name + (info ? '  — ' + String(info).slice(0, 90) : '')); };

let ID_LIST = null;   // 页面实际编号（支持空号），由 connect 后从 DATA 读取
function planFor(who) {
  const codes = C.codes, plan = {};
  const ids = ID_LIST || Array.from({ length: C.n_records }, (_, i) => C.id_prefix + String(i + 1).padStart(3, '0'));
  for (let i = 0; i < ids.length; i++) {
    const no = ids[i];
    const m = i % 5;
    const a = m === 0 ? '纳入' : m === 1 ? '待定' : '排除';
    let d;
    if (who === 'A') d = { decision: a, code: a === '排除' ? codes[i % codes.length].id : undefined };
    else {
      let b = a;
      if (i === 2) b = a === '排除' ? '纳入' : '排除';   // 主决策分歧 1 条
      d = { decision: b, code: b === '排除' ? codes[(i + (i % 3 === 0 ? 1 : 0)) % codes.length].id : undefined };
    }
    plan[no] = d;
  }
  return plan;
}

async function connect(chrome, profile, sleep) {
  let list; for (let i = 0; i < 40; i++) { try { list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json(); if (list.find(t => t.type === 'page')) break; } catch (e) {} await sleep(250); }
  if (!list || !list.find(t => t.type === 'page')) throw new Error('DevTools 端口未就绪');
  const ws = new WebSocket(list.find(t => t.type === 'page').webSocketDebuggerUrl);
  await new Promise((r, rej) => { const to = setTimeout(() => rej(new Error('WS 建立超时')), 15000); ws.onopen = () => { clearTimeout(to); r(); }; ws.onerror = () => { clearTimeout(to); rej(new Error('WS 错误')); }; });
  let seq = 0; const pend = new Map(); ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } };
  const send = (method, params = {}) => new Promise((r, rej) => { const id = ++seq; pend.set(id, r); ws.send(JSON.stringify({ id, method, params })); setTimeout(() => { if (pend.has(id)) { pend.delete(id); rej(new Error('CDP 超时: ' + method)); } }, 15000); });
  const ev = async expr => { const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true }); if (r.result.exceptionDetails) throw new Error(r.result.exceptionDetails.exception.description); return r.result.result.value; };
  globalThis.__send = send;
  return { send, ev };
}

const sleep = ms => new Promise(r => setTimeout(r, ms));
// 持久化 profile（放在输出目录下）：judge 与 compare 复用同一"电脑"，乙的判定才能在 compare 里还在
const profileRoot = path.join(cmd === 'compare' ? arg5 : path.dirname(arg5), 'drb_e2e_profiles');   // judge 取 CSV 输出路径所在目录（arg4 是身份 A/B，不是路径）
for (const d of [path.dirname(arg5), ...(cmd === 'compare' ? [arg5] : [])]) { try { fs.mkdirSync(d, { recursive: true }); } catch (_) {} }   // 输出目录不存在就建（原来要求先手工建好）
fs.mkdirSync(profileRoot, { recursive: true });
const profileOwner = cmd === 'compare' ? 'B' : (arg4 || 'A');
const profile = path.join(profileRoot, 'profile_' + profileOwner);
if (cmd === 'judge') fs.rmSync(profile, { recursive: true, force: true });   // 只有判定会话先清，compare 沿用同一台"电脑"
fs.mkdirSync(profile, { recursive: true });
const chrome = spawn((process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'), ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`, '--window-size=1440,1000', '--no-first-run', pathToFileURL(path.resolve(html)).href], { stdio: 'ignore' });
try {
  const { send, ev } = await connect(chrome, profile, sleep);
  await sleep(800);
  ID_LIST = await ev(`DATA.map(r=>r.no)`);
  if (cmd === 'judge') {
    const who = arg4, csvOut = arg5;
    await ev(`setWho(${JSON.stringify(who === 'A' ? C.reviewerA : C.reviewerB)})`); await sleep(300);
    await ev(`setQueue('all');setFilter('all',document.querySelector('.chip[data-f="all"]'))`); await sleep(150);
    const plan = planFor(who);
    for (const [no, d] of Object.entries(plan)) {
      await ev(`jumpTo('${no}')`);
      await ev(`pick('${d.decision}')`);
      if (d.code) await ev(`pickCode('${d.code}')`);
      await ev(`saveAndNext()`);
    }
    rec(`${who}：全部判完`, (await ev(`countDone()`)) === ID_LIST.length, String(await ev(`countDone()`)));
    await ev(`window.confirm=()=>true;window.alert=()=>{}`);   // 导出确认框在 headless 下默认被拒
    await ev(`HTMLAnchorElement.prototype.click=function(){}; window.__csv=null;const _o=URL.createObjectURL;URL.createObjectURL=b=>{b.text().then(x=>{window.__csv=x});return _o(b)};`);   // 拦住 <a>.click()：否则 headless Chrome 会把 CSV 真下载到 ~/Downloads
    await ev(`exportCSV()`);
    let csv = null; for (let i = 0; i < 20 && !csv; i++) { await sleep(150); csv = await ev(`window.__csv`); }
    rec(`${who}：导出 CSV 行数 = 记录数+表头`, !!csv && csv.trim().split('\n').length === ID_LIST.length + 1, String(csv ? csv.trim().split('\n').length - 1 : 0) + ' 行');
    fs.writeFileSync(csvOut, csv, 'utf-8');
    console.log('CSV=' + csvOut);
  } else if (cmd === 'compare') {
    const peerCsv = arg4, outDir = arg5;
    await ev(`window.confirm=()=>true;window.alert=()=>{}`);
    // 本会话内先复现乙的判定（compare 模拟"乙在自己电脑上导入甲的文件"）
    await ev(`setWho('${C.reviewerB}')`); await sleep(300);
    await ev(`setQueue('all');setFilter('all',document.querySelector('.chip[data-f="all"]'))`); await sleep(150);
    for (const [no, d] of Object.entries(planFor('B'))) {
      await ev(`jumpTo('${no}')`);
      await ev(`pick('${d.decision}')`);
      if (d.code) await ev(`pickCode('${d.code}')`);
      await ev(`saveAndNext()`);
    }
    rec('乙：本会话判完', (await ev(`countDone()`)) === ID_LIST.length, String(await ev(`countDone()`)));
    // 口令门：demo 口令来自 config（真实项目的口令不进任何测试文件，config 里的明文口令不入库）
    await ev(`(()=>{const i=document.querySelector('input[type=password]');i.value=${JSON.stringify(C.password)};i.form?i.form.requestSubmit():[...document.querySelectorAll('button')].find(b=>/解锁/.test(b.textContent)).click()})()`);
    await sleep(500);
    await ev(`setWho('${C.reviewerB}')`); await sleep(300);
    await ev(`showPage('cmp')`); await sleep(200);
    await send('DOM.enable', {});
    const doc = await send('DOM.getDocument', {});
    const root = doc && doc.result && doc.result.root;
    if (!root) throw new Error('DOM.getDocument 未返回 root');
    const node = await send('DOM.querySelector', { nodeId: root.nodeId, selector: '#peerFile' });
    const nodeId = node && node.result && node.result.nodeId;
    if (!nodeId) throw new Error('未找到 #peerFile 输入框');
    await send('DOM.setFileInputFiles', { files: [path.resolve(peerCsv)], nodeId });
    await sleep(900);
    const cmpTxt = await ev(`document.getElementById('comparePage').textContent.replace(/\\s+/g,'')`);
    rec('一致性页给出 κ', /κ/.test(cmpTxt), cmpTxt.slice(0, 60));
    const kb = await ev(`document.getElementById('kappaBox') ? document.getElementById('kappaBox').textContent : ''`);
    const kappaPage = (kb.match(/([\-−]?\d+\.\d+)/) || [])[1] || '';   // κ 数值（框内数字在最前）
    await send('Page.reload', {}); await sleep(900);
    await ev(`(()=>{const i=document.querySelector('input[type=password]');i.value=${JSON.stringify(C.password)};i.form?i.form.requestSubmit():[...document.querySelectorAll('button')].find(b=>/解锁/.test(b.textContent)).click()})()`);
    await sleep(600);
    rec('乙：刷新后已判条数保持', (await ev(`countDone()`)) === ID_LIST.length, String(await ev(`countDone()`)));
    // 乙也真实导出一份自己的 CSV（供独立合并脚本对账）
    await ev(`HTMLAnchorElement.prototype.click=function(){}; window.__csv=null;const _o=URL.createObjectURL;URL.createObjectURL=b=>{b.text().then(x=>{window.__csv=x});return _o(b)};`);   // 拦住 <a>.click()：否则 headless Chrome 会把 CSV 真下载到 ~/Downloads
    await ev(`exportCSV()`);
    let bcsv = null; for (let i = 0; i < 20 && !bcsv; i++) { await sleep(150); bcsv = await ev(`window.__csv`); }
    fs.writeFileSync(path.join(outDir, 'compare_B_export.csv'), bcsv, 'utf-8');
    fs.writeFileSync(path.join(outDir, 'compare_result.txt'), 'KAPPA_PAGE=' + (kappaPage || '未读到'), 'utf-8');
    console.log('KAPPA_PAGE=' + (kappaPage || '未读到'));
  } else { console.error('未知子命令'); process.exit(2); }
} catch (e) { rec('执行中断', false, String(e.message).slice(0, 200)); }
finally {
  try { if (globalThis.__send) { await Promise.race([globalThis.__send('Browser.close', {}), sleep(2000)]); } } catch (e) {}
  await sleep(700);                       // 等 localStorage 落盘
  try { chrome.kill('SIGKILL'); } catch (e) {}
  if (cmd === 'compare') try { fs.rmSync(profileRoot, { recursive: true, force: true }); } catch (e) {}   // 对比完成后清掉临时浏览器配置（判定阶段的配置 compare 还要用）
}
const pass = out.filter(o => o.ok).length; console.log(`===== 合计 ${pass}/${out.length} 通过 =====`);
if (pass !== out.length) process.exit(1);
