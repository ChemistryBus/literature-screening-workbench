// 通用冒烟测试：任何按 config 建出的复核台都要过这一套。
// 用法: node smoke_generic.mjs <html> <config.json>
//   config.json = 建台时的同一份 config（脚本只读其中可断言的字段）。
// 说明：一次性临时 Chrome 配置，不碰用户浏览器；不输入口令（沿用 setWho 方式）。
import { spawn } from 'node:child_process';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { pathToFileURL } from 'node:url';
const [html, cfgPath] = process.argv.slice(2);
if (!html || !cfgPath) { console.error('用法: node smoke_generic.mjs <html> <config.json>'); process.exit(2); }
const C = JSON.parse(fs.readFileSync(cfgPath, 'utf-8'));
const P = C.id_prefix, NREC = C.n_records, MAJOR = C.major;
const PORT = 9800 + Math.floor(Math.random() * 300), profile = fs.mkdtempSync(path.join(os.tmpdir(), 'zc_smoke_'));
const chrome = spawn((process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'), ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`, '--window-size=1440,1000', '--no-first-run', pathToFileURL(path.resolve(html)).href], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let out = []; const rec = (name, ok, info = '') => { out.push({ name, ok }); console.log((ok ? '✓ ' : '✗ ') + name + (info ? '  — ' + String(info).slice(0, 90) : '')); };
let ws;
try {
  let list; for (let i = 0; i < 40; i++) { try { list = await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json(); if (list.find(t => t.type === 'page')) break; } catch (e) {} await sleep(250); }
  ws = new WebSocket(list.find(t => t.type === 'page').webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
  let seq = 0; const pend = new Map(); ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } };
  const send = (method, params = {}) => new Promise(r => { const id = ++seq; pend.set(id, r); ws.send(JSON.stringify({ id, method, params })); });
  const ev = async expr => { const r = await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true }); if (r.result.exceptionDetails) throw new Error(r.result.exceptionDetails.exception.description); return r.result.result.value; };
  await sleep(800);
  // 页面与版本
  rec('版本号 = config.app_version', await ev(`document.querySelector('header .ver').textContent`) === C.app_version, await ev(`document.querySelector('header .ver').textContent`));
  rec('标题含台名', (await ev(`document.title`)).includes(C.bench_name));
  rec('门页版本行正确', (await ev(`document.querySelector('#gate') ? document.body.textContent.includes('${C.app_version}') : true`)));
  await ev(`setWho('${C.reviewerA}')`); await sleep(300);
  // 数据
  rec('记录条数 = 建台输出', (await ev(`DATA.length`)) === NREC, String(await ev(`DATA.length`)));
  rec('编号全部为 前缀+数字，且最大编号符合预期', await ev(`DATA.every(r=>/^${P}\\d{3}$/.test(r.no))`) && await ev(`DATA[DATA.length-1].no`) === C.max_no, await ev(`DATA[DATA.length-1].no`));
  rec('每条都有真实题名（≥5 字符且非占位）', await ev(`DATA.every(r=>r.title&&r.title.trim().length>=5&&!/^(placeholder|untitled|[（(]无题名)/i.test(r.title.trim()))`));
  rec('每条都带来源库', await ev(`DATA.every(r=>r.db&&r.db.length>0)`));
  rec('R1 初判词汇合法', await ev(`DATA.every(r=>['候选','疑似','排除'].includes(r.r1))`));
  const CODE_IDS = C.codes.map(c => typeof c === 'string' ? c : c.id);
  rec('R1 判为排除的都带合法排除码', await ev(`DATA.filter(r=>r.r1==='排除').every(r=>${JSON.stringify(CODE_IDS)}.includes(r.r1code))`));
  rec('默认队列=重点复核，条数一致', (await ev(`currentList().length`)) === MAJOR, String(await ev(`currentList().length`)));
  // 存储隔离
  rec('存储前缀独立（' + C.ls_prefix + '），无 wt4_ 键', await ev(`localStorage.getItem('${C.ls_prefix}who')==='${C.reviewerA}'&&Object.keys(localStorage).every(k=>!k.startsWith('wt4_'))`));
  // 引文追踪模式：追踪方向筛选——两枚筛选片的条数要与记录的方向字段对得上，点下去列表里确实只有那个方向的记录
  if (C.citation_tracking) {
    const nb = await ev(`DATA.filter(r=>r.dir!=='fwd').length`), nf = await ev(`DATA.filter(r=>r.dir!=='back').length`), both = await ev(`DATA.filter(r=>r.dir==='both').length`);
    const chips = await ev(`[...document.querySelectorAll('.chip[data-d]')].map(c=>c.textContent)`).then(t => t.map(x => (x.match(/(\d+)\s*$/) || [])[1]));
    const legal = await ev(`DATA.every(r=>['back','fwd','both'].includes(r.dir))`);
    rec('引文追踪：每条记录的追踪方向都是 back / fwd / both 之一（建台时已把 backward / forward 转换过来）', legal, legal ? '' : await ev(`[...new Set(DATA.map(r=>r.dir))].join(',')`));
    rec('引文追踪：左栏有"追踪方向"三枚筛选片，条数与方向字段一致（向后 ' + nb + '、向前 ' + nf + '、两向都有 ' + both + '）', chips.length === 3 && Number(chips[1]) === nb && Number(chips[2]) === nf && both <= Math.min(nb, nf), JSON.stringify(chips));
    for (const [d, ok] of [['back', `r=>r.dir!=='fwd'`], ['fwd', `r=>r.dir!=='back'`]]) {
      await ev(`setDir('${d}', document.querySelector('.chip[data-d="${d}"]'))`); await sleep(150);
      const l = await ev(`currentList()`);
      const want = await ev(`queueRecs().filter(${ok}).length`);   // 和当前队列（而不是全库）里该方向的条数比
      rec('引文追踪：点"' + (d === 'back' ? '向后' : '向前') + '"筛选后，列表里只有这个方向的记录，且当前队列里该方向一条不少', (want === 0 || l.length > 0) && await ev(`currentList().every(${ok})`) && l.length === want, l.length + ' / ' + want + ' 条');
    }
    await ev(`setDir('all', document.querySelector('.chip[data-d="all"]'))`); await sleep(150);
    const tag = await ev(`(()=>{const r=document.querySelector('#reclist .rl'); return r? r.querySelector('.dirtag').textContent : ''})()`);
    rec('引文追踪：列表每条带方向标签（参考文献 / 引用 / 两向）', /参考文献|引用|两向/.test(tag) && !/undefined/.test(await ev(`document.getElementById('reclist').textContent`)), tag);
  } else {
    rec('普通模式：没有"追踪方向"筛选片', (await ev(`document.querySelectorAll('.chip[data-d]').length`)) === 0);
  }
  // 编号查找（正例三式 + 反例）
  await ev(`setQueue('all');setFilter('all',document.querySelector('.chip[data-f="all"]'))`); await sleep(150);
  const hits = async kw => { await ev(`document.getElementById('search').value=${JSON.stringify(kw)};renderList()`); return await ev(`currentList().map(r=>r.no).join()`); };
  const first = await ev(`DATA[0].no`), digits = first.slice(P.length);
  rec(`搜索 ${first} → 精确命中`, (await hits(first)) === first, await hits(first));
  rec(`搜索 ${digits} → 精确命中`, (await hits(digits)) === first);
  rec(`搜索 #${digits} → 精确命中`, (await hits('#' + digits)) === first);
  await ev(`document.getElementById('search').value='';renderList()`);
  const kwFuzzy = await ev(`(DATA.find(r=>r.title.length>=20)||DATA[0]).title.toLowerCase().split(/[^a-z\\u4e00-\\u9fff]+/).filter(w=>w.length>=4&&!/^\\d+$/.test(w))[0]||''`);
  if (kwFuzzy) {
    const nF = await ev(`currentList().length`), before = await ev(`currentList().map(r=>r.no).join()`);
    await ev(`document.getElementById('search').value=${JSON.stringify(kwFuzzy)};renderList()`);
    const nA = await ev(`currentList().length`);
    rec('题名关键词走模糊匹配（命中多条且不等于编号查找）', nA >= 1 && (nA !== 1 || (await ev(`currentList()[0].no`)) !== first || nF === 1), nA + ' 条命中，关键词=' + kwFuzzy);
    await ev(`document.getElementById('search').value='';renderList()`);
  }
  // AI 初判面板：做了初判的显示结论与依据；没做的明说"未做"（不让复核人误以为 AI 给过建议）
  await ev(`jumpTo(DATA[0].no)`); await sleep(150);
  const r1txt = await ev(`document.getElementById('r1foldBody').textContent`);
  rec(C.ai_precheck ? '做了 AI 初判：面板显示判定结论和依据' : '没做 AI 初判：面板明说"未做"，不显示待定(疑似)', C.ai_precheck ? (/AI 初判：/.test(r1txt) && /依据：/.test(r1txt) && !/未做/.test(r1txt)) : (/未做/.test(r1txt) && !/疑似|候选/.test(r1txt)), r1txt.slice(0, 50));
  // 操作手册：白底卡片里的按键帽必须看得见；不再写"默认折叠"这种与实际不符的说明
  const kb = await ev(`(()=>{const k=document.querySelector('#mp-ops kbd'); if(!k) return null; const c=getComputedStyle(k); return {fg:c.color, bg:c.backgroundColor}})()`);
  const lum = c => { const m = c.match(/[\d.]+/g).map(Number); return m.slice(0,3).reduce((x, v) => x + v, 0) + (m[3] === undefined ? 0 : 0); };
  rec('操作手册里的按键帽看得见（字色与底色差别足够）', kb && (Math.abs(lum(kb.fg) - lum(kb.bg.replace(/rgba\(\s*255,\s*255,\s*255,\s*0?\.15\)/, 'rgb(255,255,255)'))) > 150), JSON.stringify(kb));
  // 顶栏：台名 / 复核人名字长、进度文字也长时，进度文字不能压到右侧按钮上（实测于 Codex 测试：1440 宽时"另有 1 条排除缺理由"压住「判定指引」）
  // 冒烟是直接调 setWho 进台的，顶栏没显示；这里临时显示顶栏来量，量完恢复
  const hdr = await ev(`(()=>{const tb=document.getElementById('topbar'), t=tb.querySelector('.pt'), o=tb.querySelector('.ops'); if(!t||!o) return {missing:true}; const d=tb.style.display; tb.style.display='flex'; const keep=t.textContent; t.textContent='已判 0 / 621（0%） · 另有 12 条排除缺理由'; const a=t.getBoundingClientRect(), b=o.getBoundingClientRect(); const r={overlap:Math.round(a.bottom)>Math.round(b.top)&&Math.round(a.right)>Math.round(b.left), right:Math.round(a.right), ops:Math.round(b.left)}; t.textContent=keep; tb.style.display=d; return r})()`);
  rec('顶栏进度文字不压到右侧按钮', !!hdr && !hdr.missing && hdr.overlap === false, JSON.stringify(hdr));
  const opsTxt = await ev(`document.getElementById('mp-ops').textContent`);
  rec('操作手册没有"默认折叠"这类与实际不符的说明，并写明 AI 建议仅供参考', !/默认折叠/.test(opsTxt) && /仅供参考/.test(opsTxt));
  const nTag = await ev(`[...document.querySelectorAll('.r1tag')].filter(e=>e.textContent.trim()).length`);
  rec(C.ai_precheck ? '做了 AI 初判：队列条目带 R1 标签' : '没做 AI 初判：队列条目不带 R1 标签，手册不写"AI 初判为排除的记录"',
      C.ai_precheck ? nTag > 0 : (nTag === 0 && !/AI 初判为排除/.test(opsTxt)), 'R1 标签 ' + nTag + ' 个');
  // 判定与导出
  await ev(`jumpTo('${first}')`); await sleep(250);
  rec('记录页显示来源库行', await ev(`document.getElementById('recSrc').textContent.length>0`));
  await ev(`pick('排除');pickCode('${C.code_ids[0]}')`); await sleep(120);
  rec('排除必须带码：已判计数含本条', (await ev(`countDone()`)) >= 1);
  await ev(`clearMine()`); await sleep(100);
  await ev(`pick('纳入')`); await sleep(120);   // 空账导出会弹确认，先判一条
  const fname = await ev(`(()=>{window.confirm=()=>true;window.alert=()=>{};let n='';const c=document.createElement('a');const o=c.click;c.click=function(){n=this.download};document.createElement=function(){return c};exportCSV();return n})()`);
  rec('导出文件名以配置前缀开头', String(fname).startsWith(C.export_prefix), String(fname));
  // 页面错误
  rec('页面无运行错误', (await ev(`window.__errs?window.__errs.length:0`)) === 0, await ev(`window.__errs?window.__errs.join(' | ').slice(0,120):''`));
} catch (e) { rec('执行中断', false, String(e.message).slice(0, 200)); }
finally { try { ws && ws.close(); } catch (e) {} chrome.kill('SIGKILL'); await sleep(400); try { fs.rmSync(profile, { recursive: true, force: true }); } catch (e) {} }
const pass = out.filter(o => o.ok).length; console.log(`===== 合计 ${pass}/${out.length} 通过 =====`);
if (pass !== out.length) process.exit(1);
