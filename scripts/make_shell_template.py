#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把一个用本壳子造出来、已经用完的复核台，重新清成可复用的空壳模板（维护者工具）。

模板 = 源复核台做三件事：
  1) 内嵌记录清空（DATA=[]、TRANS={}）；
  2) 题目相关内容换成 __TOKEN__（建台脚本 build_workbench.py 按 config 填回）；
  3) 需要整块替换的区段（判定指引页、研究设计页、纳入提示卡、排除码单选）
     用 <!--DRB:XXX--> … <!--DRB:XXX_END--> 标记包起来。
版式与交互逻辑一行不动。普通使用不需要运行本脚本：shell/ 里的模板已经生成好了。

源复核台里的口令哈希、复核人姓名都用正则定位后替换，本脚本不携带任何口令或姓名。

用法（源文件用参数或环境变量 DRB_SHELL_SOURCE 指定）:
  python3 -I make_shell_template.py --source 源复核台.html --expect-sha 77808de3f27a7690 \\
      --title "题目全称" --title "题目简称" --registry-id CRD000000000 \\
      [--bench-name 双筛复核台] [--ls-prefix wt4_] [--app-version v1.19] [--id-prefix CSA] \\
      [--replace-old 旧串 --replace-new 新串 ...] [--out ../shell/workbench_shell_v1.19_clean.html]

每个 --title 在源文件里必须至少出现一次；其他替换必须恰好命中一次，命中数不符立即中止。
"""
import argparse, hashlib, os, re, sys

MARKERS = ('<!--DRB:GUIDE-->', '<!--DRB:DESIGN-->', '<!--DRB:CODES-->', '<!--DRB:HINT-->', '<!--DRB:CHANGELOG-->')
TOKENS = ('__BENCH_NAME__', '__PROJECT_TITLE__', '__REGISTRY_ID__', '__ID_PREFIX__', '__ID_PREFIX_Q__', '__ID_PREFIX_LC__', '__DB_ORDER_JSON__', '__CHANGELOG_NOTE__',
          '__N_ALL__', '__N_MAJ__', '__N_RUM__', '__N_CAND__', '__N_SUS__')


def main():
    ap = argparse.ArgumentParser(description='从已完成的复核台生成空壳模板')
    ap.add_argument('--source', default=os.environ.get('DRB_SHELL_SOURCE'))
    ap.add_argument('--out', default=os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'shell', 'workbench_shell_v1.19_clean.html')))
    ap.add_argument('--expect-sha', default='', help='源文件 SHA-256 的前若干位；给了就必须吻合')
    ap.add_argument('--title', action='append', default=[], help='源文件里的研究题目字样，可重复；长串写在前')
    ap.add_argument('--registry-id', required=True)
    ap.add_argument('--bench-name', default='双筛复核台')
    ap.add_argument('--ls-prefix', default='wt4_')
    ap.add_argument('--app-version', default='v1.19')
    ap.add_argument('--id-prefix', default='CSA')
    ap.add_argument('--note-placeholder', default='例如：摘要写 young players 但未给出具体年龄…')
    ap.add_argument('--replace-old', action='append', default=[]); ap.add_argument('--replace-new', action='append', default=[])
    a = ap.parse_args()
    if not a.source: sys.exit('请用 --source（或环境变量 DRB_SHELL_SOURCE）指定源复核台')
    if len(a.replace_old) != len(a.replace_new): sys.exit('--replace-old 与 --replace-new 必须成对出现')

    src = open(a.source, 'rb').read()
    sha = hashlib.sha256(src).hexdigest()
    if a.expect_sha and not sha.startswith(a.expect_sha):
        sys.exit('源文件校验值不符（期望 %s…，实际 %s…），拒绝生成模板' % (a.expect_sha, sha[:16]))
    t = src.decode('utf-8')

    def sub(old, new, n=1):
        nonlocal t
        c = t.count(old)
        if c != n:
            sys.exit('命中数 %d（期望 %d）：%r' % (c, n, old[:70]))
        t = t.replace(old, new)

    # ── 1) 记录清空 ──
    i = t.index('const DATA=') + len('const DATA=')
    j = t.rfind('];', i, t.index('const TRANS=', i)) + 2
    t = t[:i] + '[];' + t[j:]
    i = t.index('const TRANS=') + len('const TRANS=')
    j = t.index('};', i) + 2
    t = t[:i] + '{};' + t[j:]

    # ── 2) 整块区段 → 标记 ──
    GUIDE_PH = ('<!--DRB:GUIDE-->\n'
                '    <div class="backrow"><button class="navbtn" onclick="showPage(\'review\')">← 返回复核</button></div>\n'
                '    <div class="mhero"><h1>🎯 判定指引</h1><p>本页内容由建台脚本按 config 的 <code>guide_html</code> 注入（每个研究题目一份）。</p></div>\n'
                '    <!--DRB:GUIDE_END-->')
    DESIGN_PH = ('<!--DRB:DESIGN-->\n'
                 '    <div class="backrow"><button class="navbtn" onclick="showPage(\'review\')">← 返回复核</button></div>\n'
                 '    <div class="mhero"><h1>🔬 研究设计 · 注册 · 检索过程</h1><p>本页内容由建台脚本按 config 的 <code>design_html</code> 注入（每个研究题目一份）；排除码表由建台脚本按 config 自动生成追加。</p></div>\n'
                 '    <!--DRB:DESIGN_END-->')
    i = t.index('<div class="mp" id="mp-design" style="display:none">')
    j = t.index('<div class="mp" id="mp-guide" style="display:none">')
    t = t[:i] + '<div class="mp" id="mp-design" style="display:none">\n' + DESIGN_PH + '\n  </div>\n' + t[j:]
    i = t.index('<div class="mp" id="mp-guide" style="display:none">')
    k = t.index('  </div>\n</div>', i)                       # 指引页自己的收尾 + 手册页容器的收尾
    t = t[:i] + '<div class="mp" id="mp-guide" style="display:none">\n' + GUIDE_PH + '\n  </div>' + t[k + len('  </div>'):]
    # 排除码单选：第一枚 radio 到该区段收尾
    i = t.index('<label class="er"><input type="radio" name="ec" value="E1"')
    j = t.index('</div>', t.index('value="E6"', i))
    t = t[:i] + '<!--DRB:CODES-->\n<!--DRB:CODES_END-->\n' + t[j:]
    # 纳入提示卡整块
    i = t.index('<div class="hintbox">')
    j = t.index('</div>', t.index('<b>待定（暂选）</b>', i)) + len('</div>')
    t = t[:i] + '<div class="hintbox">\n<!--DRB:HINT-->\n<!--DRB:HINT_END-->\n</div>' + t[j:]
    # 操作手册里的"版本迭代记录"：源文件记的是那个研究的判定口径与记录，换成标记；建台脚本注入通用的工具版本历史
    i = t.index('<tr><th>版本</th><th>日期</th><th>更新内容</th></tr>')
    j = t.index('</table>', i)
    t = t[:i] + '<!--DRB:CHANGELOG-->\n<!--DRB:CHANGELOG_END-->\n' + t[j:]
    m = re.search(r'<p style="color:var\(--gray\);font-size:12px">本工作台由[^<]*</p>', t)
    if m: t = t.replace(m.group(0), '<p style="color:var(--gray);font-size:12px">__CHANGELOG_NOTE__</p>')

    # ── 3) 短字串 → token ──
    sub("const APP_VERSION='%s';" % a.app_version, "const APP_VERSION='__APP_VERSION__';")
    sub("const LS=k=>'%s'+k;" % a.ls_prefix, "const LS=k=>'__LS_PREFIX__'+k;")
    i = t.index('const DBNAME='); j = t.index(';', i) + 1
    t = t[:i] + 'const DBNAME=__DBNAME_JSON__;' + t[j:]
    # "按数据库"排序用的库顺序（源文件里写死了一组库）→ token，建台脚本按 config 的 dbname 键顺序（或 db_order）生成
    m = re.search(r'const DB_ORDER=\{[^}]*\};', t)
    if not m: sys.exit('未找到 DB_ORDER 常量')
    t = t.replace(m.group(0), 'const DB_ORDER=__DB_ORDER_JSON__;')
    m = re.search(r"const PASS_HASH='([0-9a-f]{64})';", t)
    if not m: sys.exit('未找到 PASS_HASH 常量')
    t = t.replace(m.group(0), "const PASS_HASH='__PASS_HASH__';")
    # 版本历史表里若记过口令明文，一并抹掉
    m = re.search(r'口令更换（[A-Za-z0-9]+）', t)
    if m: t = t.replace(m.group(0), '口令更换（已更换）')
    # 编号逻辑：旧数据迁移的两个分支 + 搜索去前缀
    P = a.id_prefix
    MIG_OLD = ("if(/^\\d+$/.test(k)){const nk='%s'+String(parseInt(k,10)).padStart(3,'0');out[nk]=dec[k];mig++;}"
               "else if(/^%s-?\\d+$/.test(k)){const nk='%s'+String(parseInt(k.replace(/^%s-?/,''),10)).padStart(3,'0');if(nk!==k)mig++;out[nk]=dec[k];}") % (P, P, P, P)
    MIG_NEW = ("if(/^\\d+$/.test(k)){const nk=__ID_PREFIX_Q__+String(parseInt(k,10)).padStart(3,'0');out[nk]=dec[k];mig++;}"
               "else if(/^__ID_PREFIX__-?\\d+$/.test(k)){const nk=__ID_PREFIX_Q__+String(parseInt(k.replace(/^__ID_PREFIX__-?/,''),10)).padStart(3,'0');if(nk!==k)mig++;out[nk]=dec[k];}")
    sub(MIG_OLD, MIG_NEW)
    sub(".replace(/^%s-?/,'')" % P.lower(), ".replace(/^__ID_PREFIX_LC__-?/,'')")
    t = t.replace("// 纯数字（可带 # 或 %s 前缀）= 按文献编号精确查找" % P, "// 纯数字（可带 # 或编号前缀）= 按文献编号精确查找")
    # 复核人身份：恢复逻辑放开（任何已存身份都恢复），下拉与按钮由建台脚本按 config 生成
    m = re.search(r"if\(w&&\(w==='[^']+'\|\|w==='[^']+'\)\)\{setWho\(w\);return\}", t)
    if not m: sys.exit('未找到身份恢复判断')
    t = t.replace(m.group(0), "if(w){setWho(w);return}")
    m = re.search(r'<option value="[^"]+">[^<]+（R2-a）</option>\s*<option value="[^"]+">[^<]+（R2-b）</option>', t)
    if not m: sys.exit('未找到身份下拉选项')
    t = t.replace(m.group(0), '__REVIEWER_OPTIONS__')
    m = re.search(r'<button class="wbtn" onclick="setWho\(\'[^\']+\'\)">我是 [^<]+<small>复核人 R2-a</small></button>\s*<button class="wbtn" onclick="setWho\(\'[^\']+\'\)">我是 [^<]+<small>复核人 R2-b</small></button>', t)
    if not m: sys.exit('未找到身份按钮')
    t = t.replace(m.group(0), '__REVIEWER_BUTTONS__')
    m = re.search(r"alert\('这是您自己的导出文件。请导入【另一位】复核人（'\+\(S\.who==='[^']+'\?'[^']+':'[^']+'\)\+'）的 CSV。'\)", t)
    if not m: sys.exit('未找到自导出拦截提示')
    t = t.replace(m.group(0), "alert('这是您自己的导出文件。请导入【另一位】复核人的 CSV。')")
    m = re.search(r"const who2=CMP\.peerName==='[^']+'\?'[^']+':CMP\.peerName;", t)
    if not m: sys.exit('未找到一致性页姓名回退')
    t = t.replace(m.group(0), "const who2=CMP.peerName;")
    # 导出文件名前缀
    sub("a.download='R2复核结果_'+S.who", "a.download='__EXPORT_PREFIX__'+S.who")
    sub("aa.download='R3分歧清单_'+(S.who||'')", "aa.download='__EXPORT_PREFIX_R3__'+(S.who||'')")
    sub("R2复核结果_姓名_日期.csv）发给第一作者", "__EXPORT_PREFIX__姓名_日期.csv）发给第一作者")
    sub("文件名形如 R2复核结果_姓名_日期.csv", "文件名形如 __EXPORT_PREFIX__姓名_日期.csv")
    sub('placeholder="%s"' % a.note_placeholder, 'placeholder="__NOTE_PLACEHOLDER__"')
    # 手册里备注示例用的是源研究的说法，换成通用示例
    t = t.replace('（如"年龄未明示""联合干预需确认"）', '（如"关键信息没写清，需要看全文"）')
    # 左栏两张队列卡的说明：AI 初判不是筛选结论
    t = t.replace('<div class="qd">R1 判为可能相关（候选+待定），逐条精读摘要判定。建议先行。</div>',
                  '<div class="qd">AI 初判为候选或疑似，逐条精读摘要判定。建议先行。</div>')
    t = t.replace('<div class="qd">R1 判为排除：快速核对摘要确实支持排除，防误杀。</div>',
                  '<div class="qd">AI 初判为排除（不是筛选结论）：逐条看一眼摘要，确认排除理由。</div>')
    # 手册里写死的条数 → token（建台脚本按记录表计算后填回）
    NUM_PAT = [
        (r'按队列复核全部 \d+ 条</b>：先精读「重点复核 \d+ 条」，再快速核对「常规(?:复核|核对) \d+ 条」',
         '按队列复核全部 __N_ALL__ 条</b>：先精读「重点复核 __N_MAJ__ 条」，再快速核对「常规核对 __N_RUM__ 条」'),
        (r'全部 \d+ 条判定完成后导出 CSV', '全部 __N_ALL__ 条判定完成后导出 CSV'),
        (r'复核对列（全部 \d+ 条都需完成）', '复核对列（全部 __N_ALL__ 条都需完成）'),
        (r'两个队列合计覆盖全部 \d+ 条，缺一不可。', '两个队列合计覆盖全部 __N_ALL__ 条，缺一不可。'),
        (r'<b>🎯 重点复核（\d+ 条）</b>：[^<]*?（候选 \d+ \+ 待定 \d+）',
         '<b>🎯 重点复核（__N_MAJ__ 条）</b>：AI 初判为候选或疑似（候选 __N_CAND__ ＋ 疑似 __N_SUS__）'),
        (r'<b>📋 常规核对（\d+ 条）</b>：[^<]*',
         '<b>📋 常规核对（__N_RUM__ 条）</b>：AI 初判为排除的记录（不是筛选结论）。仍要逐条看一眼摘要，确认排除理由成立。'),
    ]
    for rx, new in NUM_PAT:
        t, n = re.subn(rx, new, t)
        if n < 1:
            sys.exit('手册里没有找到这条文案，模板结构可能变了：%s' % rx)
    # 题目字串（长串在前，避免部分重叠）
    for s in a.title:
        if t.count(s) == 0: sys.exit('题目字串未找到：%r' % s)
        t = t.replace(s, '__PROJECT_TITLE__')
    sub('PROSPERO %s' % a.registry_id, 'PROSPERO __REGISTRY_ID__', t.count('PROSPERO %s' % a.registry_id))
    sub(a.registry_id, '__REGISTRY_ID__', t.count(a.registry_id))
    if t.count(a.bench_name) == 0: sys.exit('台名未找到：%r' % a.bench_name)
    t = t.replace(a.bench_name, '__BENCH_NAME__')
    # 可选的额外替换（例如把版本历史里的题目相关字样换成通用表述）
    for old, new in zip(a.replace_old, a.replace_new):
        t = t.replace(old, new)
    sub('<h1>📘 操作手册</h1>', '<h1>📘 操作手册</h1>', 1)      # 结构自检：手册页标题必须存在且唯一

    # ── 自检：标记各一处；模板里不得残留口令哈希与源存储前缀 ──
    counts = {k: t.count(k) for k in MARKERS}
    if any(v != 1 for v in counts.values()): sys.exit('标记数不为 1：%s' % counts)
    if re.search(r"const PASS_HASH='[0-9a-f]{64}'", t): sys.exit('模板里仍残留口令哈希')
    if ("'%s'" % a.ls_prefix) in t: sys.exit('模板里仍残留源存储前缀')
    if any(t.count(k) < 1 for k in TOKENS):
        sys.exit('token 缺失：%s' % {k: t.count(k) for k in TOKENS})
    open(a.out, 'w', encoding='utf-8', newline='').write(t)
    print('模板生成：', os.path.normpath(a.out), len(t), '字符；源校验值', sha[:16])
    print('标记：', counts, '| token：', {k: t.count(k) for k in TOKENS})


if __name__ == '__main__':
    main()
