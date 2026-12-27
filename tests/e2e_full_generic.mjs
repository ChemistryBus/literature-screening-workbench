// 双人端到端测试：三个互相隔离的浏览器配置（相当于三台电脑）
//   W  = 复核人A的电脑   Z = 复核人B的电脑   W2 = A的"新电脑"（验证备份恢复）
//   → 各自判定并【真实导出】CSV（走浏览器的真实下载）
//   → 把对方真实导出的文件【真实导入】一致性复核页
//   → 核对 κ 与分歧清单 → 真实导出 R3 分歧清单（双方各导一份，互为镜像）
//   → 刷新页面看是否保持；换一台电脑用"导入备份"恢复后逐条比对
// 用法: node tests/e2e_full_generic.mjs <复核台.html> <输出目录> [测试配置.json]（测试配置由 tests/make_test_config.py 生成）
// 说明: 使用临时 profile，不会触碰用户真实 Chrome；判定数据由固定种子生成并写入 plan.json，
//       供独立程序（tests/xcheck_generic.py + scripts/merge_generic.py）交叉核对。
//       输出目录务必放在项目之外——里面是【假判定】的 CSV，绝不能混进正式存档。
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const [,, htmlPath, outRoot, cfgPath] = process.argv;
if (!htmlPath || !outRoot) { console.error('用法: node e2e_full_generic.mjs <工作台html> <输出目录> [config.json]'); process.exit(2); }
// 通用版配置：口令 / 复核人姓名 / 编号前缀 / 总条数 / 存储前缀（与 regression_generic 同一套 config 可复用）
const CFG = JSON.parse(fs.readFileSync(cfgPath || new URL('./test_config_example.json', import.meta.url), 'utf-8'));
const A_ = CFG.reviewerA, B_ = CFG.reviewerB, PFX = CFG.id_prefix, LS_ = CFG.ls_prefix, PW = CFG.password;
const TOTAL = CFG.id_max || CFG.n_records;   // 编号的最大序号（有空号的池子 ≠ 条数）
if (!TOTAL) { console.error('测试配置缺 id_max / n_records'); process.exit(2); }
const CODES = (CFG.code_ids || (CFG.codes || []).map(c => typeof c === 'string' ? c : c.id)).filter(Boolean);
if (!CODES.length) { console.error('测试配置缺 codes（排除码）'); process.exit(2); }
const EXPORT_ = CFG.export_prefix || 'R2复核结果_', EXPORT_R3_ = CFG.export_prefix_r3 || 'R3分歧清单_';
const CHROME = (process.env.CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome');
const PAGE_URL = pathToFileURL(path.resolve(htmlPath)).href;
const stamp = new Date().toISOString().replace(/[-:]/g, '').replace(/\..+/, '');
const outDir = path.join(path.resolve(outRoot), 'run_' + stamp);
const dl = { W: path.join(outDir, 'downloads_' + A_), Z: path.join(outDir, 'downloads_' + B_) };
const sent = path.join(outDir, 'sent');           // 模拟"发给对方"的那份文件
fs.mkdirSync(sent, { recursive: true });

const sleep = ms => new Promise(r => setTimeout(r, ms));
const out = { checks: [] };
const log = (m) => console.log(m);
// 断言只记录、不中断：一次跑完所有阶段，最后统一判定
const check = (name, cond, detail) => { out.checks.push({ name, ok: !!cond, detail }); log((cond ? '  ✓ ' : '  ✗ ') + name + (detail === undefined ? '' : '：' + (typeof detail === 'string' ? detail : JSON.stringify(detail)))); };

// ───────────────────────── 判定方案（固定种子）
// v1.11：11 条 CENTRAL 注册记录已移出筛选池（编号保留不复用）
const REMOVED = new Set(CFG.removed_ids || []);
const IDS = Array.from({ length: TOTAL }, (_, i) => PFX + String(i + 1).padStart(3, '0')).filter(id => !REMOVED.has(id));
const N = IDS.length;
if (N < 30) { console.error(`池子只有 ${N} 条：双人全流程测试需要至少 30 条记录的复核台（示例池请跑 smoke_generic）`); process.exit(2); }
const SPLIT = Math.max(1, Math.floor(N * 0.97));   // B 先判约 97%，剩下留到后面再判（模拟"还没判完"）
function makePlan() {
  let s = 20261125 >>> 0;
  const rnd = () => { s = (Math.imul(s, 1664525) + 1013904223) >>> 0; return s / 4294967296; };
  const codes = CODES;
  const other = c => codes[(codes.indexOf(c) + 1 + Math.floor(rnd() * (codes.length - 1))) % codes.length];
  const base = () => { const r = rnd(); if (r < 0.80) return { d: '排除', c: codes[Math.floor(rnd() * codes.length)] }; if (r < 0.95) return { d: '待定' }; return { d: '纳入' }; };
  const flip = x => { const r = rnd();
    if (x.d === '排除') return r < 0.7 ? { d: '待定' } : { d: '纳入' };
    if (x.d === '待定') return r < 0.8 ? { d: '排除', c: codes[Math.floor(rnd() * codes.length)] } : { d: '纳入' };
    return r < 0.6 ? { d: '待定' } : { d: '排除', c: codes[Math.floor(rnd() * codes.length)] }; };
  const why = Object.fromEntries(codes.map((c, i) => [c, '排除理由示例 ' + (i + 1)]));
  const reason = (i, x) => {
    if (x.d === '纳入') return '';
    if (x.d === '待定') return i % 3 === 0 ? '年龄跨度大，需全文确认"亚组"' : (i % 3 === 1 ? '年龄未明示，需全文' : '');
    return i % 97 === 0 ? why[x.c] + ', 含"逗号"和"引号"测试' : why[x.c];
  };
  const plan = { W: {}, Z: {} };
  IDS.forEach((id, i) => {
    const b = base();
    const w = rnd() < 0.95 ? b : flip(b);
    let z = rnd() < 0.94 ? b : flip(b);
    if (w.d === '排除' && z.d === '排除') z = { d: '排除', c: rnd() < 0.90 ? w.c : other(w.c) };
    plan.W[id] = { d: w.d, c: w.c || '', r: i === 50 ? reason(i, w) + '\n第二行备注' : reason(i, w) };
    plan.Z[id] = { d: z.d, c: z.c || '', r: reason(i, z) };
  });
  // 保证 R3 分歧清单里一定有"换行 + 逗号 + 引号"的备注：写进第一条主分歧与第一条代码差异
  const SPECIAL = '含"逗号"、和\n换行的备注, 另有"引号"';
  const firstMajor = IDS.find(id => plan.W[id].d !== plan.Z[id].d) || IDS[0];
  const firstCode = IDS.find(id => plan.W[id].d === '排除' && plan.Z[id].d === '排除' && plan.W[id].c !== plan.Z[id].c) || IDS.find(id => id !== firstMajor) || IDS[0];
  for (const id of [firstMajor, firstCode]) { plan.W[id].r += (plan.W[id].r ? '；' : '') + SPECIAL; plan.Z[id].r += (plan.Z[id].r ? '；' : '') + SPECIAL; }
  plan._special = { firstMajor, firstCode };
  return plan;
}

// ───────────────────────── 浏览器客户端
class Client {
  constructor(name, port) { this.name = name; this.port = port; this.seq = 0; this.pending = new Map(); this.dl = new Map(); this.dialogs = []; }
  async launch() {
    this.profile = fs.mkdtempSync(path.join(os.tmpdir(), 'zc_e2e_' + this.name + '_'));
    this.proc = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${this.port}`, `--user-data-dir=${this.profile}`,
      '--window-size=1440,1000', '--no-first-run', '--no-default-browser-check', PAGE_URL], { stdio: 'ignore' });
    for (let i = 0; i < 80; i++) {
      await sleep(250);
      try {
        const tabs = await (await fetch(`http://127.0.0.1:${this.port}/json`)).json();
        const page = tabs.find(t => t.type === 'page');
        if (!page) continue;
        if (!this.ws) {
          this.ws = new WebSocket(page.webSocketDebuggerUrl);
          await new Promise((res, rej) => { this.ws.addEventListener('open', res); this.ws.addEventListener('error', rej); });
          this.ws.addEventListener('message', m => { const d = JSON.parse(m.data); if (!d.id) { this.onEvent(d); return; } const p = this.pending.get(d.id); if (!p) return; this.pending.delete(d.id); d.error ? p.rej(new Error(JSON.stringify(d.error))) : p.res(d.result); });
          await this.send('Runtime.enable'); await this.send('Page.enable'); await this.send('DOM.enable');
        }
        if (await this.ev(`document.readyState==='complete' && typeof S!=='undefined' && !!document.getElementById('gate')`)) return;
      } catch (e) { if (this.ws) { try { this.ws.close(); } catch (_) {} this.ws = null; } }
    }
    throw new Error(this.name + '：浏览器未能就绪');
  }
  onEvent(d) {
    if (d.method === 'Browser.downloadWillBegin') this.dl.set(d.params.guid, { guid: d.params.guid, begin: Date.now(), name: d.params.suggestedFilename });
    else if (d.method === 'Browser.downloadProgress') { const g = this.dl.get(d.params.guid); if (g) Object.assign(g, d.params); }
    else if (d.method === 'Page.fileChooserOpened' && this._fc) { const h = this._fc; this._fc = null; h.res(d.params); }
    else if (d.method === 'Page.javascriptDialogOpening') { this.dialogs.push({ type: d.params.type, message: d.params.message }); this.send('Page.handleJavaScriptDialog', { accept: true }).catch(() => { }); }
  }
  send(method, params = {}) { return new Promise((res, rej) => { const id = ++this.seq; this.pending.set(id, { res, rej }); this.ws.send(JSON.stringify({ id, method, params })); }); }
  async ev(expr) {
    const r = await this.send('Runtime.evaluate', { expression: expr, returnByValue: true });
    if (r.exceptionDetails) throw new Error(this.name + '：' + ((r.exceptionDetails.exception && r.exceptionDetails.exception.description) || JSON.stringify(r.exceptionDetails)).slice(0, 200));
    return r.result.value;
  }
  async press(k) {
    const map = { Enter: { key: 'Enter', code: 'Enter', vk: 13, text: '\r' } };
    const d = map[k];
    await this.send('Input.dispatchKeyEvent', { type: 'keyDown', key: d.key, code: d.code, windowsVirtualKeyCode: d.vk, nativeVirtualKeyCode: d.vk, text: d.text });
    await this.send('Input.dispatchKeyEvent', { type: 'keyUp', key: d.key, code: d.code, windowsVirtualKeyCode: d.vk, nativeVirtualKeyCode: d.vk });
    await sleep(150);
  }
  async typeText(t) { await this.send('Input.insertText', { text: t }); await sleep(150); }
  async click(sel) {
    const pt = await this.ev(`(()=>{const e=document.querySelector(${JSON.stringify(sel)}); if(!e) return null;
      e.scrollIntoView({block:'center'}); const b=e.getBoundingClientRect(); const x=b.left+b.width/2, y=b.top+b.height/2; const top=document.elementFromPoint(x,y);
      return {x,y,self:top===e||e.contains(top)}})()`);
    if (!pt) throw new Error(this.name + '：找不到元素 ' + sel);
    if (!pt.self) throw new Error(this.name + '：' + sel + ' 被遮挡');
    await this.send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: pt.x, y: pt.y });
    await this.send('Input.dispatchMouseEvent', { type: 'mousePressed', x: pt.x, y: pt.y, button: 'left', clickCount: 1 });
    await this.send('Input.dispatchMouseEvent', { type: 'mouseReleased', x: pt.x, y: pt.y, button: 'left', clickCount: 1 });
    await sleep(250);
  }
  async allowDownloads(dir) {
    fs.mkdirSync(dir, { recursive: true }); this.dlDir = dir;
    await this.send('Browser.setDownloadBehavior', { behavior: 'allow', downloadPath: dir, eventsEnabled: true });
  }
  // 以浏览器自己的下载事件为准：点击之后新开始、且已 completed 的那个下载。
  // 不能靠"出现了新文件名"判断——同一天第二次导出文件名相同，会原地覆盖。
  async clickAndDownload(sel) {
    const since = Date.now();
    await this.click(sel);
    for (let i = 0; i < 200; i++) {
      for (const g of this.dl.values()) if (g.begin >= since && g.state === 'completed') { await sleep(300); return g.filePath; }
      await sleep(150);
    }
    const seen = [...this.dl.values()].map(g => g.name + ':' + (g.state || 'willBegin')).join(' | ');
    throw new Error(this.name + '：下载超时（收到的下载事件：' + (seen || '无') + '）');
  }
  async attachFile(sel, file) {
    const { root } = await this.send('DOM.getDocument', { depth: 0 });
    const { nodeId } = await this.send('DOM.querySelector', { nodeId: root.nodeId, selector: sel });
    await this.send('DOM.setFileInputFiles', { nodeId, files: [file] });
  }
  // 像真人一样：点界面上的"导入"按钮 → 浏览器弹出文件选择框 → 选中文件。
  // （直接对隐藏 input 设置文件会由浏览器触发 change；再手动 dispatch 一次会导致导入跑两遍）
  async pickFile(buttonSel, file) {
    await this.send('Page.setInterceptFileChooserDialog', { enabled: true });
    const opened = new Promise((res, rej) => { this._fc = { res, rej }; });
    await this.click(buttonSel);
    const openedEv = await Promise.race([opened, sleep(5000).then(() => { throw new Error(this.name + '：点击后没有弹出文件选择框'); })]);
    await this.send('DOM.setFileInputFiles', { backendNodeId: openedEv.backendNodeId, files: [file] });
  }
  async wheel(dy) { await this.send('Input.dispatchMouseEvent', { type: 'mouseWheel', x: 700, y: 450, deltaX: 0, deltaY: dy }); await sleep(450); }
  async reload() {
    await this.send('Page.reload');
    for (let i = 0; i < 80; i++) {
      await sleep(250);
      try { if (await this.ev(`document.readyState==='complete' && typeof S!=='undefined' && document.querySelectorAll('.appver').length>0`)) { await sleep(500); return; } } catch (e) { }
    }
    throw new Error(this.name + '：刷新后页面未就绪');
  }
  async shot(name) { const r = await this.send('Page.captureScreenshot', { format: 'png' }); fs.writeFileSync(path.join(outDir, name), Buffer.from(r.data, 'base64')); }
  close() { try { this.ws && this.ws.close(); } catch (_) {} try { this.proc.kill('SIGKILL'); } catch (_) {} }
}

// 解锁：输完口令后等密码门确实关上、上次身份确实恢复（机器负载高时要两三秒）；没解开就重试，最多 3 次
const unlock = async (c) => {
  for (let i = 0; i < 3; i++) {
    await c.ev(`document.getElementById('gatePass').value=''`); await c.click('#gatePass'); await c.typeText(PW); await c.press('Enter');
    for (let j = 0; j < 24; j++) {
      await sleep(250);
      try { if (await c.ev(`getComputedStyle(document.getElementById('gate')).display==='none'`)) { await sleep(600); return true; } } catch (e) { }
    }
  }
  return false;
};
const inject = (c, planObj, limit) => c.ev(`(()=>{const plan=${JSON.stringify(planObj)}; const keys=Object.keys(plan).slice(0,${limit}); S.dec={};
  for(const k of keys){const p=plan[k]; const d={decision:p.d}; if(p.c)d.code=p.c; d.reason=p.r; d.reviewer=S.who; d.ts=1700000000000; S.dec[k]=d;}
  persist(false); updateStats(); renderList(); renderCur(); return countDone()})()`);
const readCmp = (c) => c.ev(`({k:(document.querySelector('#kappaBox .kv')||{textContent:''}).textContent.trim(),
  box:document.getElementById('kappaBox').textContent.replace(/\\s+/g,' ').trim(),
  rows:document.querySelectorAll('#cmpDisagree .dg').length,
  major:document.querySelectorAll('#cmpDisagree .dg.major').length,
  diffcode:document.querySelectorAll('#cmpDisagree .dg.diffcode').length,
  sum:document.getElementById('cmpSummary').textContent.replace(/\\s+/g,' ').trim(),
  peer:document.getElementById('peerInfo').textContent.trim(),
  stats:[...document.querySelectorAll('#cmpStats tr')].map(tr=>[...tr.children].map(td=>td.textContent.trim()))})`);
const SEL = {
  peerBtn: `button[onclick="document.getElementById('peerFile').click()"]`,
  impBtn: `button[onclick="document.getElementById('impFile').click()"]`,
  cmpBtn: `header button[onclick*="showPage('cmp')"]`,
  opsBtn: `header button[onclick*="showPage('ops')"]`,
};
const snap = (tag, file) => { const dst = path.join(sent, tag + '__' + path.basename(file)); fs.copyFileSync(file, dst); return dst; };
const prog = (c) => c.ev(`document.getElementById('progText').textContent`);
const toast = (c) => c.ev(`document.getElementById('toast').textContent`);
const stage = async (title, fn) => { log('\n' + title); try { await fn(); } catch (e) { check(title + '（阶段完成）', false, String(e.message).slice(0, 300)); } };

const plan = makePlan();
fs.writeFileSync(path.join(outDir, 'plan.json'), JSON.stringify({ meta: { prefix: PFX, total: TOTAL, removed_ids: [...REMOVED], ls_prefix: LS_, reviewers: [A_, B_], split: SPLIT, codes: CODES, ts: new Date(1700000000000).toISOString() }, ...plan }));

const W = new Client('W', 9700), Z = new Client('Z', 9701), W2 = new Client('W2', 9702);
try {
  // ── ① 复核人A：判完全部记录并真实导出
  await stage(`① 复核人A：判完 ${N} 条 → 导出`, async () => {
    await W.launch(); await W.allowDownloads(dl.W); await unlock(W); await W.click('#welcome .wbtn');
    // 台内记录的题录字段留给独立核对用：导出的作者 / 期刊 / DOI / PMID / 标题必须与它们逐格一致
    fs.writeFileSync(path.join(outDir, 'records.json'), JSON.stringify(await W.ev('DATA.map(r=>({no:r.no,title:r.title,authors:r.authors||"",journal:r.journal||"",doi:r.doi||"",pmid:r.pmid||""}))')));
    out.W_done = await inject(W, plan.W, Infinity); out.W_prog = await prog(W);
    check('判定数 = ' + N, out.W_done === N, out.W_done);
    check('进度文字', out.W_prog === `已判 ${N} / ${N}（100%）`, out.W_prog);
    out.W_file = await W.clickAndDownload('header .hbtn.gold'); out.W_toast = await toast(W); out.W_sent = snap('W_full', out.W_file);
    check('文件名', new RegExp('^' + EXPORT_ + A_ + '_\\d{4}-\\d{2}-\\d{2}_\\d{4}\\.csv$').test(path.basename(out.W_file)), path.basename(out.W_file));
    check('导出提示（全部完成）', out.W_toast === `已导出 ${N} 条（全部完成 ✓），请发送给第一作者`, out.W_toast);
    check('没有弹出任何对话框', W.dialogs.length === 0, W.dialogs);
  });

  // ── ② 复核人B：先只判 ${SPLIT} 条并导出（模拟"还没判完"）
  await stage(`② 复核人B：先判 ${SPLIT} 条 → 导出（未完成状态）`, async () => {
    await Z.launch(); await Z.allowDownloads(dl.Z); await unlock(Z); await Z.click('#welcome .wbtn:nth-of-type(2)');
    out.Z_done1 = await inject(Z, plan.Z, SPLIT); out.Z_prog1 = await prog(Z);
    out.Z_file1 = await Z.clickAndDownload('header .hbtn.gold'); out.Z_toast1 = await toast(Z); out.Z_sent1 = snap('Z_partial', out.Z_file1);
    check('文件名', new RegExp('^' + EXPORT_ + B_ + '_\\d{4}-\\d{2}-\\d{2}_\\d{4}\\.csv$').test(path.basename(out.Z_file1)), path.basename(out.Z_file1));
    check('导出提示（提示还有未完成）', out.Z_toast1 === `已导出 ${SPLIT} 条（尚有 ${N - SPLIT} 条未完成），请发送给第一作者`, out.Z_toast1);
  });

  // ── ③ 复核人A导入对方"未判完"的文件；并试着导入自己的文件（应被拒绝）
  await stage('③ 复核人A导入复核人B的未完成文件', async () => {
    await W.click(SEL.cmpBtn);
    await W.pickFile(SEL.peerBtn, out.Z_sent1); await sleep(1200);
    out.cmp_partial = await readCmp(W);
    log('    ' + out.cmp_partial.sum + ' ｜ κ=' + out.cmp_partial.k);
    check('识别出对方与条数', out.cmp_partial.peer === `已导入 ${B_} 的 ${SPLIT} 条判定。`, out.cmp_partial.peer);
    check(`仅一方已判 = ${N - SPLIT}`, out.cmp_partial.sum.endsWith(`仅一方已判 ${N - SPLIT} 条。`), out.cmp_partial.sum);
    W.dialogs.length = 0;
    await W.pickFile(SEL.peerBtn, out.W_sent); await sleep(900);
    check('导入自己的文件被拒绝（提示 1 次）', W.dialogs.length === 1 && W.dialogs[0].type === 'alert' && W.dialogs[0].message.includes('这是您自己的导出文件'), W.dialogs);
    out.cmp_after_own = await readCmp(W);
    check('被拒绝后对比结果不变', JSON.stringify(out.cmp_after_own) === JSON.stringify(out.cmp_partial));
  });

  // ── ④ 复核人B判完剩余 ${N - SPLIT} 条，再次导出（同名文件）；刷新页面看是否保持
  await stage('④ 复核人B判完 → 同一天再次导出 → 刷新页面', async () => {
    out.Z_done2 = await inject(Z, plan.Z, Infinity); out.Z_prog2 = await prog(Z);
    out.Z_file2 = await Z.clickAndDownload('header .hbtn.gold'); out.Z_toast2 = await toast(Z); out.Z_sent2 = snap('Z_full', out.Z_file2);
    check('导出提示（全部完成）', out.Z_toast2 === `已导出 ${N} 条（全部完成 ✓），请发送给第一作者`, out.Z_toast2);
    out.Z_filesize = [fs.statSync(out.Z_sent1).size, fs.statSync(out.Z_sent2).size];
    check('两次导出路径相同（文件名只差分钟不算）、内容已更新', out.Z_file1.replace(/_\d{4}\.csv$/, '') === out.Z_file2.replace(/_\d{4}\.csv$/, '') && out.Z_filesize[0] !== out.Z_filesize[1], out.Z_filesize);
    await Z.reload();
    out.Z_reload = await Z.ev(`({who:S.who,done:countDone(),main:getComputedStyle(document.getElementById('main')).display,welcome:getComputedStyle(document.getElementById('welcome')).display,gate:getComputedStyle(document.getElementById('gate')).display,topbar:getComputedStyle(document.getElementById('topbar')).display,dec:Object.keys(S.dec).length})`);
    check('刷新后先出口令页（每次打开需口令）', out.Z_reload.gate === 'flex' && out.Z_reload.main === 'none', out.Z_reload.gate);
    await Z.shot('4a_Z_刷新后_口令页.png');
    await unlock(Z); await sleep(500);
    out.Z_restore = await Z.ev(`({who:S.who,done:countDone(),main:getComputedStyle(document.getElementById('main')).display,gate:getComputedStyle(document.getElementById('gate')).display,dec:Object.keys(S.dec).length,toast:document.getElementById('toast').textContent})`);
    check('重新输口令后：身份保持', out.Z_restore.who === B_, out.Z_restore);
    check(`重新输口令后：${N} 条判定都在`, out.Z_restore.done === N && out.Z_restore.dec === N, out.Z_restore);
    check('重新输口令后：直接进入复核台', out.Z_restore.main === 'flex' && out.Z_restore.gate === 'none', out.Z_restore);
    await Z.shot('4b_Z_重新输口令后.png');
  });

  // ── ⑤ 复核人A重新导入对方的完整文件 → κ / 分歧 → 导出 R3 清单
  await stage('⑤ 复核人A导入完整文件 → 导出 R3 分歧清单', async () => {
    await W.pickFile(SEL.peerBtn, out.Z_sent2); await sleep(1500);
    out.cmp_full = await readCmp(W);
    log('    ' + out.cmp_full.sum + ' ｜ κ=' + out.cmp_full.k);
    check('识别出对方与条数', out.cmp_full.peer === `已导入 ${B_} 的 ${N} 条判定。`, out.cmp_full.peer);
    check('仅一方已判 = 0', out.cmp_full.sum.endsWith('仅一方已判 0 条。'), out.cmp_full.sum);
    check(`共同判定 = ${N}`, out.cmp_full.box.includes(`基于双方共同判定的 ${N} 条计算`) || !out.cmp_full.box.includes('仅一方已判定'), out.cmp_full.box);
    check('分歧行数 = 三类之和', out.cmp_full.rows === out.cmp_full.major + out.cmp_full.diffcode, { rows: out.cmp_full.rows, major: out.cmp_full.major, diffcode: out.cmp_full.diffcode });
    await W.ev(`document.getElementById('manualPage').scrollTop=0; document.getElementById('comparePage').scrollTop=0`); await sleep(300);
    out.cmp_band = await W.ev(`Math.round(document.getElementById('manualPage').getBoundingClientRect().height)`);
    check('一致性页上方没有空白带（手册页收起）', out.cmp_band === 0, '空白带高度 = ' + out.cmp_band + 'px');
    await W.shot('5a_W_一致性复核页_顶部.png');
    const k0 = await W.ev(`Math.round(document.getElementById('kappaBox').getBoundingClientRect().top)`);
    await W.wheel(500);
    const k1 = await W.ev(`Math.round(document.getElementById('kappaBox').getBoundingClientRect().top)`);
    check('一致性页可以用滚轮滚动', k1 < k0 - 50, { 滚动前: k0, 滚动后: k1 });
    await W.ev(`document.getElementById('manualPage').scrollTop=0; document.getElementById('comparePage').scrollTop=0`);
    out.cmp_layout = await W.ev(`(()=>{const mp=document.getElementById('manualPage'); const r=e=>{const b=e.getBoundingClientRect();return [e.id||e.className,Math.round(b.top),Math.round(b.height),getComputedStyle(e).display]};
      return {scrollTop:mp.scrollTop,sh:mp.scrollHeight,ch:mp.clientHeight,inner:[...document.querySelectorAll('#manualPage > *')].map(r),cmp:[...document.querySelectorAll('#comparePage > .mp > *')].map(r)}})()`);
    await W.ev(`document.getElementById('kappaBox').scrollIntoView({block:'center'})`); await sleep(500);
    out.cmp_layout_scrolled = await W.ev(`document.getElementById('manualPage').scrollTop`);
    await W.shot('5b_W_一致性复核页_滚到κ.png');
    out.r3_W_file = await W.clickAndDownload('button[onclick="exportDisagree()"]'); out.r3_W_toast = await toast(W); out.r3_W_sent = snap('R3_from_W', out.r3_W_file);
    check('R3 清单文件名', new RegExp('^' + EXPORT_R3_ + A_ + '_vs_' + B_ + '_\\d{4}-\\d{2}-\\d{2}_\\d{4}\\.csv$').test(path.basename(out.r3_W_file)), path.basename(out.r3_W_file));
    check('R3 导出提示的条数 = 页面分歧条数', out.r3_W_toast === '已导出分歧清单 ' + out.cmp_full.rows + ' 条（R3 裁决输入）', out.r3_W_toast);
  });

  // ── ⑥ 复核人B导入复核人A的文件（镜像）：κ 应相同，R3 清单应是同一批记录
  await stage('⑥ 复核人B导入复核人A的文件（镜像核对）', async () => {
    await Z.click(SEL.cmpBtn);
    await Z.pickFile(SEL.peerBtn, out.W_sent); await sleep(1500);
    out.cmp_Z = await readCmp(Z);
    log('    ' + out.cmp_Z.sum + ' ｜ κ=' + out.cmp_Z.k);
    check('镜像：κ 相同', out.cmp_Z.k === out.cmp_full.k, { W: out.cmp_full.k, Z: out.cmp_Z.k });
    check('镜像：三类分歧条数相同', out.cmp_Z.major === out.cmp_full.major && out.cmp_Z.diffcode === out.cmp_full.diffcode && out.cmp_Z.rows === out.cmp_full.rows);
    check(`镜像：识别出复核人A ${N} 条`, out.cmp_Z.peer === `已导入 ${A_} 的 ${N} 条判定。`, out.cmp_Z.peer);
    out.r3_Z_file = await Z.clickAndDownload('button[onclick="exportDisagree()"]'); out.r3_Z_sent = snap('R3_from_Z', out.r3_Z_file);
    check('R3 清单文件名（镜像）', new RegExp('^' + EXPORT_R3_ + B_ + '_vs_' + A_ + '_\\d{4}-\\d{2}-\\d{2}_\\d{4}\\.csv$').test(path.basename(out.r3_Z_file)), path.basename(out.r3_Z_file));
  });

  // ── ⑦ 复核人A换一台电脑：用"导入备份"恢复，逐条比对
  await stage('⑦ 复核人A的"新电脑"：导入备份恢复', async () => {
    await W2.launch(); await unlock(W2); await W2.click('#welcome .wbtn'); await sleep(300);
    out.W2_before = { done: await W2.ev(`countDone()`), toast: await toast(W2) };
    check('新电脑上一开始是 0 条', out.W2_before.done === 0, out.W2_before);
    await W2.click(SEL.opsBtn);
    const m0 = await W2.ev(`document.getElementById('manualPage').scrollTop`);
    await W2.wheel(600);
    const m1 = await W2.ev(`document.getElementById('manualPage').scrollTop`);
    check('操作手册页可以用滚轮滚动', m1 > m0 + 50, { 滚动前: m0, 滚动后: m1 });
    await W2.pickFile(SEL.impBtn, out.W_sent); await sleep(1500);
    out.W2_after = { toast: await toast(W2), prog: await prog(W2),
      diff: await W2.ev(`(()=>{const plan=${JSON.stringify(plan.W)}; let bad=[]; for(const k in plan){const d=S.dec[k]||{}; if(d.decision!==plan[k].d||(d.code||'')!==plan[k].c||(d.reason||'')!==plan[k].r)bad.push(k);} return {bad,withTs:Object.values(S.dec).filter(d=>d.ts).length,n:Object.keys(S.dec).length}})()`) };
    log('    提示：' + out.W2_after.toast + ' ｜ ' + out.W2_after.prog);
    check(`恢复后 ${N} 条判定逐条一致（判定/代码/备注）`, out.W2_after.diff.n === N && out.W2_after.diff.bad.length === 0, { n: out.W2_after.diff.n, bad: out.W2_after.diff.bad.slice(0, 5) });
    check('恢复后进度 100%', out.W2_after.prog === `已判 ${N} / ${N}（100%）`, out.W2_after.prog);
    check('恢复后保留原判定时间', out.W2_after.diff.withTs === N, '带判定时间的条数 = ' + out.W2_after.diff.withTs);
    out.W2_view = await W2.ev(`({main:getComputedStyle(document.getElementById('main')).display,manual:getComputedStyle(document.getElementById('manualPage')).display})`);
    check('恢复后回到复核台（手册页收起）', out.W2_view.main === 'flex' && out.W2_view.manual === 'none', out.W2_view);
    await W2.shot('7_W2_导入备份后.png');
    await W2.allowDownloads(path.join(outDir, 'downloads_' + A_ + '_新电脑'));
    out.W2_file = await W2.clickAndDownload('header .hbtn.gold');
    out.W2_bytes_equal = fs.readFileSync(out.W2_file, 'utf-8') === fs.readFileSync(out.W_sent, 'utf-8');
    check('新电脑上再导出，与原文件逐字节相同', out.W2_bytes_equal);
  });
  // ── ⑧ 文件名日期：把浏览器时钟拨到"北京时间凌晨 2 点"（此时 UTC 还是前一天）
  await stage('⑧ 文件名日期：北京时间 2026-11-26 02:00 导出', async () => {
    await Z.ev(`showPage('review')`);
    out.clock = await Z.ev(`(()=>{const R=Date; const shift=${Date.parse('2026-11-26T02:00:00+08:00')} - R.now();
      const D=function(...a){ return a.length ? new R(...a) : new R(shift+R.now()) }; D.prototype=R.prototype; D.now=()=>shift+R.now(); D.parse=R.parse; D.UTC=R.UTC; window.Date=D;
      return {local:new Date().toString(), utc:new Date().toISOString(), tz:Intl.DateTimeFormat().resolvedOptions().timeZone}})()`);
    check('时钟已拨到北京 11-26 02:00（UTC 仍是 11-25）', out.clock.utc.startsWith('2026-11-25T18:00:00') && out.clock.local.includes('Nov 26 2026 02:00:00'), out.clock);
    out.Z_file3 = await Z.clickAndDownload('header .hbtn.gold');
    check('文件名用本地日期 2026-11-26（不是 UTC 的 11-25）', path.basename(out.Z_file3) === EXPORT_ + B_ + '_2026-11-26_0200.csv', path.basename(out.Z_file3));
  });
} catch (e) {
  out.fatal = String(e.message).slice(0, 300); log('\n✗ 测试中断：' + out.fatal);
} finally {
  W.close(); Z.close(); W2.close(); await sleep(500);
  for (const c of [W, Z, W2]) { try { fs.rmSync(c.profile, { recursive: true, force: true }); } catch (_) {} }
}
out.pass = out.checks.filter(c => c.ok).length; out.fail = out.checks.filter(c => !c.ok).map(c => c.name);
fs.writeFileSync(path.join(outDir, 'e2e_summary.json'), JSON.stringify(out, null, 2));
console.log(`\n合计：${out.pass}/${out.checks.length} 项通过` + (out.fail.length ? '；未通过：' + out.fail.join('；') : ''));
console.log('输出目录: ' + outDir);
process.exit(out.fatal || out.fail.length ? 1 : 0);   // 有未通过项或中断 → 退出码 1（原来恒为 0，只看退出码会漏掉失败）
