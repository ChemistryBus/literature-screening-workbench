#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用建台脚本：空壳模板 + config.json + records.csv → 单文件离线复核台。

原则：
  - 每处替换必须恰好命中一次（exact-once），命中数不符立即中止，绝不"悄悄错"；
  - 记录编号由本脚本按行序分配 {id_prefix}%03d；输入表可带 no 列固定编号（重建成台时保号）；
  - 只读 shell/ 下的模板，输出写到 --out 指定的位置。

config 里 guide_html / design_html / hint_html / codes_html 四个路径，相对路径按 config 文件所在目录解析。

用法:
  python3 -I build_workbench.py --config config.json --records records.csv --out 复核台.html
"""
import argparse, csv, hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TPL = os.path.normpath(os.path.join(HERE, '..', 'shell', 'workbench_shell_v1.19_clean.html'))

R1_VOCAB = ('候选', '疑似', '排除')
DECISIONS = ('纳入', '待定', '排除')

def die(msg):
    sys.exit('建台中止：' + msg)

def sub(t, old, new, n=1, what=''):
    c = t.count(old)
    if c != n:
        die('%s 命中数 %d（期望 %d）：%r' % (what or '替换', c, n, old[:70]))
    return t.replace(old, new)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', required=True)
    ap.add_argument('--records', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()

    cfg = json.load(open(a.config, encoding='utf-8'))
    tpl = open(TPL, encoding='utf-8').read()
    t = tpl

    def read_side(key):
        """config 里的页面文件路径：相对路径按 config 所在目录解析。"""
        p = cfg.get(key)
        if not p:
            return ''
        if not os.path.isabs(p):
            p = os.path.join(os.path.dirname(os.path.abspath(a.config)), p)
        try:
            return open(p, encoding='utf-8').read()
        except OSError as e:
            die('config 的 %s 读不到：%s（%s）' % (key, p, e))

    # ── 读取记录表 ──
    rows = list(csv.DictReader(open(a.records, encoding='utf-8-sig')))
    if not rows:
        die('记录表为空')
    col = {c.strip(): c for c in rows[0]}
    need = ['title', 'year', 'db']
    for k in need:
        if k not in col:
            die('记录表缺列：%s（需要 title/year/db 及可选列，见 docs/record_format.md）' % k)

    prefix = cfg['id_prefix'].strip()
    if not prefix.isalpha() or not prefix.isupper():
        die('id_prefix 必须是全大写字母（如 EXA），收到 %r' % cfg['id_prefix'])

    recs, nos = [], []
    for i, r in enumerate(rows, 1):
        # 列名别名：r1_code / r1code、r1_reason / r1reason、r1_evidence、translation_zh / trans 都认
        ALIAS = {'r1_code': ('r1_code', 'r1code'), 'r1_reason': ('r1_reason', 'r1reason'), 'r1_evidence': ('r1_evidence', 'r1evidence'),
                 'translation_zh': ('translation_zh', 'trans'), 'raw_citation': ('raw_citation', 'raw'), 'track_dir': ('track_dir', 'dir')}
        g = lambda k: next(((r.get(col.get(c, c)) or '').strip() for c in ALIAS.get(k, (k,)) if (r.get(col.get(c, c)) or '').strip()), '')
        no = g('no') or '%s%03d' % (prefix, i)
        if not no.startswith(prefix) or not no[len(prefix):].isdigit():
            die('第 %d 行编号 %r 不符合前缀 %s+数字' % (i, no, prefix))
        if no in nos:
            die('编号重复：%s' % no)
        nos.append(no)
        title = g('title')
        if not title or title.lower().startswith(('placeholder', 'untitled', '（无题名')):
            die('第 %d 行没有真实题名——没有真实题名的记录不得进入复核台（先补题名再建台）' % i)
        rec = {'no': no, 'db': g('db'), 'year': g('year'), 'title': title,
               'abstract': g('abstract'), 'authors': g('authors'), 'journal': g('journal'),
               'doi': g('doi'), 'pmid': g('pmid'), 'doctype': g('doctype'), 'keywords': g('keywords')}
        if g('raw_citation'):
            rec['raw'] = g('raw_citation')
        if g('origin'):
            rec['origin'] = g('origin')
        if g('track_dir'):
            # 追踪方向：记录表里写 backward / forward / both（也认 back / fwd），壳子内部用 back / fwd / both
            dv = {'backward': 'back', 'back': 'back', 'forward': 'fwd', 'fwd': 'fwd', 'both': 'both'}.get(g('track_dir').lower())
            if not dv:
                die('第 %d 行 track_dir=%r 看不懂：只能是 backward / forward / both' % (i, g('track_dir')))
            rec['dir'] = dv
        r1 = g('r1') or '疑似'
        if r1 not in R1_VOCAB:
            die('第 %d 行 r1=%r 不在 %s 中' % (i, r1, R1_VOCAB))
        code = g('r1_code')
        if r1 == '排除' and code and code not in {c['id'] for c in cfg['codes']}:
            die('第 %d 行 r1_code=%r 不在 config.codes 中' % (i, code))
        rec['r1'] = r1
        rec['r1code'] = code if r1 == '排除' else ''
        why = g('r1_reason') or ('AI 未给出判定，需人工判读' if not g('r1') else '需人工判读')
        ev = g('r1_evidence')
        # 依据原样保存，不往里拼排除码（排除码是单独的字段，由界面统一显示）；原文摘录另接在后面
        rec['r1reason'] = why + ('　｜原文：' + ev if ev else '')
        if g('translation_zh'):
            rec['trans'] = g('translation_zh')
        recs.append(rec)

    ai_precheck = bool(cfg.get('ai_precheck', any((row.get(col.get('r1', 'r1')) or '').strip() for row in rows)))   # 原始记录表里没有任何 AI 初判 = 没做
    N = len(recs)
    nc = sum(1 for r in recs if r['r1'] == '候选')
    ns = sum(1 for r in recs if r['r1'] == '疑似')
    nmaj = nc + ns
    nrum = N - nmaj
    dup_doi = len([x for x in {r['doi'].lower() for r in recs if r['doi']} ]) - len({r['doi'].lower() for r in recs if r['doi']})
    if dup_doi:
        print('⚠ 表内 DOI 重复 %d 处——去重应在建台前完成（scripts/dedup_records.py），请复核输入' % dup_doi)

    # ── 简单 __TOKEN__ 填充 ──
    ls_prefix = cfg['ls_prefix']
    if not ls_prefix.endswith('_') or not ls_prefix.replace('_', '').isalnum():
        die('ls_prefix 形如 exa1_（字母数字+下划线，下划线结尾）')
    pw_hash = cfg.get('password_sha256')
    if not pw_hash:
        if not cfg.get('password'):
            die('config 需要 password（明文，仅用于本次计算哈希）或 password_sha256')
        pw_hash = hashlib.sha256(cfg['password'].encode('utf-8')).hexdigest()
    reg = cfg.get('registry_id') or '未注册'
    codes = cfg['codes']
    for c in codes:
        if not c.get('id') or not c.get('meaning'):
            die('codes 每项需要 id 与 meaning')
    code_ids = [c['id'] for c in codes]

    for tok, val in [
        ('__APP_VERSION__', cfg['app_version']),
        ('__LS_PREFIX__', ls_prefix),
        ('__PASS_HASH__', pw_hash),
        ('__ID_PREFIX__', prefix),
        ("__ID_PREFIX_Q__", "'" + prefix + "'"),
        ('__ID_PREFIX_LC__', prefix.lower()),
        ('__EXPORT_PREFIX__', cfg.get('export_prefix', 'R2复核结果_')),
        ('__EXPORT_PREFIX_R3__', cfg.get('export_prefix_r3', 'R3分歧清单_')),
        ('__NOTE_PLACEHOLDER__', cfg.get('note_placeholder', '例如：摘要未写年龄、对照或联合用药…')),
        ('__CHANGELOG_NOTE__', cfg.get('changelog_note', '每版更新记录于此。')),
        ('__BENCH_NAME__', cfg['bench_name']),
        ('__REVIEWER_OPTIONS__', ''.join('<option value="%s">%s（%s）</option>' % (r['name'], r['name'], r.get('tag', '复核人')) for r in cfg.get('reviewers', []))),
        ('__REVIEWER_BUTTONS__', ''.join('<button class="wbtn" onclick="setWho(\'%s\')">我是 %s<small>%s</small></button>' % (r['name'], r['name'], r.get('tag', '复核人')) for r in cfg.get('reviewers', []))),
        ('__PROJECT_TITLE__', cfg['project_title']),
        ('__DBNAME_JSON__', json.dumps(cfg.get('dbname', {}), ensure_ascii=False)),
        ('__DB_ORDER_JSON__', json.dumps({d: i + 1 for i, d in enumerate(cfg.get('db_order') or list((cfg.get('dbname') or {}).keys()))}, ensure_ascii=False) + ';const AI_PRECHECK=%s;' % ('true' if ai_precheck else 'false')),
    ]:
        t = sub(t, tok, val, t.count(tok) or die('模板缺 token %s' % tok) or 0, 'token ' + tok)
    t = sub(t, 'PROSPERO __REGISTRY_ID__', 'PROSPERO ' + reg, t.count('PROSPERO __REGISTRY_ID__'), 'registry')
    t = sub(t, '__REGISTRY_ID__', reg, t.count('__REGISTRY_ID__'), 'registry')

    # ── 整块区段 ──
    if not cfg.get('guide_html') or not cfg.get('design_html'):
        die('config 需要 guide_html 与 design_html（本题目自己的判定指引页与研究设计页）')
    guide = read_side('guide_html')
    design = read_side('design_html')
    hint = read_side('hint_html') or None

    code_rows = '\n'.join(
        '        <tr><td><span class="cd">%s</span></td><td>%s</td><td>%s</td></tr>' % (c['id'], c['meaning'], c.get('example', '—'))
        for c in codes)
    code_table = ('      <h3>排除代码（选「排除」时必选其一）</h3>\n      <table>\n'
                  '        <tr><th>代码</th><th>含义</th><th>典型情形</th></tr>\n'
                  + code_rows + '\n      </table>\n')
    if cfg.get('next_stage_note'):
        code_table += '      <h3>下一阶段代码</h3>\n      <p>%s</p>\n' % cfg['next_stage_note']

    def splice_between(t, start, end, content, what):
        i = t.index(start)
        j = t.index(end, i) + len(end)
        return t[:i] + content + t[j:]
    t = splice_between(t, '<!--DRB:GUIDE-->', '<!--DRB:GUIDE_END-->', guide, 'guide')
    if cfg.get('append_code_table', True): t = splice_between(t, '<!--DRB:DESIGN-->', '<!--DRB:DESIGN_END-->', design + '\n' + code_table, 'design')
    else: t = splice_between(t, '<!--DRB:DESIGN-->', '<!--DRB:DESIGN_END-->', design, 'design')   # 设计页原样使用（页内已有码表）
    # 操作手册里的版本迭代记录：默认用 shell/changelog_default.html（只讲工具本身的改进），config 的 changelog_html 可换成自己的
    changelog = read_side('changelog_html') or open(os.path.join(HERE, '..', 'shell', 'changelog_default.html'), encoding='utf-8').read()
    t = splice_between(t, '<!--DRB:CHANGELOG-->', '<!--DRB:CHANGELOG_END-->', changelog.rstrip('\n'), 'changelog')

    radios = '\n'.join(
        '        <label class="er"><input type="radio" name="ec" value="%s" onchange="pickCode(\'%s\')">'
        '<span><span class="cd">%s</span><b>%s</b>：%s</span></label>' % (c['id'], c['id'], c['id'], c['meaning'], c.get('desc', c.get('example', '')))
        for c in codes)
    if cfg.get('codes_html'):   # 可选：排除码单选整块原样使用（保真重建已有复核台时）
        radios = read_side('codes_html')
    t = sub(t, '<!--DRB:CODES-->\n<!--DRB:CODES_END-->', radios, 1, 'codes')
    # 顶栏：台名或复核人名字较长时，进度文字（不换行）会压到右侧按钮上；让进度块按内容宽度占位，放不下时整块换到第二行（顶栏本身可换行）
    t = sub(t, 'header .prog{flex:1;min-width:170px;', 'header .prog{flex:1;min-width:max-content;', 1, 'header-prog')
    # 键盘选排除码：按配置里的顺序对应上排字母键 q w e r t y u i o p（原壳子写死 E1/E2/E3/E4/E6，自定排除码时按键无反应）
    KEYK = 'qwertyuiop'
    if len(code_ids) > len(KEYK):
        die('排除码超过 %d 个，键盘快捷键不够用' % len(KEYK))
    keymap = ','.join("%s:'%s'" % (k, c) for k, c in zip(KEYK, code_ids))
    t = sub(t, "const map={q:'E1',w:'E2',e:'E3',r:'E4',t:'E6'};", "const map={%s};" % keymap, 1, 'keymap')
    kb = ''.join('<kbd>%s</kbd>' % k.upper() for k, b in zip(KEYK, code_ids))
    t = sub(t, '<span class="kg"><kbd>Q</kbd><kbd>W</kbd><kbd>E</kbd><kbd>R</kbd><kbd>T</kbd>排除代码</span>', '<span class="kg">' + kb + '排除代码</span>', 1, 'footer-keys')
    t = sub(t, '<kbd>Q/W/E/R/T</kbd> 排除代码', '<kbd>%s</kbd> 排除代码' % '/'.join(k.upper() for k, b in zip(KEYK, code_ids)), 1, 'manual-keys')

    if hint:
        t = sub(t, '<!--DRB:HINT-->\n<!--DRB:HINT_END-->', hint, 1, 'hint')
    else:
        hint_generic = ('<b>纳入（全部满足才选）</b>：按判定指引逐条核对，全部满足才纳入。'
                        '<b>排除</b>：命中任一排除代码。'
                        '<b>待定（暂选）</b>：信息不足先挂起——下一阶段必须转为纳入或排除，最终交付不含"待定"。')
        t = sub(t, '<!--DRB:HINT-->\n<!--DRB:HINT_END-->', hint_generic, 1, 'hint-default')

    # ── 操作手册与左栏队列卡里的条数（模板里是 __N_*__ 占位，这里按记录表算出的数填回） ──
    for tok, val in (('__N_ALL__', N), ('__N_MAJ__', nmaj), ('__N_RUM__', nrum), ('__N_CAND__', nc), ('__N_SUS__', ns)):
        t = sub(t, tok, str(val), t.count(tok), 'count ' + tok)

    # ── 引文追踪模式：左栏加"追踪方向"筛选，记录页加「🔗 来源」行 ──
    if cfg.get('citation_tracking'):
        has_dir = sum(1 for r in recs if r.get('dir'))
        if has_dir != N:
            die('citation_tracking=true 但只有 %d/%d 条带 track_dir' % (has_dir, N))
        nback = sum(1 for r in recs if r.get('dir') != 'fwd')
        nfwd = sum(1 for r in recs if r.get('dir') != 'back')
        t = sub(t, "dec:{},draft:{},showR1:false};", "dec:{},draft:{},showR1:false,dir:'all'};", 1, 'ct-state')
        t = sub(t, "  if(S.sort==='old')list=list.slice().reverse();",
                "  if(S.queue==='major'&&S.sort==='no')list=list.slice().sort((a,b)=>({候选:0,疑似:1})[a.r1]-({候选:0,疑似:1})[b.r1]);   // 重点复核里 AI 判为候选的排最前\n  if(S.sort==='old')list=list.slice().reverse();", 1, 'ct-sort')
        t = sub(t, "function setFilter(f,el){",
                "function setDir(d,el){S.dir=d;document.querySelectorAll('.chip[data-d]').forEach(c=>c.classList.toggle('on',c===el));renderList();}\nfunction setFilter(f,el){", 1, 'ct-setdir')
        t = sub(t, "if(S.filter==='hold'&&(S.dec[r.no]||{}).decision!=='待定')return false;   // 只看判为\"待定\"的记录（v1.19",
                "if(S.filter==='hold'&&(S.dec[r.no]||{}).decision!=='待定')return false;   // 只看判为\"待定\"的记录（v1.19）\n"
                "    if(S.dir==='back'&&r.dir==='fwd')return false;   // 向后 = 列入种子研究参考文献的记录（含两向都有）\n"
                "    if(S.dir==='fwd'&&r.dir==='back')return false;   // 向前 = 引用了种子研究的记录（含两向都有）", 1, 'ct-filter')
        t = sub(t, '<input id="search" placeholder="搜索标题 / PMID / DOI…" oninput="renderList()">',
                '      <div class="frow"><span class="flbl">追踪方向：</span>\n'
                '        <span class="chip on" data-d="all" onclick="setDir(\'all\',this)">全部 %d</span>\n'
                '        <span class="chip" data-d="back" onclick="setDir(\'back\',this)">◀ 向后·列入参考文献的 %d</span>\n'
                '        <span class="chip" data-d="fwd" onclick="setDir(\'fwd\',this)">▶ 向前·引用了种子的 %d</span>\n'
                '      </div>\n'
                '      <input id="search" placeholder="搜索标题 / PMID / DOI…" oninput="renderList()">' % (N, nback, nfwd), 1, 'ct-chips')
        t = sub(t, ".chip{border:", ".dirtag{font-size:10.5px;color:#7a5c00;white-space:nowrap}\n.chip{border:", 1, 'ct-css')
        t = sub(t, "r.year+'</span>'+label+", "r.year+'</span>'+label+\n      '<span class=\"dirtag\">'+({back:'◀参考文献',fwd:'▶引用',both:'◀▶两向'})[r.dir]+'</span>'+", 1, 'ct-rowtag')
        t = sub(t, "  if(r.authors)rows.push(",
                "  if(r.origin)rows.push('<div class=\"srcrow\"><span class=\"srclab\">🔗 来源</span><span class=\"srcval\">'+esc(r.origin)+'</span></div>');\n"
                "  if(r.raw&&!r.abstract)rows.push('<div class=\"srcrow\"><span class=\"srclab\">📄 题录</span><span class=\"srcval\">'+esc(r.raw)+'</span></div>');\n"
                "  if(r.authors)rows.push(", 1, 'ct-srcrow')

    # ── AI 初判面板：做了初判的显示结论（排除带码）和依据；没做的明说"未做"，不让复核人误以为 AI 给过建议 ──
    t = sub(t, "$('r1foldBody').innerHTML='<b>AI 初判：</b>'+(r1map[r.r1]||r.r1)+'<br><b>依据：</b>'+esc(r.r1reason||'（无）');",
            "$('r1foldBody').innerHTML='<b>AI 初判：</b>'+(AI_PRECHECK?((r1map[r.r1]||r.r1)+(r.r1==='排除'&&r.r1code?'（'+r.r1code+'）':'')+'<br><b>依据：</b>'+esc(r.r1reason||'（无）')):'未做（这台没有做 AI 初判，每条记录都请你自己判断）');", 1, 'r1-label')
    if not ai_precheck:
        t = sub(t, '<div class="qd">AI 初判为候选或疑似，逐条精读摘要判定。建议先行。</div>',
                '<div class="qd">未做 AI 初判：全部记录都在这里，逐条精读摘要判定。</div>', 1, 'qcard-major')
        t = sub(t, '：AI 初判为候选或疑似（候选 %d ＋ 疑似 %d）。' % (nc, ns),
                '：未做 AI 初判，全部 %d 条记录都在重点复核队列。' % nmaj, 1, 'manual-major')
    # 操作手册与欢迎页的三处事实性修正（来自从零安装实测的反馈）
    t = sub(t, '</style>', '#manualPage kbd{background:#eef2f7;border-color:#9db2c9;color:#1f3a5f}\n</style>', 1, 'kbd-css')   # 手册白底卡片里的按键帽原来白字白底，看不见
    t = sub(t, '<li>底部「🤖 AI 第一筛建议」默认折叠——<b>建议完成该条判定后再展开对照</b>，以保持独立判断。</li>',
            '<li>右侧判定按钮下方的「🤖 AI 第一筛建议」是机器的初步意见，<b>仅供参考</b>：先自己读摘要做判断，再对照它；它不是筛选结论。</li>', 1, 'manual-ai')
    t = sub(t, '英文文献已附<b>中文参考译文</b>；', '附了<b>中文参考译文</b>的文献可对照阅读（机器翻译，判定以原文为准）；', 1, 'manual-trans')
    t = sub(t, '<li>英文文献自动附<b>中文参考译文</b>（机器翻译，仅供理解，判定以原文为准）。</li>',
            '<li>附了<b>中文参考译文</b>的文献可对照阅读（机器翻译，仅供理解，判定以原文为准）。</li>', 1, 'manual-trans2')
    if not ai_precheck:   # 没做 AI 初判的台：队列里不挂 R1 标签，手册不写"AI 初判为排除的记录"
        t = sub(t, "'<span class=\"r1tag\">R1:'+r.r1+'</span>",
                "'<span class=\"r1tag\">'+(AI_PRECHECK?'R1:'+r.r1:'')+'</span>", 1, "r1-tag")
        t = sub(t, '</style>', '.r1tag:empty{display:none}\n</style>', 1, 'r1tag-css')
        t = sub(t, '：AI 初判为排除的记录（不是筛选结论）。仍要逐条看一眼摘要，确认排除理由成立。',
                '：这台没有做 AI 初判，此队列应为空；全部记录都在重点复核队列里。', 1, 'manual-rum')
        t = sub(t, '<div class="qd">AI 初判为排除（不是筛选结论）：逐条看一眼摘要，确认排除理由。</div>',
                '<div class="qd">这台没有做 AI 初判，此队列应为空；全部记录都在重点复核队列。</div>', 1, 'card-rum')

    # ── 记录与译文注入 ──
    for r in recs:
        r.setdefault('trans', '')
    i = t.index('const DATA=') + len('const DATA=')
    j = t.rfind('];', i, t.index('const TRANS=', i)) + 2
    data_js = json.dumps(recs, ensure_ascii=False).replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')
    t = t[:i] + data_js + ';\n' + t[j:]
    i = t.index('const TRANS=') + len('const TRANS=')
    j = t.index('};', i) + 2
    trans_js = json.dumps({r['no']: r['trans'] for r in recs if r['trans']}, ensure_ascii=False)
    t = t[:i] + trans_js + ';\n' + t[j:]

    # ── 终检：不允许残留任何 __TOKEN__ 或 DRB 标记（替换不完整就不是一台完整的复核台） ──
    left = sorted(set(re.findall(r'__[A-Z][A-Z_]*__', t))) + (['<!--DRB:'] if '<!--DRB:' in t else [])
    if left:
        die('输出仍残留 %s——替换不完整' % left)

    open(a.out, 'w', encoding='utf-8', newline='').write(t)
    nx = N - nmaj
    print('记录 %d 条（候选 %d / 疑似 %d / 排除 %d → 重点复核 %d、常规核对 %d）' % (N, nc, ns, nx, nmaj, nrum))
    print('编号 %s … %s；译文 %d 条；引文追踪模式：%s' % (recs[0]['no'], recs[-1]['no'],
          sum(1 for r in recs if r['trans']), bool(cfg.get('citation_tracking'))))
    print('written', os.path.normpath(a.out), os.path.getsize(a.out), 'bytes')
    print('sha256 前16:', hashlib.sha256(t.encode('utf-8')).hexdigest()[:16])

if __name__ == '__main__':
    main()
