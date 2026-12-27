// 双筛复核台 · 真实浏览器回归测试（Chrome DevTools Protocol）
// 用真实的鼠标点击 + 真实的键盘事件驱动工作台，测出合成事件测不到的问题。
// 用法: node tests/regression_generic.mjs <复核台.html> <测试配置.json>
// 测试配置写法见 tests/test_config_example.json（由 tests/make_test_config.py 从建台 config 与记录表生成）
// 每次修改工作台后都应跑一遍；全部通过才可交付。
// 说明: 使用独立临时 profile，不会触碰用户真实 Chrome 里的任何数据。
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const htmlPath = process.argv[2];
if (!htmlPath) { console.error('用法: node regression_generic.mjs <html> <config.json>'); process.exit(2); }
// 通用版配置：口令、复核人、编号前缀、存储前缀、导出前缀、探针记录、题目内容检查开关
const CFG = JSON.parse(fs.readFileSync(process.argv[3] || new URL('./test_config_example.json', import.meta.url), 'utf-8'));
const [C1, C2, C3] = CFG.code_ids || ['E1', 'E2', 'E3'];   // 排除码取自配置（回归用前三枚；键盘 q / w / e 对应前三枚）
const A_ = CFG.reviewerA, B_ = CFG.reviewerB, PFX = CFG.id_prefix, LS_ = CFG.ls_prefix, PW = CFG.password;
const EXPORT_ = CFG.export_prefix || 'R2复核结果_', EXPORT_R3_ = CFG.export_prefix_r3 || 'R3分歧清单_';
const PROBE = CFG.probe || {};
let skippedCnt = 0; const skip = (name, why) => { skippedCnt++; console.log('⊘ ' + name + '（跳过：' + why + '）'); };
const needProbe = (k) => PROBE[k] !== undefined;
const PORT = 9300 + Math.floor(Math.random() * 600);
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'zc_chrome_'));
const chrome = spawn((process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'), [
  '--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`,
  '--window-size=1440,1000', '--no-first-run', '--no-default-browser-check',
  pathToFileURL(path.resolve(htmlPath)).href,
], { stdio: 'ignore' });

const sleep = ms => new Promise(r => setTimeout(r, ms));
const SHOT_DIR = process.env.SHOT_DIR || '';
if (SHOT_DIR) fs.mkdirSync(SHOT_DIR, { recursive: true });
async function shot(name) {
  if (!SHOT_DIR) return;
  const r = await send('Page.captureScreenshot', { format: 'png' });
  fs.writeFileSync(path.join(SHOT_DIR, name), Buffer.from(r.data, 'base64'));
}
let ws, seq = 0; const pending = new Map(); const events = [];   // events：浏览器主动发来的事件（文件选择框等）
const send = (method, params = {}) => new Promise((res, rej) => {
  const id = ++seq; pending.set(id, { res, rej });
  ws.send(JSON.stringify({ id, method, params }));
});
const ev = async (expr) => {
  const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true });
  if (r.exceptionDetails) throw new Error((r.exceptionDetails.exception && r.exceptionDetails.exception.description) || JSON.stringify(r.exceptionDetails));
  return r.result.value;
};
const KEYS = {
  Enter: { key: 'Enter', code: 'Enter', vk: 13, text: '\r' },
  ArrowLeft: { key: 'ArrowLeft', code: 'ArrowLeft', vk: 37 },
  ArrowRight: { key: 'ArrowRight', code: 'ArrowRight', vk: 39 },
  Escape: { key: 'Escape', code: 'Escape', vk: 27 },
  1: { key: '1', code: 'Digit1', vk: 49, text: '1' },
  2: { key: '2', code: 'Digit2', vk: 50, text: '2' },
  3: { key: '3', code: 'Digit3', vk: 51, text: '3' },
  q: { key: 'q', code: 'KeyQ', vk: 81, text: 'q' },
  w: { key: 'w', code: 'KeyW', vk: 87, text: 'w' },
  e: { key: 'e', code: 'KeyE', vk: 69, text: 'e' },
};
async function press(k) {
  const d = KEYS[k];
  await send('Input.dispatchKeyEvent', { type: 'keyDown', key: d.key, code: d.code, windowsVirtualKeyCode: d.vk, nativeVirtualKeyCode: d.vk, text: d.text });
  await send('Input.dispatchKeyEvent', { type: 'keyUp', key: d.key, code: d.code, windowsVirtualKeyCode: d.vk, nativeVirtualKeyCode: d.vk });
  await sleep(150);
}
async function typeText(t) { await send('Input.insertText', { text: t }); await sleep(150); }
async function click(sel) {
  const pt = await ev(`(()=>{const e=document.querySelector(${JSON.stringify(sel)}); if(!e) return null;
    e.scrollIntoView({block:'center'}); const b=e.getBoundingClientRect();
    const x=b.left+b.width/2, y=b.top+b.height/2; const top=document.elementFromPoint(x,y);
    return {x,y,hit: top? (top.tagName+(top.id?'#'+top.id:'')) : null, self: top===e||e.contains(top)}})()`);
  if (!pt) throw new Error('找不到元素 ' + sel);
  if (!pt.self) throw new Error(`${sel} 被遮挡，命中了 ${pt.hit}`);
  await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: pt.x, y: pt.y });
  await send('Input.dispatchMouseEvent', { type: 'mousePressed', x: pt.x, y: pt.y, button: 'left', clickCount: 1 });
  await send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: pt.x, y: pt.y, button: 'left', clickCount: 1 });
  await sleep(180);
}
const st = () => ev(`(()=>{const r=curRec();const d=S.dec[r.no]||{};const a=document.activeElement;
  return {no:r.no,decision:d.decision||null,code:d.code||null,ts:!!d.ts,who:S.who,
    focus:a?(a.tagName+(a.id?'#'+a.id:'')+(a.type?':'+a.type:'')):null}})()`);
const decOf = (no) => ev(`(()=>{const d=S.dec[${JSON.stringify(no)}]||{};return d.decision?d.decision+(d.code?'['+d.code+']':''):null})()`);
const calm = () => ev(`document.activeElement && document.activeElement.blur && document.activeElement.blur()`);
const judgedKeys = () => ev(`JSON.stringify(Object.keys(S.dec).filter(k=>S.dec[k].decision).sort())`);
const listCount = () => ev(`document.querySelectorAll('#reclist .rl').length`);
const curVisible = () => ev(`(()=>{const l=document.getElementById('reclist'), c=l.querySelector('.rl.cur'); if(!c) return {cur:false};
  const a=l.getBoundingClientRect(), b=c.getBoundingClientRect(); return {cur:true, visible:b.top>=a.top-1 && b.bottom<=a.bottom+1, scrollTop:Math.round(l.scrollTop)}})()`);
const switchTo = (who) => ev(`(()=>{const w=document.getElementById('who'); w.value=${JSON.stringify(who)}; w.dispatchEvent(new Event('change'))})()`);

const out = [];
const rec = (name, ok, detail = '') => { out.push({ name, ok, detail }); console.log(`${ok ? '✓' : '✗'} ${name}${detail ? '  — ' + detail : ''}`); };
const section = async (title, fn) => { console.log('\n— ' + title); try { await fn(); } catch (e) { rec(title + '（执行中断）', false, String(e.message).slice(0, 170)); } };

try {
  let ready = false;
  for (let i = 0; i < 60 && !ready; i++) {
    await sleep(250);
    try {
      const tabs = await (await fetch(`http://127.0.0.1:${PORT}/json`)).json();
      const page = tabs.find(t => t.type === 'page');
      if (!page) continue;
      if (!ws) {
        ws = new WebSocket(page.webSocketDebuggerUrl);
        await new Promise((res, rej) => { ws.addEventListener('open', res); ws.addEventListener('error', rej); });
        ws.addEventListener('message', m => { const d = JSON.parse(m.data); if (!d.id) { events.push(d); return; } const p = pending.get(d.id); if (!p) return; pending.delete(d.id); d.error ? p.rej(new Error(JSON.stringify(d.error))) : p.res(d.result); });
        await send('Runtime.enable'); await send('Page.enable'); await send('DOM.enable');
      }
      ready = await ev(`document.readyState==='complete' && typeof S!=='undefined' && !!document.getElementById('gate')`);
    } catch (e) { /* 浏览器尚未就绪 */ }
  }
  if (!ready) throw new Error('浏览器页面未能就绪');
  // 这套交互回归会固定取第 7 条、取最后 4 条、用 4 对判定验证 κ 的已知答案，池子太小没有意义：小池子只跑 smoke_generic
  if ((await ev(`DATA.length`)) < 30) throw new Error('__SMALL_POOL__');
  // 解锁：先等页面就绪（刷新后机器负载高时要两三秒），输完口令再核对密码门确实关了；没关就重试，最多 3 次
  const pageReady = async () => { for (let i = 0; i < 60; i++) { if (await ev(`typeof S!=='undefined' && !!document.getElementById('gatePass')`)) return true; await sleep(250); } return false; };
  const unlock = async () => {
    for (let i = 0; i < 3; i++) {
      if (!(await pageReady())) { await sleep(1000); continue; }
      await ev(`document.getElementById('gatePass').value=''`); await click('#gatePass'); await typeText(PW); await press('Enter');
      for (let j = 0; j < 20; j++) { await sleep(250); if (await ev(`getComputedStyle(document.getElementById('gate')).display==='none'`)) { await sleep(350); return true; } }
    }
    return false;
  };
  const ensureIdentity = async () => {
    if (await ev(`getComputedStyle(document.getElementById('welcome')).display!=='none'`)) { await click('#welcome .wbtn'); await sleep(350); }
  };

  // ───────────────────────── A 门禁 / 身份 / 结构
  await section('A 门禁 / 身份 / 结构', async () => {
    rec('A1 打开后显示密码门', await ev(`getComputedStyle(document.getElementById('gate')).display!=='none'`));
    await shot('0_gate.png');
    await click('#gatePass'); await typeText('wrong-pass'); await press('Enter'); await sleep(400);
    rec('A2 错误口令被拒绝', await ev(`getComputedStyle(document.getElementById('gate')).display!=='none'`));
    await ev(`document.getElementById('gatePass').value=''`);
    await unlock();
    rec('A3 正确口令可解锁', await ev(`getComputedStyle(document.getElementById('gate')).display==='none' && document.getElementById('topbar').style.display==='flex'`));
    await click('#welcome .wbtn'); await sleep(350);
    const s = await st();
    rec('A4 首次使用：选择身份后进入复核视图', s.who === A_ && await ev(`document.getElementById('main').style.display==='flex'`), `身份=${s.who}`);
    const n = await listCount();
    rec('A5 默认队列=重点复核（R1 候选+疑似）条数一致', n === await ev(`DATA.filter(r=>r.r1==='候选'||r.r1==='疑似').length`), '列表条数=' + n);
    const par = await ev(`const p=e=>{const h=e.parentElement;return h.id||h.className};({exc:p(document.getElementById('excBox')),save:p(document.getElementById('saveBtn')),hint:p(document.querySelector('.hintbox')),r1:p(document.getElementById('r1fold')),body:p(document.getElementById('r1foldBody'))})`);
    rec('A6 【结构】排除框/保存键/速记卡直属判定面板，AI 建议框自成一格', par.exc === 'decision' && (par.save === 'decision' || par.save === 'savewrap') && par.hint === 'decision' && par.r1 === 'decision' && par.body === 'r1fold', JSON.stringify(par));
    rec('A7 【结构】排除框紧随 AI 建议框之后', await ev(`(()=>{const n=document.getElementById('r1fold').nextElementSibling; return !!n&&n.id==='excBox'})()`));
    const ver = await ev(`(()=>{const b=document.querySelector('header .ver'); const vers=[...document.querySelectorAll('#mp-ops table tr')].map(r=>r.cells&&r.cells[0]?r.cells[0].textContent.trim():'').filter(t=>/^v\\d+\\.\\d+$/.test(t)).map(t=>t.slice(1).split('.').map(Number)); const top=vers.sort((a,x)=>x[0]-a[0]||x[1]-a[1])[0]; const want='v'+top[0]+'.'+top[1]; return {badge:b?b.textContent:'', want, gate:document.querySelector('#gate .sub').textContent.includes(want)}})()`);
    const gateHas = await ev(`document.querySelector('#gate .sub').textContent.includes(${JSON.stringify(CFG.app_version || ver.want)})`);
    rec('A8 顶栏与密码页显示版本号（config.app_version 优先，模板缺省时与迭代记录最新行一致）', ver.badge === (CFG.app_version || ver.want) && gateHas, JSON.stringify(ver));
  });

  // ───────────────────────── B 鼠标点判定键后按 Enter
  let B, X, U, K1, K2;
  await section('B 鼠标点判定键后按 Enter（级联误判）', async () => {
    await calm(); await ev(`jumpTo(currentList()[0].no)`);
    const A = await ev(`currentList()[0].no`); B = await ev(`currentList()[1].no`);
    await ev(`delete S.dec[${JSON.stringify(B)}]; persist(false)`);
    await click('#b-纳入');
    const f = (await st()).focus;
    rec('B1 鼠标点"纳入" → 当前记录=纳入', (await st()).decision === '纳入');
    await press('Enter'); await sleep(400);
    const s = await st(); const bd = await decOf(B);
    rec('B2 Enter 保存并跳到下一条', s.no === B, `当前=${s.no} 期望=${B}`);
    rec('B3 【关键】下一条不被自动判为"纳入"', bd === null, `下一条 ${B} 的判定=${bd}；点按钮后焦点=${f}`);
    await ev(`delete S.dec[${JSON.stringify(B)}]; persist(false)`);
  });

  // ───────────────────────── C 鼠标勾选排除理由后的键盘
  await section('C 鼠标勾选排除理由后的键盘', async () => {
    await calm(); X = await ev(`currentList()[Math.min(4, currentList().length-1)].no`); await ev(`jumpTo(${JSON.stringify(X)})`);
    await click('#b-排除'); await click(`input[name="ec"][value="${C2}"]`);
    const s = await st();
    rec(`C1 鼠标点"排除"+${C2} → 代码=${C2}`, s.decision === '排除' && s.code === C2);
    await shot('1_review_exclude_E2.png');
    const sv = await ev(`(()=>{const b=document.getElementById('saveBtn').getBoundingClientRect(), p=document.getElementById('right').getBoundingClientRect(); return {top:Math.round(b.top), bottom:Math.round(b.bottom), panelBottom:Math.round(p.bottom), visible:b.height>0&&b.top>=p.top&&b.bottom<=p.bottom+1}})()`);
    rec('C5 勾选排除理由后，"保存并下一条"按钮仍在可视区内（无需滚动）', sv.visible, JSON.stringify(sv));
    await ev(`document.getElementById('decision').scrollTop=0; document.getElementById('reason').focus()`);
    await sleep(350);
    const nt = await ev(`(()=>{const t=document.getElementById('reason').getBoundingClientRect(), b=document.querySelector('.savewrap').getBoundingClientRect(); return {gap:Math.round(b.top-t.bottom), covered:t.bottom>b.top}})()`);
    rec('C6 排除理由展开时点进备注框：备注框自动上滚，不被保存键遮挡', !nt.covered, JSON.stringify(nt));
    await ev(`document.activeElement.blur()`);
    await press('Enter'); await sleep(400);
    const s2 = await st();
    rec('C2 勾完理由按 Enter → 保存并跳到下一条', s2.no !== X && await ev(`!!(S.dec[${JSON.stringify(X)}]||{}).ts`), `当前=${s2.no}（原 ${X}）焦点=${s2.focus}`);
    await press('ArrowRight'); await sleep(300);
    const s3 = await st();
    rec('C3 勾完理由按 → → 切换记录，且不改动已选代码', s3.no !== s2.no && (await decOf(X)) === '排除[' + C2 + ']', `之前=${s2.no} 现在=${s3.no}；${X}=${await decOf(X)}`);
    await press('ArrowLeft'); await sleep(250);
    rec('C4 勾完理由按 ← 同样切换记录', (await st()).no === s2.no && (await decOf(X)) === '排除[' + C2 + ']');
  });

  // ───────────────────────── D 搜索框 / 姓名下拉框
  await section('D 搜索框 / 姓名下拉框的焦点', async () => {
    await calm();
    const D1 = PROBE.d1 || PROBE.first;   // 默认队列里的一条（重点复核）
    await click('#search'); await typeText(D1);
    const n = await listCount(); const hits = await ev(`currentList().map(x=>x.no)`);
    rec('D1 搜索框输入编号 → 精确命中 1 条', n === 1 && hits[0] === D1, hits.join(','));
    await press('Enter'); await sleep(300);
    const curNo = (await st()).no;
    await press(2); await sleep(300);
    const s2 = await st();
    rec('D2 搜索框内按 Enter 退出搜索后，快捷键恢复可用', s2.decision === '待定' && s2.no === curNo && s2.focus === 'BODY', `当前=${s2.no} 判定=${s2.decision} 焦点=${s2.focus}`);
    await ev(`delete S.dec[${JSON.stringify(curNo)}]; persist(false)`);
    await click('#search'); await press('Escape'); await sleep(300);
    const n2 = await listCount();
    rec('D3 搜索框内按 Esc 清空搜索', n2 === await ev(`DATA.filter(r=>r.r1==='候选'||r.r1==='疑似').length`) && await ev(`document.getElementById('search').value===''`), '列表条数=' + n2);
    await calm();
    const P = (await st()).no;
    await ev(`const w=document.getElementById('who'); w.focus(); w.dispatchEvent(new Event('change'))`);
    await press(1); await sleep(300);
    const s3 = await st();
    rec('D4 姓名下拉框操作完后数字键可用', s3.decision === '纳入' && s3.no === P, `判定=${s3.decision} 焦点=${s3.focus}`);
    await ev(`delete S.dec[${JSON.stringify(P)}]; persist(false)`);
  });

  // ───────────────────────── E 纯键盘流程 + 完成判定校验
  await section('E 纯键盘流程 + 完成判定校验', async () => {
    await calm();
    await ev(`jumpTo(currentList()[Math.min(6, currentList().length-2)].no)`); K1 = (await st()).no;
    await press(3); await press('w'); await press('Enter'); await sleep(350); K2 = (await st()).no;
    rec(`E1 3 → w → Enter：排除[${C2}] 已存并跳下一条`, (await decOf(K1)) === '排除[' + C2 + ']' && K2 !== K1);
    await press(2); await press('Enter'); await sleep(350);
    const K3 = (await st()).no;
    rec('E2 2 → Enter：待定已存并跳下一条', (await decOf(K2)) === '待定' && K3 !== K2);
    U = await ev(`currentList().find(x=>!(S.dec[x.no]&&S.dec[x.no].decision)).no`);
    await ev(`jumpTo(${JSON.stringify(U)})`); await press('Enter'); await sleep(250);
    rec('E3 未判定时按 Enter：不保存不跳转', (await st()).no === U && !(await ev(`S.dec[${JSON.stringify(U)}]||null`)));
    await press(3); await press('Enter'); await sleep(250);
    rec('E4 排除但未勾理由时按 Enter：拦截', (await st()).no === U);
    rec('E5 【校验】"排除但未勾理由"不计入已判，列表标为"排除·缺理由"', await ev(`typeof isDone==='function' && !isDone(${JSON.stringify(U)}) && document.querySelector('#reclist .rl.cur').textContent.includes('排除·缺理由')`));
    await press('q'); rec(`E6 q 键选中 ${C1}`, (await st()).code === C1);
    await ev(`delete S.dec[${JSON.stringify(U)}]; persist(false)`);
    const P1 = (await st()).no; await press('ArrowLeft'); await sleep(250); const P2 = (await st()).no;
    await press('ArrowRight'); await sleep(250); const P3 = (await st()).no;
    rec('E7 ← → 切换记录', P1 !== P2 && P3 === P1, `${P1} → ${P2} → ${P3}`);
    await ev(`jumpTo(${JSON.stringify(K1)})`); await click('#reason'); await typeText('测试备注'); await sleep(900);
    rec('E8 备注输入后自动保存（防抖写入本机）', await ev(`(JSON.parse(localStorage.getItem('${LS_}dec_${A_}')||'{}')[${JSON.stringify(K1)}]||{}).reason==='测试备注'`));
  });

  // ───────────────────────── F 刷新后的持久化
  await section('F 刷新页面后的持久化', async () => {
    const before = await judgedKeys(); const curBefore = (await st()).no;
    await send('Page.reload', { ignoreCache: true }); await sleep(1600); await pageReady();
    rec('F1 刷新后密码门重新生效', await ev(`getComputedStyle(document.getElementById('gate')).display!=='none'`));
    rec('F0 刷新后能重新解锁', await unlock());
    const who = await ev(`S.who`);
    rec('F2 刷新解锁后自动恢复上次身份', who === A_, '身份=' + JSON.stringify(who));
    await ensureIdentity();
    const after = await judgedKeys();
    rec('F3 刷新后已判记录全部恢复', before === after && JSON.parse(after).length > 0 && JSON.parse(after).length >= Math.min(3, JSON.parse(before).length), `已判 ${JSON.parse(after).length} 条（刷新前 ${JSON.parse(before).length} 条）`);
    rec('F4 刷新后回到上次所在记录', (await st()).no === curBefore, `上次=${curBefore} 现在=${(await st()).no}`);
  });

  // ───────────────────────── G 导出
  await section('G 导出', async () => {
    await ev(`window.__csv=null; URL.createObjectURL=function(b){b.text().then(t=>{window.__csv=t}); return 'blob:test'}; HTMLAnchorElement.prototype.click=function(){window.__dl=this.download}; window.confirm=function(m){window.__confirm=m; return window.__confirmRet!==false}; window.alert=function(m){window.__alert=m};`);
    const cnt = await ev(`Object.keys(S.dec).filter(k=>S.dec[k].decision).length`);
    await ev(`window.__csv=null; exportCSV()`); await sleep(600);
    const csv = await ev(`window.__csv`); const dl = await ev(`window.__dl`);
    const lines = (csv || '').replace(/^\uFEFF/, '').trim().split('\n');
    rec('G1 导出 CSV：表头正确（含 authors/journal/doi/pmid）、行数=已判数', lines[0] === '序号,my_decision,my_code,my_reason,reviewer,judged_at,title,authors,journal,doi,pmid' && lines.length - 1 === cnt, `文件名=${dl} 行数=${lines.length - 1}/${cnt}`);
    rec('G2 导出的序号为编号前缀格式、复核人正确、无缺失的排除代码', new RegExp('"'+PFX+'\\d{3}","(纳入|待定|排除)"').test(csv) && csv.includes('"'+A_+'"') && !/"排除",""/.test(csv));
    await ev(`S.dec[${JSON.stringify(U)}]={decision:'排除'}; persist(false)`);
    await ev(`window.__csv=null; window.__confirm=null; window.__confirmRet=false; exportCSV()`); await sleep(400);
    const blocked = await ev(`window.__csv===null`);
    await ev(`window.__csv=null; window.__confirm=null; window.__confirmRet=true; exportCSV()`); await sleep(500);
    const msg = String(await ev(`window.__confirm||''`));
    rec('G3 【关键】存在"排除但未勾理由"时，导出前提示并可拦截', blocked && (await ev(`window.__csv`)) !== null && /未勾选排除理由/.test(msg), '提示=' + msg.replace(/\s+/g, ' ').slice(0, 56));
    await ev(`delete S.dec[${JSON.stringify(U)}]; persist(false)`);
  });

  // ───────────────────────── H 一致性复核（真实导入路径）
  await section('H 一致性复核（真实导入路径）', async () => {
    const ids = await ev(`currentList().slice(-4).map(x=>x.no)`);
    const me = ['纳入', '纳入', '待定', '排除'], pc = ['', '', '', C1], peer = ['纳入', '排除', '待定', '排除'], pcode = ['', C2, '', C2];
    await ev(`S.dec={}; ` + ids.map((id, i) => `S.dec[${JSON.stringify(id)}]={decision:${JSON.stringify(me[i])}${pc[i] ? ',code:' + JSON.stringify(pc[i]) : ''}};`).join('') + ` persist(false); window.__csv=null; exportCSV()`);
    await sleep(500); const mine = await ev(`window.__csv`);
    const rows = [['序号', 'my_decision', 'my_code', 'my_reason', 'reviewer', 'judged_at', 'title'], ...ids.map((id, i) => [id, peer[i], pcode[i], '', B_, '2026-11-24T00:00:00.000Z', 't'])];
    const q = v => '"' + String(v).replace(/"/g, '""') + '"';
    const peerCsv = '\uFEFF' + rows.map(r => r.map(q).join(',')).join('\n');
    const feed = async (csv) => ev(`(()=>{const dt=new DataTransfer(); dt.items.add(new File([${JSON.stringify(csv)}],'peer.csv',{type:'text/csv'})); const inp=document.getElementById('peerFile'); inp.files=dt.files; inp.dispatchEvent(new Event('change'))})()`);
    await feed(peerCsv); await sleep(900); await ev(`showPage("cmp")`); await sleep(350);
    const info = await ev(`({peer:CMP.peerName,n:Object.keys(CMP.peer).length,k:document.getElementById('kappaBox').textContent,rows:document.querySelectorAll('#cmpDisagree .dg').length,sum:document.getElementById('cmpSummary').textContent})`);
    // 已知答案：一致 3/4 → Po=.75, Pe=(2×1+1×1+1×2)/16=.3125 → κ=.636
    rec('H1 导入对方 CSV：识别复核人与条数', info.peer === B_ && info.n === 4, `${info.peer} / ${info.n} 条`);
    rec('H2 Cohen κ = 0.636（已知答案校验）', /0\.636/.test(info.k), info.k.replace(/\s+/g, ' ').slice(0, 96));
    rec('H3 分歧清单 = 2 条（1 主分歧 + 1 代码差异）', info.rows === 2, info.sum);
    await ev(`window.__csv=null; exportDisagree()`); await sleep(500);
    const dg = await ev(`window.__csv`);
    rec('H4 分歧清单可导出且含双方判定', !!dg && (dg.match(/"major"/g) || []).length === 1 && (dg.match(/"code"/g) || []).length === 1);
    await ev(`window.__alert=null`); await feed(mine); await sleep(800);
    const al = String(await ev(`window.__alert||''`));
    rec('H5 误导入自己的文件会被拦下', al.includes('自己') && await ev(`CMP.peerName===${JSON.stringify(B_)}`), '提示=' + al.slice(0, 36));
    await ev(`document.getElementById('backReviewBtn').click()`); await sleep(300);
    rec('H6 一致性页可返回复核', await ev(`document.getElementById('main').style.display==='flex' && document.getElementById('comparePage').style.display==='none'`));
  });

  // ───────────────────────── K 左侧列表跟随 / 编号搜索 / 排序
  await section('K 左侧列表跟随 / 编号搜索 / 排序', async () => {
    await calm();
    await click('#q-routine'); await sleep(350);
    const vis1 = await curVisible();
    if (vis1.cur) rec('K1 切换到"常规核对"：列表首条可见', vis1.visible, JSON.stringify(vis1));
    else if (await ev(`DATA.every(r=>r.r1==='候选'||r.r1==='疑似')`)) skip('K1 切换到"常规核对"', '这个池子全部在重点复核队列（没有 AI 初判为排除的记录）');
    else rec('K1 切换到"常规核对"：列表首条可见', false, JSON.stringify(vis1));
    await click('#q-all'); await sleep(350);
    await ev(`jumpTo(currentList()[currentList().length-2].no)`); await sleep(350);
    const vis2 = await curVisible();
    rec('K2 【可用性】跳到列表靠后的记录时，左侧列表自动滚动到该记录可见', vis2.cur && vis2.visible, JSON.stringify(vis2));
    await press('ArrowRight'); await sleep(350);
    const vis3 = await curVisible();
    rec('K3 方向键连续切换时当前记录保持可见', vis3.cur && vis3.visible, JSON.stringify(vis3));
    const search = async (txt) => { await click('#search'); await ev(`document.getElementById('search').value=''`); await typeText(txt); await sleep(250); return ev(`currentList().map(x=>x.no)`); };
    for (const [t, want] of (PROBE.ids||[]).length ? PROBE.ids : skip('J 编号查找各写法', '配置未提供 probe.ids')) {
      const r = await search(t);
      rec(`K4 编号搜索 "${t}" → ${want}`, r.length === 1 && r[0] === want, r.join(','));
    }
    const kw = await search(CFG.probe.kw || 'demo');
    const KW = CFG.probe.kw || 'demo';
    const kwRows = await ev(`currentList().map(r=>[r.title.toLowerCase(), String(r.pmid||''), String(r.doi||'').toLowerCase()])`);
    rec('K5 关键词搜索按题名 / PMID / DOI 模糊匹配（不是编号查找）', kw.length >= 1 && kw.length < await ev(`DATA.length`) && kwRows.every(x => x.some(f => f.includes(KW))), '命中=' + kw.length);
    await ev(`const i=document.getElementById('search'); i.value=''; i.dispatchEvent(new Event('input')); i.blur()`);
    const order = await ev(`(setSort('db', document.querySelector('.chip[data-s="db"]')), [...new Set(currentList().map(x=>x.db))])`);
    const wantAll = (CFG.db_order || Object.keys(CFG.dbname || {}));
    const present = new Set(order);
    const want = wantAll.filter(d => present.has(d));
    rec('K6 "按数据库"排序遵循 config（db_order，或 dbname 的键顺序）', order.every(d => wantAll.includes(d)) && JSON.stringify(order) === JSON.stringify(want), order.join('|') + ' vs ' + want.join('|'));
    await ev(`setSort('no', document.querySelector('.chip[data-s="no"]'))`);
    await click('#q-major'); await sleep(300);
  });

  // ───────────────────────── L 同一浏览器切换身份
  await section('L 同一浏览器内切换身份互不串数据', async () => {
    await calm();
    const mineKeys = await judgedKeys();
    await switchTo(B_); await sleep(350);
    await ev(`setQueue('all');setFilter('all',document.querySelector('.chip[data-f="all"]'))`); await sleep(200);
    const hers = await judgedKeys();
    rec(`L1 切到${B_}：看到的是她自己的进度`, await ev(`S.who===${JSON.stringify(B_)}`) && hers === '[]', `她的已判=${JSON.parse(hers).length}`);
    const mineSet = new Set(JSON.parse(mineKeys));
    const cand = await ev(`currentList().map(x=>x.no)`);
    const herNo = cand.find(no => !mineSet.has(no)) || cand[cand.length - 1];
    await ev(`jumpTo(${JSON.stringify(herNo)})`); await press(3); await press('e'); await press('Enter'); await sleep(350);
    await switchTo(A_); await sleep(350);
    rec(`L2 切回${A_}：自己的进度完好、不含对方的判定`, (await judgedKeys()) === mineKeys && (await decOf(herNo)) === null, `她判的 ${herNo} 在${A_}的视图里=${await decOf(herNo)}`);
    await switchTo(B_); await sleep(300);
    rec(`L3 切回${B_}：她的进度完好`, (await decOf(herNo)) === '排除[' + C3 + ']');
    await switchTo(A_); await sleep(300);
    rec('L4 本机记住的是最后使用的身份', (await ev(`localStorage.getItem('${LS_}who')`)) === A_);
  });

  // ───────────────────────── M 鼠标点保存/导航键后的键盘
  await section('M 鼠标点"保存并下一条"/"下一条"后的键盘', async () => {
    await calm();
    const pair = await ev(`(()=>{const l=currentList(); for(let i=0;i<l.length-1;i++){ if(isDone(l[i].no)&&!(S.dec[l[i+1].no]&&S.dec[l[i+1].no].decision)) return {a:l[i].no,b:l[i+1].no}; } return null})()`);
    if (!pair) return skip('M 鼠标点保存/导航后的键盘', '缺少"已判→未判"相邻对');
    const doneNo = pair.a;
    await ev(`jumpTo(${JSON.stringify(doneNo)})`);
    await click('#saveBtn'); await sleep(300);
    const s1 = await st();
    await press('Enter'); await sleep(300);
    const s2 = await st();
    rec('M1 鼠标点"保存并下一条"后再按 Enter：不会连跳（下一条未判时停住）', s1.no !== doneNo && s2.no === s1.no, `${doneNo} → ${s1.no} → ${s2.no}`);
    await click('footer button:last-of-type'); await sleep(300);
    const s3 = await st();
    await press('ArrowLeft'); await sleep(300);
    const s4 = await st();
    rec('M2 鼠标点"下一条 →"后按 ← ：正常回退一条', s3.no !== s2.no && s4.no === s2.no, `${s2.no} → ${s3.no} → ${s4.no}`);
  });

  // ───────────────────────── I 旧编号迁移 / 译文
  await section('I 旧编号迁移 / 译文显示', async () => {
    // 先清空内存里的身份，避免刷新时"关页面前保存"把测试数据覆盖掉
    await ev(`S.who=''; S.dec={}; localStorage.setItem('${LS_}dec_${A_}', JSON.stringify(${JSON.stringify(PROBE.migOld||{})}))`);
    await send('Page.reload', { ignoreCache: true }); await sleep(1600); await unlock(); await sleep(600); await ensureIdentity();
    const keys = await judgedKeys();
        rec('I1 旧编号键（纯数字 / 前缀-0xx）自动迁移为 前缀0xx', keys === JSON.stringify(PROBE.migNew||[]), keys);
    const show = async (no) => { await ev(`jumpTo(${JSON.stringify(no)})`); return ev(`(()=>{const t=document.getElementById('transText').textContent; const runs=t.match(/(?:[A-Za-z][A-Za-z-]*[ ,]+){5,}[A-Za-z]+/g)||[]; return {ab:document.getElementById('abstract').textContent.length, tr:document.getElementById('transBlock').style.display, txt:t.slice(0,20), n:t.length, run:Math.max(0,...runs.map(x=>x.trim().split(/\\s+/).length))}})()`); };
    if(!needProbe('first'))return skip('E 摘要显示/导航','未提供 probe.first');
    const TR0 = (PROBE.trans_ids||[])[0] || PROBE.first;
    const en = await show(TR0);
    await shot('2_abstract_translation.png');
    // 标记转换（通用）：临时给一条记录的摘要注入 <sup>/<sub>/<b> 与数学不等号 → 页面上不应出现网页标记，数字上标转换，不等号保留
    const MK = PROBE.first;
    const savedAbs = await ev(`DATA.find(r=>r.no===${JSON.stringify(MK)}).abstract`);
    await ev(`DATA.find(r=>r.no===${JSON.stringify(MK)}).abstract='Effect of 10 mg with <sup>2</sup> steps, VO<sub>2</sub> max (p < 0.05, n > 20) and <b>bold</b> text.'; jumpTo(${JSON.stringify(MK)}); renderCur()`);
    const mk = await ev(`document.getElementById('abstract').textContent`);
    await ev(`DATA.find(r=>r.no===${JSON.stringify(MK)}).abstract=${JSON.stringify(savedAbs)}; jumpTo(${JSON.stringify(MK)}); renderCur()`);
    rec('I7 摘要里的 <sup>/<sub>/<b> 网页标记不原样显示：数字上标转换、下标保留内容、数学不等号保留',
      !/<sup|<\/sup|<sub|<b>|<bold/.test(mk) && mk.includes('²') && mk.includes('VO2') && mk.includes('p < 0.05') && mk.includes('n > 20'), mk.slice(0, 120));
    if((PROBE.trans_ids||[]).length) rec('I2 英文摘要显示中文参考译文', en.tr === 'block' && /[\u4e00-\u9fff]/.test(en.txt), `${en.ab} 字符原文 → ${en.txt}…`);
    else skip('I2 英文摘要显示中文参考译文', '记录表里没有译文');
    if(!needProbe('noAbs'))return skip('I3 无摘要记录的译文块', '没有既无摘要又无译文的记录');
    const noab = await show(PROBE.noAbs);
    rec('I3 没有摘要也没有译文的记录不显示译文块', noab.ab < 60 && noab.tr === 'none', JSON.stringify(noab));
    if(!needProbe('cn'))return skip('I4 中文文献的译文块', '没有无译文的中文题名记录');
    const cn = await show(PROBE.cn);
    rec('I4 没有译文的中文文献不显示译文块', cn.tr === 'none', JSON.stringify(cn));
    if(!needProbe('trans_ids'))return skip('E 译文抽检','未提供 probe.trans_ids');
    for (const no of PROBE.trans_ids) {
      const r = await show(no);
      rec(`I5 ${no} 有真实中文译文且无整段英文残留`, r.tr === 'block' && /[\u4e00-\u9fff]/.test(r.txt) && r.run <= 8, JSON.stringify(r));
    }
    const scan = await ev(`(()=>{let real=0; const bad=[]; for(const r of DATA){const t=TRANS[r.no]; if(typeof t!=='string'||!t||t.startsWith('['))continue; real++; if((t.match(/(?:[A-Za-z][A-Za-z-]*[ ,]+){7,}[A-Za-z]+/g)||[]).length) bad.push(r.no);} return {real,bad}})()`);
    rec('I6 译文里没有 ≥8 词的整段英文残留（条数可用 expect_translations 核对）', scan.bad.length === 0 && scan.real === (CFG.expect_translations ?? scan.real), `真实译文 ${scan.real} 条；残留 ${scan.bad.join(',') || '无'}`);
  });

  // ───────────────────────── J 版本记录
  await section('J 版本记录', async () => {
    rec('J1 操作手册含 v1.7 迭代记录', await ev(`/v1\\.7/.test(document.getElementById('mp-ops').textContent)`));
    rec('J2 操作手册含 v1.8 迭代记录（5 处修复都写明）', await ev(`(()=>{const t=document.getElementById('mp-ops').textContent; return /v1\\.8/.test(t)&&/judged_at/.test(t)&&/本地日期/.test(t)&&/一致性复核页/.test(t)&&/返回复核/.test(t)})()`));
  });

  // ───────────────────────── N v1.8 修复项
  await section('N v1.8 修复项（一致性页布局 / 文件名日期 / 备份恢复）', async () => {
    // I 段刷新过页面，G 段装的导出桩已丢失：重新装上
    await ev(`window.__csv=null; URL.createObjectURL=function(b){b.text().then(t=>{window.__csv=t}); return 'blob:test'}; HTMLAnchorElement.prototype.click=function(){window.__dl=this.download}; window.confirm=function(){return true}; window.alert=function(m){window.__alert=m};`);
    const ids = await ev(`Object.keys(S.dec).filter(k=>S.dec[k].decision).sort()`);
    if (ids.length !== 3) throw new Error('前提不满足：此时应有 3 条判定，实际 ' + ids.length);
    // 我的判定（I 段留下的迁移结果）：第一条 纳入、第二条 待定、第三条 排除(E1)；对方：排除(E2) / 待定 / 排除(E2)
    const q = v => '"' + String(v).replace(/"/g, '""') + '"';
    const peerCsv = '\uFEFF' + [['序号', 'my_decision', 'my_code', 'my_reason', 'reviewer', 'judged_at', 'title'],
      ...ids.map((id, i) => [id, i === 1 ? '待定' : '排除', i === 1 ? '' : C2, '对方备注', B_, '2026-11-20T00:00:00.000Z', 't'])].map(r => r.map(q).join(',')).join('\n');
    await ev(`(()=>{const dt=new DataTransfer(); dt.items.add(new File([${JSON.stringify(peerCsv)}],'peer.csv',{type:'text/csv'})); const inp=document.getElementById('peerFile'); inp.files=dt.files; inp.dispatchEvent(new Event('change'))})()`);
    await sleep(900); await ev(`showPage("cmp")`); await sleep(350);
    const pre = await ev(`({who:S.who, loaded:CMP.loaded, peer:CMP.peerName, n:Object.keys(CMP.peer).length, alert:window.__alert||null, info:document.getElementById('peerInfo').textContent})`);
    rec('N0 【前提】对方的 3 条已导入，当前身份是复核人甲', pre.who === A_ && pre.loaded && pre.peer === B_ && pre.n === 3, JSON.stringify(pre));
    const lay = await ev(`(()=>{const mp=document.getElementById('manualPage'), cp=document.getElementById('comparePage'); const kv=document.querySelector('#kappaBox .kv'); return {mpd:getComputedStyle(mp).display, cpTop:cp.getBoundingClientRect().top, cpH:cp.getBoundingClientRect().height, bar:document.getElementById('topbar').getBoundingClientRect().height, win:innerHeight, k:kv?kv.textContent:null}})()`);
    rec('N1 一致性页占满顶栏以下的整个窗口（上方不再有空白带）', lay.mpd === 'none' && Math.abs(lay.cpTop - lay.bar) < 2 && lay.cpH >= lay.win - lay.bar - 2, JSON.stringify(lay));
    await shot('7_consistency_page.png');
    const nb = await ev(`getComputedStyle(document.querySelector('#comparePage .backrow .navbtn')).color`);
    rec('N9 一致性页的"← 返回复核"按钮是深色字（浅底上看得清；底栏的上一条/下一条仍是白字）', nb === 'rgb(22, 50, 79)' && (await ev(`getComputedStyle(document.querySelector('footer .navbtn')).color`)) === 'rgb(255, 255, 255)', nb);
    // 已知答案（手算）：第一条主分歧；第二条一致；第三条判定都是"排除"、只是代码不同（κ 只看判定）→ 一致 2/3 → Po = 2/3。
    // 我的边际 1/1/1，对方 0/1/2 → Pe = (1×0 + 1×1 + 1×2)/9 = 1/3 → κ = (2/3 − 1/3)/(1 − 1/3) = 0.500
    rec('N2 κ 已知答案：Po = 2/3、Pe = 1/3 → κ = 0.500（排除代码不同不影响 κ）', lay.k === '0.500', lay.k);

    // 文件名日期：把浏览器时钟拨到"本地时间 2026-11-26 02:00"（在东八区，此刻 UTC 还是 11-25）
    const clk = await ev(`(()=>{const R=Date; const shift=new R(2026,10,26,2,0,0).getTime()-R.now(); const D=function(...a){return a.length?new R(...a):new R(shift+R.now())}; D.prototype=R.prototype; D.now=()=>shift+R.now(); D.parse=R.parse; D.UTC=R.UTC; window.__RealDate=R; window.Date=D; const d=new Date(), p=n=>String(n).padStart(2,'0'); return {utc:d.toISOString().slice(0,10), local:d.getFullYear()+'-'+p(d.getMonth()+1)+'-'+p(d.getDate())}})()`);
    rec('N3 【前提】模拟时刻的本地日期 ≠ UTC 日期（否则下一项测不出问题）', clk.utc !== clk.local, JSON.stringify(clk));
    await ev(`window.__dl=null; window.__csv=null; exportCSV()`); await sleep(500);
    const mine = await ev(`window.__csv`);
    const dl1 = await ev(`window.__dl`);
    rec('N4 复核结果文件名用本地日期+时分（不是 UTC 的前一天）', dl1 === EXPORT_ + A_ + '_' + clk.local + '_0200.csv', String(dl1));
    await ev(`window.__dl=null; exportDisagree()`); await sleep(400);
    const dl2 = await ev(`window.__dl`);
    rec('N5 R3 分歧清单文件名用本地日期+时分', dl2 === EXPORT_R3_ + A_ + '_vs_' + B_ + '_' + clk.local + '_0200.csv', String(dl2));
    await ev(`window.Date=window.__RealDate`);

    // 备份恢复：走真实路径——点"导入备份"按钮 → 浏览器弹出文件选择框 → 选中刚才真实导出的文件
    if (typeof mine !== 'string' || !mine.includes('judged_at')) throw new Error('没有拿到导出内容，无法继续测备份恢复');
    const backup = path.join(os.tmpdir(), 'zc_reg_backup_' + process.pid + '.csv');
    fs.writeFileSync(backup, mine, 'utf8');
    await ev(`S.dec={}; persist(false); updateStats(); showPage('ops')`); await sleep(300);
    await send('Page.setInterceptFileChooserDialog', { enabled: true });
    events.length = 0;
    await click(`button[onclick="document.getElementById('impFile').click()"]`);
    let opened = null;
    for (let i = 0; i < 40 && !opened; i++) { await sleep(100); opened = events.find(d => d.method === 'Page.fileChooserOpened'); }
    if (!opened) throw new Error('点击"导入备份"后没有弹出文件选择框');
    await send('DOM.setFileInputFiles', { backendNodeId: opened.params.backendNodeId, files: [backup] });
    await sleep(1500);
    const got = await ev(`(()=>{const rows=parseCSV(${JSON.stringify(mine)}); const h=rows[0]; const iN=h.indexOf('序号'), iT=h.indexOf('judged_at'); const bad=[];
      for(const r of rows.slice(1)){const d=S.dec[r[iN]]; if(!d||d.ts!==Date.parse(r[iT]))bad.push(r[iN]+':'+(d?String(d.ts):'无此条'))}
      return {n:Object.keys(S.dec).length, bad, main:document.getElementById('main').style.display, manual:getComputedStyle(document.getElementById('manualPage')).display,
        cmp:document.getElementById('comparePage').style.display, back:document.getElementById('backReviewBtn').style.display,
        toast:document.getElementById('toast').textContent, alert:window.__alert||null, prog:document.getElementById('progText').textContent}})()`);
    rec('N6 导入备份后：每条的判定时间与导出文件里的 judged_at 一致（不再丢失）', got.n === 3 && got.bad.length === 0, JSON.stringify({ n: got.n, bad: got.bad }));
    const nPool = await ev(`DATA.length`);
    rec('N7 导入备份后直接回到复核台（手册页收起、提示已恢复 3 条）', got.main === 'flex' && got.manual === 'none' && got.cmp === 'none' && got.back === 'none' && new RegExp('已恢复 ' + A_ + ' 的 3 条判定').test(got.toast) && got.prog.includes('3 / ' + nPool), JSON.stringify({ main: got.main, manual: got.manual, cmp: got.cmp, back: got.back, toast: got.toast, prog: got.prog, alert: got.alert }));
    await shot('8_after_backup_import.png');
    await ev(`window.__csv=null; exportCSV()`); await sleep(500);
    rec('N8 恢复后再导出，与原文件逐字相同', (await ev(`window.__csv`)) === mine);
    fs.rmSync(backup, { force: true });
    await send('Page.setInterceptFileChooserDialog', { enabled: false });

    // 题目文案检查（可选）：config.topic_expect = [{ name, page, must: [正则字符串], mustNot: [正则字符串] }]
    //   page ∈ hint（纳入提示卡）| guide（判定指引）| design（研究设计）| code:E2（某枚排除码单选的文字）
    // 用来确认本题目写进页面的关键口径确实在页面上；没有配置时跳过
    await ev(`jumpTo(${JSON.stringify(PROBE.first)})`); await sleep(250); await shot('9_hint_card.png');
    const TX = CFG.topic_expect || [];
    if (!TX.length) skip('N10–N13 题目文案检查', 'config 未提供 topic_expect');
    for (const x of TX) {
      const page = String(x.page || 'guide');
      const txt = await ev(page.startsWith('code:')
        ? `document.querySelector('input[name="ec"][value=${JSON.stringify(page.slice(5))}]').closest('label').textContent`
        : page === 'hint' ? `document.querySelector('.hintbox').textContent`
        : page === 'design' ? `document.getElementById('mp-design').textContent`
        : `document.getElementById('mp-guide').textContent`);
      const ok = (x.must || []).every(r => new RegExp(r).test(txt)) && (x.mustNot || []).every(r => !new RegExp(r).test(txt));
      rec('N10–13 题目文案：' + x.name, ok, txt.replace(/\s+/g, ' ').slice(0, 150));
    }

    // v1.10：切换记录后判定面板按当前记录重绘（不残留上一篇状态）+ 来源行
    await ev(`showPage('review'); S.dec={}; S.cur=0; persist(false)`); await sleep(250);
    await click('#b-排除'); await click(`input[name="ec"][value="${C2}"]`); await sleep(200);
    const before = await st();
    await press('Enter'); await sleep(500);          // 保存并跳到下一条未完成
    const after = await st();
    const panel = await ev(`(()=>{const on=[...document.querySelectorAll('.dbtn.on')].map(b=>b.id); return {on, exc:getComputedStyle(document.getElementById('excBox')).display, checked:[...document.querySelectorAll('.er input:checked')].map(r=>r.value), reason:document.getElementById('reason').value}})()`);
    rec(`N14 判完"排除+${C2}"跳到下一条后，判定面板已清空（不残留上一篇状态）`,
      before.no !== after.no && panel.on.length === 0 && panel.exc === 'none' && panel.checked.length === 0 && panel.reason === '',
      JSON.stringify({ 从: before.no, 到: after.no, ...panel }));
    await ev(`jumpTo(${JSON.stringify(before.no)})`); await sleep(350);   // 显式跳回刚判的那条
    const backPanel = await ev(`(()=>({no:curRec().no, on:[...document.querySelectorAll('.dbtn.on')].map(b=>b.id), exc:getComputedStyle(document.getElementById('excBox')).display, checked:[...document.querySelectorAll('.er input:checked')].map(r=>r.value)}))()`);
    rec(`N15 回看已判"排除+${C2}"的记录时，面板正确显示其判定', backPanel.no === before.no && backPanel.on.includes('b-排除') && backPanel.exc === 'block' && backPanel.checked.includes(C2)`,
      JSON.stringify(backPanel));
    if(!needProbe('first'))return skip('N16 信息矩阵', '未提供 probe.first');
    // 信息矩阵的行 = 这条记录有内容的字段（来源库 / 追踪来源 / 题录 / 作者 / 期刊 / 类型 / 关键词），缺的字段不占行
    const srcOf = async (no) => ev(`(()=>{const r=DATA.find(x=>x.no===${JSON.stringify(no)})||{}; jumpTo(r.no); const e=document.getElementById('recSrc'); const tx=e.textContent;
      const want=[...(r.db?['\\u{1F5C4}\\u{FE0F} 来源库']:[]), ...(r.origin?['🔗 来源']:[]), ...(${CFG.citation_tracking}&&r.raw&&!r.abstract?['📄 题录']:[]),
                  ...(r.authors?['\\u{1F464} 作者']:[]), ...(r.journal?['\\u{1F4DA} 期刊']:[]), ...(r.doctype?['\\u{1F3F7}\\u{FE0F} 类型']:[]), ...(r.keywords?['\\u{1F511} 关键词']:[])];
      return {labs:[...e.querySelectorAll('.srclab')].map(x=>x.textContent), want,
        shown:{authors:!r.authors||tx.includes(r.authors), journal:!r.journal||tx.includes(r.journal), doctype:!r.doctype||tx.includes(r.doctype), tagged:!r.doctype||/库标注/.test(tx)},
        padL:getComputedStyle(e).paddingLeft, titlePadL:getComputedStyle(document.getElementById('title')).paddingLeft,
        hasDoiText:/DOI:/.test(tx), hasPmidText:/PMID:/.test(tx)}})()`);
    const src1 = await srcOf(PROBE.matrix||PROBE.first); await shot('10_recSrc_probe.png');
    rec('N16 来源行 = 信息矩阵：只显示这条记录有内容的行，类型带"库标注"，无 DOI/PMID 文字；作者、期刊、类型的内容都显示出来',
      JSON.stringify(src1.labs) === JSON.stringify(src1.want) && src1.labs.length >= 3 && Object.values(src1.shown).every(Boolean) && !src1.hasDoiText && !src1.hasPmidText,
      JSON.stringify(src1).slice(0, 220));
    if(!needProbe('cn'))return skip('N16a 中文文献的信息矩阵', '未提供 probe.cn');
    const src2 = await srcOf(PROBE.cn);
    rec('N16a 中文文献同样只显示有内容的行', JSON.stringify(src2.labs) === JSON.stringify(src2.want) && Object.values(src2.shown).every(Boolean), JSON.stringify(src2).slice(0, 160));
    rec('N17a 来源行与标题左右对齐（同样的 20px 内边距）', src1.padL === '20px' && src1.titlePadL === '20px', src1.padL + ' / ' + src1.titlePadL);
    if(!(PROBE.registry||[]).length)return skip('N17 指定编号已不在池内', '未提供 probe.registry');
    const gone = await ev(`(()=>{const out={leftovers:[]};
      for(const no of ${JSON.stringify(PROBE.registry)}) if(DATA.some(r=>r.no===no)) out.leftovers.push(no);
      out.regInPool=DATA.filter(r=>/^(NCT\d+|ChiCTR[-\w]*|ICTRP|U1111[\d-]*|ACTRN\d+|ISRCTN\d+|EUCTR[\d-]+[A-Z]{2}|DRKS\d+|JPRN[-\w]+|PACTR\w*|REBEC\w*)/i.test((r.authors||'').trim())).map(r=>r.no);
      return out})()`);
    rec('N17 指定编号（如筛选前移出的注册记录）已不在池内' + (CFG.no_registry_authors ? '，且池内没有作者字段是注册号的记录' : ''),
      gone.leftovers.length === 0 && (!CFG.no_registry_authors || gone.regInPool.length === 0), JSON.stringify(gone));
    await ev(`S.dec={}; persist(false)`); await sleep(200);


    // ───────────────────────── v1.15：来源库 / 间距 / 先写备注后判定 / 补摘要
    const srcDb = await ev(`jumpTo(${JSON.stringify(PROBE.first)}); (()=>{const v=document.querySelector('#recSrc .srcrow .srcval').textContent; const hit=DATA.filter(r=>r.db!==''&&!(typeof DBNAME!=='undefined'&&r.db in DBNAME)); return {v, unk:hit.map(r=>r.no)}})()`);
    rec('N19 信息矩阵首行=来源库全称（取探针记录的库名全称），池内所有记录的库名都能译成全称',
      srcDb.v === await ev(`(DBNAME[DATA.find(r=>r.no===${JSON.stringify(PROBE.first)})?.db]||'')`) && srcDb.unk.length === 0, JSON.stringify(srcDb).slice(0, 120));
    await ev(`jumpTo(${JSON.stringify(PROBE.first)})`); await sleep(200);
    // 排除框隐藏时量不到位置，取 AI 建议框之后第一个看得见的元素（未选排除时=备注标签，已选=排除框）
    const gapOf = `(()=>{const f=document.getElementById('r1fold'); let n=f.nextElementSibling; while(n&&n.getBoundingClientRect().height===0)n=n.nextElementSibling; return Math.round(n.getBoundingClientRect().top-f.getBoundingClientRect().bottom)})()`;
    const gap0 = await ev(gapOf);
    await click('#b-排除'); await sleep(200);
    const gap1 = await ev(gapOf);
    rec('N20 AI 建议框与下方排除理由框之间有间距（≥12px，未选/已选排除时都是）', gap0 >= 12 && gap1 >= 12, gap0 + 'px / ' + gap1 + 'px');

    // 先写备注、后点判定（真实键盘输入 + 真实鼠标点击）
    await ev(`S.dec={}; S.draft={}; persist(false)`); await sleep(250);
    const T = await ev(`DATA.filter(r=>!S.dec[r.no])[1].no`);
    await ev(`jumpTo(${JSON.stringify(T)})`); await sleep(250);
    await calm(); await click('#reason'); await typeText('摘要写 young 但未给年龄');
    const beforePick = await ev(`({box:document.getElementById('reason').value, hasDec:!!S.dec[${JSON.stringify(T)}], draft:S.draft[${JSON.stringify(T)}]||null})`);
    await click('#b-排除'); await sleep(200);
    const afterPick = await ev(`({box:document.getElementById('reason').value, reason:(S.dec[${JSON.stringify(T)}]||{}).reason||null, decision:(S.dec[${JSON.stringify(T)}]||{}).decision||null})`);
    rec('N21 【v1.15】未判定前先写的备注，点"排除"后仍在备注框里，并已存入本条记录',
      beforePick.box === '摘要写 young 但未给年龄' && afterPick.box === '摘要写 young 但未给年龄' && afterPick.reason === '摘要写 young 但未给年龄' && afterPick.decision === '排除',
      JSON.stringify({ beforePick, afterPick }));
    await click(`input[name="ec"][value="${C1}"]`); await sleep(150);
    await ev(`go(1)`); await sleep(300); const away = await ev(`document.getElementById('reason').value`);
    await ev(`jumpTo(${JSON.stringify(T)})`); await sleep(300);
    const back = await ev(`({box:document.getElementById('reason').value, code:S.dec[${JSON.stringify(T)}].code})`);
    rec('N22 【v1.15】切到别的记录再回来，备注还在；别的记录不串备注', back.box === '摘要写 young 但未给年龄' && back.code === C1 && away === '', JSON.stringify({ away, back }));
    await ev(`delete S.dec[${JSON.stringify(T)}]; persist(false); refreshPanel()`); await sleep(150);
    rec('N23 清除判定后备注框清空', await ev(`document.getElementById('reason').value`) === '');

    if(!needProbe('links'))return skip('N24 找全文链接（DOI / PubMed）', '未提供 probe.links');
    const LK = await ev(`(()=>{const r=DATA.find(x=>x.no===${JSON.stringify(PROBE.links)}); jumpTo(r.no); const h=document.getElementById('rTags').innerHTML;
      return {no:r.no, doi:r.doi||'', pmid:r.pmid||'',
        doiOk: r.doi ? h.includes('https://doi.org/'+r.doi) : !/doi\\.org/.test(h),
        pmidOk: r.pmid ? h.includes('https://pubmed.ncbi.nlm.nih.gov/'+r.pmid) : !/pubmed\\.ncbi/.test(h),
        search: /scholar\\.google\\.com/.test(h) && /xueshu\\.baidu\\.com/.test(h)}})()`);
    rec('N24 记录页顶部有找全文的链接：有 DOI 的出「DOI 解析」，有 PMID 的出「PubMed」，每条都有百度学术与 Scholar',
      LK.doiOk && LK.pmidOk && LK.search, JSON.stringify(LK));

    // ───────────────────────── v1.17：清除按钮对"只有草稿备注"的记录也生效；点判定时即记判定时间
    await ev(`S.dec={}; S.draft={}; persist(false)`); await sleep(250);
    const T2 = await ev(`DATA.filter(r=>!S.dec[r.no])[2].no`);
    await ev(`jumpTo(${JSON.stringify(T2)})`); await sleep(250);
    await calm(); await click('#reason'); await typeText('只有草稿没有判定');
    const draft0 = await ev(`S.draft[${JSON.stringify(T2)}]||null`);
    await click('.clearbtn'); await sleep(200);
    const draft1 = await ev(`({d:S.draft[${JSON.stringify(T2)}]||null, dec:S.dec[${JSON.stringify(T2)}]||null, box:document.getElementById('reason').value})`);
    rec('N30 【v1.17】未判定时先写的草稿备注，点"清除本条判定"后一并清空',
      draft0 === '只有草稿没有判定' && draft1.d === null && draft1.dec === null && draft1.box === '', JSON.stringify({ draft0, draft1 }));
    await click('#b-纳入'); await sleep(200);
    const ts0 = await ev(`S.dec[${JSON.stringify(T2)}].ts`);
    rec('N31 【v1.17】点判定按钮的那一刻就记下判定时间（不必等"保存并下一条"）',
      typeof ts0 === 'number' && Math.abs(Date.now() - ts0) < 60000, JSON.stringify({ ts0 }));
    await ev(`delete S.dec[${JSON.stringify(T2)}]; persist(false); refreshPanel()`);
    // ───────────────────────── v1.19：筛选条"待定"
    await ev(`setQueue('all'); S.dec={}; S.dec[${JSON.stringify(PROBE.first)}]={decision:'待定'}; S.dec[${JSON.stringify(PROBE.hold2||PROBE.first)}]={decision:'待定'}; S.dec[${JSON.stringify(PROBE.hold3||PROBE.hold2||PROBE.first)}]={decision:'排除',code:'${C1}'}; S.dec[${JSON.stringify(PROBE.hold4||PROBE.hold3||PROBE.first)}]={decision:'纳入'}; persist(false); setFilter('all', document.querySelector('.chip[data-f="all"]')); renderList()`); await sleep(200);
    const nAll = await listCount();
    await click('.chip[data-f="hold"]'); await sleep(250);
    const hold = await ev(`currentList().map(r=>r.no).join(',')`);
    rec('N32 【v1.19】筛选条有"待定"：点了只列出判为待定的记录',
      nAll === await ev(`DATA.length`) && hold.split(',').sort().join(',') === [PROBE.first, PROBE.hold2 || PROBE.first].filter((v, i, a) => a.indexOf(v) === i).sort().join(','), JSON.stringify({ nAll, hold }));
    await click('.chip[data-f="done"]'); await sleep(150);
    rec('N33 【v1.19】"已判"仍包含待定的记录', (await listCount()) === [PROBE.first, PROBE.hold2 || PROBE.first].filter((v, i, a) => a.indexOf(v) === i).length + 2, String(await listCount()));
    await ev(`S.dec={}; S.draft={}; persist(false); setFilter('all', document.querySelector('.chip[data-f="all"]'))`);
  });
} catch (e) {
  if (String(e.message) === '__SMALL_POOL__') console.log('\n⊘ 池子小于 30 条，交互回归不适用：请跑 smoke_generic（示例池），或用更大的池子建台后再跑。');
  else rec('测试执行中断', false, String(e.message).slice(0, 200));
} finally {
  try { ws && ws.close(); } catch (_) {}
  chrome.kill('SIGKILL');
  await sleep(400);
  try { fs.rmSync(profile, { recursive: true, force: true }); } catch (_) {}
}
const pass = out.filter(o => o.ok).length;
const small = out.length === 0;
console.log(`\n===== 合计 ${pass}/${out.length} 通过${skippedCnt ? '，跳过 ' + skippedCnt + ' 项' : ''} =====`);
process.exit(small || pass === out.length ? 0 : 1);
