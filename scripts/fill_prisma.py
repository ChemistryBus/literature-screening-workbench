#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""在 PRISMA 2020 官方 Word 流程图模板里填数字。

版式、文本框、箭头都是模板原件，这里只把数字填进 (n = ) 的位置。所有数字来自一个 JSON 文件；
填之前先核算，两栏各自算不上账就中止、不产出文件；填之后再逐个数字回读核对。

用法:
  python3 -I fill_prisma.py --numbers numbers.json --template prisma/PRISMA_2020_flow_diagram_new_SRs_v1.docx --out flow.docx
  python3 -I fill_prisma.py --numbers numbers.json --template prisma/PRISMA_2020_flow_diagram_new_SRs_v2.docx --out flow.docx --title "PRISMA 2020 flow diagram"

模板怎么选：
  v1  只检索了数据库（和注册库）                    → prisma/PRISMA_2020_flow_diagram_new_SRs_v1.docx
  v2  另外用了引文追踪、网站、组织等"其他方法"       → prisma/PRISMA_2020_flow_diagram_new_SRs_v2.docx

numbers.json（示例见 examples/prisma_numbers_v1.json、examples/prisma_numbers_v2.json）:
  {
    "left": {                       数据库检索这一栏
      "databases": 1254,            从各数据库检出的记录数（必填）
      "registers": 0,               从注册库检出的记录数；0 或不填时，图里的 Registers 一行按 PRISMA 图注删去
      "removed_duplicates": 622,    筛选前去掉的重复记录
      "removed_automation": 0,      被自动化工具判为不合格而去除的记录；0 时图里这一行和 ** 脚注删去
      "removed_other": 11,          筛选前因其他原因去掉的记录
      "screened": 621,              标题摘要筛选的记录数
      "excluded_ta": 608,           标题摘要阶段排除的记录数
      "sought": 13,                 调取全文的报告数
      "not_retrieved": 0,           没拿到全文的报告数
      "assessed": 13,               评估了全文的报告数
      "excluded_ft": [ {"reason": "No usable outcome data", "n": 1}, ... ]   全文阶段排除的理由和条数
    },
    "right": {                      "其他方法"这一栏（只有 v2 模板才有；不用就整段不写）
      "websites": 0, "organisations": 0, "citation_searching": 1748,   识别来源；为 0 的行删去
      "removed_duplicates": 916, "removed_other": 79,                 筛选前去掉的记录
      "screened": 753, "excluded_ta": 750,                            做了标题摘要筛选才填这两项（右栏会补上与左栏同样的三个框）
      "sought": 3, "not_retrieved": 0, "assessed": 3,
      "excluded_ft": []
    },
    "included_studies": 15,         纳入的研究数
    "included_reports": 16,         纳入的报告数（两项研究的两篇报告算 2）
    "db_by_source": [["PubMed", 250], ["Web of Science", 416], ...]   可选：各库命中数，写进 * 号脚注；合计必须等于识别数
  }

核算规则（对不上立即中止）:
  左栏: databases + registers − removed_duplicates − removed_automation − removed_other = screened
        screened − excluded_ta = sought;  sought − not_retrieved = assessed
  右栏: 识别合计 − 去除合计 = screened（没做筛选时直接 = sought）;  screened − excluded_ta = sought;  sought − not_retrieved = assessed
  合计: (assessed − 全文排除合计) 两栏相加 = included_reports ≥ included_studies
"""
import argparse, json, os, re, sys, zipfile
from lxml import etree

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
WP = 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'
MC = 'http://schemas.openxmlformats.org/markup-compatibility/2006'
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
WPS = 'http://schemas.microsoft.com/office/word/2010/wordprocessingShape'
ns = {'w': W, 'wp': WP, 'mc': MC, 'a': A}
XML_SPACE = '{http://www.w3.org/XML/1998/namespace}space'
LINE_H = int(0.24 * 914400)          # 排除理由每加一行，框加高的量
ONE_LINE_BOX_H = int(0.58 * 914400)
STAR_NOTE = ('*Consider, if feasible to do so, reporting the number of records identified from each database or register searched '
             '(rather than the total number across all databases/registers). ')


def die(msg):
    sys.exit('填图中止：' + msg)


def fmt(v):
    return format(v, 'd') if isinstance(v, int) else str(v)


def num(d, key, default=0):
    v = d.get(key, default)
    if v is None:
        v = default
    if not isinstance(v, int) or v < 0:
        die('%s 的 %s 必须是非负整数，收到 %r' % (d.get('_name', '?'), key, v))
    return v


def ft_total(d):
    """全文排除清单：[{"reason":..., "n":...}] 或 ["理由: n"]；返回 [(理由, n), ...] 并核对合计。"""
    out = []
    for x in d.get('excluded_ft') or []:
        if isinstance(x, dict):
            out.append((str(x.get('reason', '')).strip(), num(x, 'n')))
        else:
            m = re.match(r'^(.*?)[::]\s*(\d+)$', str(x).strip())
            if not m:
                die('excluded_ft 里的 %r 看不懂：请写成 {"reason": "…", "n": 3} 或 "理由: 3"' % x)
            out.append((m.group(1).strip(), int(m.group(2))))
    if out and any(not r for r, _ in out):
        die('excluded_ft 里有没写理由的条目')
    return out


def check_numbers(L, R, studies, reports, dbs):
    L['_name'] = 'left'
    def chain(d, name, identified):
        d['_name'] = name
        removed = num(d, 'removed_duplicates') + num(d, 'removed_automation') + num(d, 'removed_other')
        sought, not_ret, assessed = num(d, 'sought'), num(d, 'not_retrieved'), num(d, 'assessed')
        screened = d.get('screened')
        if screened is None:
            if num(d, 'excluded_ta'):
                die('%s 填了 excluded_ta 就必须填 screened' % name)
            screened = sought
        else:
            screened = num(d, 'screened')
            if screened - num(d, 'excluded_ta') != sought:
                die('%s 算不上账：screened %d − excluded_ta %d ≠ sought %d' % (name, screened, num(d, 'excluded_ta'), sought))
        if identified - removed != screened:
            die('%s 算不上账：识别 %d − 去除 %d ≠ 筛选 %d' % (name, identified, removed, screened))
        if sought - not_ret != assessed:
            die('%s 算不上账：sought %d − not_retrieved %d ≠ assessed %d' % (name, sought, not_ret, assessed))
        d['_screened'] = screened
        return assessed - sum(n for _, n in ft_total(d))
    left_ident = num(L, 'databases') + num(L, 'registers')
    inc_left = chain(L, '左栏', left_ident)
    inc_right = 0
    if R:
        R['_name'] = 'right'
        inc_right = chain(R, '右栏', num(R, 'websites') + num(R, 'organisations') + num(R, 'citation_searching'))
    if inc_left + inc_right != reports:
        die('纳入报告数对不上：左栏 %d + 右栏 %d = %d，但 included_reports 是 %d' % (inc_left, inc_right, inc_left + inc_right, reports))
    if reports < studies:
        die('included_reports %d 小于 included_studies %d（一篇研究可以有多篇报告，反过来不成立）' % (reports, studies))
    if dbs:
        if any(int(v) < 0 for _, v in dbs):
            die('db_by_source 里有负数')
        tot = sum(int(v) for _, v in dbs)
        if tot != left_ident:
            die('db_by_source 各库合计 %d ≠ 左栏识别数 %d' % (tot, left_ident))


# ───────────────────────── 模板操作
def txt(el):
    return ''.join(el.xpath('.//w:t/text()', namespaces=ns))


def shape_groups(root):
    """每个文本框在文件里存了两份（新格式 + 兼容格式），归成一组；返回 [(choice副本组内下标, [txbxContent,...]), ...]"""
    groups, seen = [], set()
    for ac in root.iter('{%s}AlternateContent' % MC):
        b = ac.findall('.//w:txbxContent', ns)
        if b:
            groups.append(b)
            seen.update(id(x) for x in b)
    for tb in root.iter('{%s}txbxContent' % W):
        if id(tb) not in seen:
            groups.append([tb]); seen.add(id(tb))
    return groups


def pos(el):
    for anc in el.iterancestors():
        if anc.tag in ('{%s}anchor' % WP, '{%s}inline' % WP):
            x = anc.find('wp:positionH/wp:posOffset', ns)
            return int(x.text) if x is not None else 0
    return None


def column(el):
    p = pos(el)
    return 'R' if (p is not None and p >= int(4.5 * 914400)) else 'L'


def set_text(p, text):
    ts = p.findall('.//w:t', ns)
    if not ts:
        return
    ts[0].text = text
    ts[0].set(XML_SPACE, 'preserve')
    for t in ts[1:]:
        t.text = ''


def resize_box(tb, h_emu):
    for anc in tb.iterancestors():
        if anc.tag.endswith('}anchor') or anc.tag.endswith('}inline'):
            e = anc.find('wp:extent', ns)
            e.set('cy', str(int(h_emu)))
            for x in anc.iter('{%s}ext' % A):
                if x.get('cx') and x.get('cy') and int(x.get('cx')) == int(e.get('cx')):
                    x.set('cy', str(int(h_emu)))
        if anc.tag.endswith('}rect') or anc.tag.endswith('}shape') or anc.tag.endswith('}roundrect'):
            st = anc.get('style') or ''
            if 'height:' in st:
                anc.set('style', re.sub(r'height:[\d.]+pt', 'height:%.2fpt' % (h_emu / 12700), st))


def drop_paragraphs(tb, pred):
    """删掉满足条件的段落；返回保留下来的段落文字列表。"""
    kept = []
    for p in tb.findall('.//w:p', ns):
        t = re.sub(r'\s+', ' ', txt(p)).strip()
        if pred(t):
            p.getparent().remove(p)
        else:
            kept.append(t)
    return kept


def fill_slots(tb, values):
    """把 (n = ) 的空位按顺序换成 values；返回填了几个。"""
    used = 0
    for p in tb.findall('.//w:p', ns):
        ts = p.findall('.//w:t', ns)
        for i, t in enumerate(ts):
            if t.text is None or used >= len(values):
                continue
            v = fmt(values[used])
            if re.search(r'n\s*=\s*\)\s*$', t.text):
                t.text = re.sub(r'n\s*=\s*\)\s*$', 'n = %s)' % v, t.text); used += 1; continue
            if re.fullmatch(r'\s*=\s*\)\s*', t.text):          # 官方 v1 模板：等号和右括号在同一个小片段里
                t.text = ' = %s)' % v
            elif re.search(r'n\s*=$', t.text):
                t.text += ' %s' % v
            elif t.text.strip() == '=' and i > 0 and ts[i - 1].text and ts[i - 1].text.rstrip().endswith('n'):
                t.text = '= %s' % v
            else:
                continue
            used += 1
            for u in ts[i + 1:]:
                if u.text and u.text.lstrip().startswith(')'):
                    u.text = ')' + u.text.lstrip()[1:]
                if u.text and u.text.strip():
                    break
    return used


def tidy(tb):
    """(n = …) 单独成行；去掉条目缩进，所有框的文字左对齐、从同一条边起排。"""
    for p in list(tb.findall('.//w:p', ns)):
        t = re.sub(r'\s+', ' ', txt(p)).strip()
        ppr = p.find('w:pPr', ns)
        if ppr is not None:
            ind = ppr.find('w:ind', ns)
            if ind is not None:
                ppr.remove(ind)
        m = re.match(r'^(.*?\S)\s+(\(n = [\d,]+\))$', t)
        if m and not m.group(1).startswith('('):
            new = etree.fromstring(etree.tostring(p)); p.addnext(new)
            set_text(p, m.group(1)); set_text(new, m.group(2))
        else:
            set_text(p, t)


def clone_right_column_boxes(root):
    """官方 v2 模板的右栏原本只有「识别 → 调取全文」一根长箭头。右栏的记录也经过标题摘要筛选时，
    按 PRISMA 2020 条目 16a（每个来源都要报告去除、筛选、排除的数目），把左栏的三个框和箭头复制一份平移到右栏。"""
    by_id = {c.find('.//wp:docPr', ns).get('id'): c for c in root.iter('{%s}Choice' % MC) if c.find('.//wp:docPr', ns) is not None}
    if '23' not in by_id:
        die('右栏需要补框，但模板里没找到那根长箭头（形状编号 23）——模板可能不是官方 v2')
    for src in ('2', '14', '3', '4', '15', '27', '35'):
        if src not in by_id:
            die('右栏需要补框，但模板里缺形状编号 %s——模板可能不是官方 v2' % src)
    by_id['23'].getparent().getparent().remove(by_id['23'].getparent())
    shift = int(5.15 * 914400)
    for src, nid in (('2', 102), ('14', 103), ('3', 104), ('4', 105), ('15', 106), ('27', 107), ('35', 108)):
        run = by_id[src].getparent()
        new = etree.fromstring(etree.tostring(run)); run.addnext(new)
        for ac in new.iter('{%s}AlternateContent' % MC):
            d = ac.find('.//wp:docPr', ns)
            if d is not None:
                d.set('id', str(nid)); d.set('name', d.get('name') + ' (R)')
            off = ac.find('.//wp:positionH/wp:posOffset', ns)
            if off is not None:
                off.text = str(int(off.text) + shift)
            for sh in ac.iter('{urn:schemas-microsoft-com:vml}shape'):
                sh.set('id', sh.get('id') + 'R')
                m = re.search(r'margin-left:([\d.]+)pt', sh.get('style') or '')
                if m:
                    sh.set('style', sh.get('style').replace(m.group(0), 'margin-left:%.2fpt' % (float(m.group(1)) + shift / 12700)))


def greyscale(xml):
    xml = re.sub(r'(<a:solidFill>)(?:(?!</a:solidFill>).)*accent(?:(?!</a:solidFill>).)*(</a:solidFill>)', r'\1<a:srgbClr val="D9D9D9"/>\2', xml, flags=re.S)
    xml = re.sub(r'fillcolor="#[0-9a-fA-F]{6}(?: \[\d+\])?"', 'fillcolor="#D9D9D9"', xml)
    xml = xml.replace('<a:fontRef idx="minor"><a:schemeClr val="lt1"/></a:fontRef>', '<a:fontRef idx="minor"><a:schemeClr val="tx1"/></a:fontRef>')
    return re.sub(r'<a:schemeClr val="accent4">(?:(?!</a:schemeClr>).)*</a:schemeClr>', '<a:schemeClr val="tx1"/>', xml, flags=re.S)


def main():
    ap = argparse.ArgumentParser(description='在 PRISMA 2020 官方模板里填数字')
    ap.add_argument('--numbers', required=True)
    ap.add_argument('--template', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--title', default='PRISMA 2020 flow diagram', help='页眉里的图题')
    ap.add_argument('--color', action='store_true', help='保留模板原来的主题色（默认转成灰度）')
    a = ap.parse_args()

    N = json.load(open(a.numbers, encoding='utf-8'))
    if 'left' not in N:
        die('numbers.json 里没有 left')
    L, R = N['left'], N.get('right') or None
    check_numbers(L, R, N.get('included_studies'), N.get('included_reports'), N.get('db_by_source'))
    right_screened = bool(R) and R.get('screened') is not None
    if R and not any(num(R, k) for k in ('websites', 'organisations', 'citation_searching')):
        die('右栏三个来源都是 0：这种情况下不要写 right，改用 v1 模板')

    zin = zipfile.ZipFile(a.template)
    root = etree.fromstring(zin.read('word/document.xml'))
    ids = {c.find('.//wp:docPr', ns).get('id') for c in root.iter('{%s}Choice' % MC) if c.find('.//wp:docPr', ns) is not None}
    is_v2 = '30' in ids            # "Identification of studies via other methods" 标题条的编号
    if R and not is_v2:
        die('数字文件里有 right（其他方法栏），但给的是 v1 模板——请用 v2 模板，或去掉 right')
    if is_v2 and not R:
        die('给的是 v2 模板，但数字文件里没有 right——只检索了数据库请用 v1 模板')
    if R and right_screened:
        clone_right_column_boxes(root)

    # ── 每个框怎么填 ──
    keep_reg = num(L, 'registers') > 0
    keep_auto_L = num(L, 'removed_automation') > 0
    use_auto = keep_auto_L or bool(R and num(R, 'removed_automation'))
    ft_l, ft_r = ft_total(L), (ft_total(R) if R else [])
    plan = {}     # (栏目, 框的关键词) → 要填的数字
    plan[('L', 'identified')] = [num(L, 'databases')] + ([num(L, 'registers')] if keep_reg else [])
    plan[('L', 'removed')] = [num(L, 'removed_duplicates')] + ([num(L, 'removed_automation')] if keep_auto_L else []) + [num(L, 'removed_other')]
    plan[('L', 'screened')] = [L['_screened']]
    plan[('L', 'excluded_ta')] = [num(L, 'excluded_ta')]
    plan[('L', 'sought')] = [num(L, 'sought')]
    plan[('L', 'not_retrieved')] = [num(L, 'not_retrieved')]
    plan[('L', 'assessed')] = [num(L, 'assessed')]
    plan[('L', 'included')] = [N['included_studies'], N['included_reports']]
    if R:
        plan[('R', 'identified')] = [num(R, k) for k in ('websites', 'organisations', 'citation_searching') if num(R, k)]
        plan[('R', 'sought')] = [num(R, 'sought')]
        plan[('R', 'not_retrieved')] = [num(R, 'not_retrieved')]
        plan[('R', 'assessed')] = [num(R, 'assessed')]
    if right_screened:
        keep_auto_r = num(R, 'removed_automation') > 0
        plan[('R', 'removed')] = [num(R, 'removed_duplicates')] + ([num(R, 'removed_automation')] if keep_auto_r else []) + [num(R, 'removed_other')]
        plan[('R', 'screened')] = [R['_screened']]
        plan[('R', 'excluded_ta')] = [num(R, 'excluded_ta')]

    def kind(text):
        t = re.sub(r'\s+', ' ', text)
        for key, needle in (('included', 'Studies included in review'), ('excluded_ft', 'Reports excluded'), ('identified', 'Records identified from'),
                            ('removed', 'Records removed before screening'), ('screened', 'Records screened'), ('excluded_ta', 'Records excluded'),
                            ('sought', 'Reports sought'), ('not_retrieved', 'Reports not retrieved'), ('assessed', 'Reports assessed')):
            if needle in t:
                return key
        return None

    log, expected = [], []      # expected：填完后要回读核对的内容 [(栏目, 关键词, 必须出现的文字)]
    for g in shape_groups(root):
        col, k = column(g[0]), kind(txt(g[0]))
        if k is None:
            continue
        for tb in g:
            if k == 'identified':
                drop_paragraphs(tb, lambda t: re.match(r'\s*etc\.?\s*$', t) or
                                (col == 'L' and not keep_reg and re.search(r'Registers\s*\(', t)) or
                                (col == 'R' and not num(R, 'websites') and re.search(r'Websites\s*\(', t)) or
                                (col == 'R' and not num(R, 'organisations') and re.search(r'Organisations\s*\(', t)))
            if k == 'removed':
                if (col == 'L' and not keep_auto_L) or (col == 'R' and not num(R, 'removed_automation')):
                    drop_paragraphs(tb, lambda t: 'marked as ineligible' in t or 'automation tools' in t)
            if k == 'excluded_ft':
                drop_paragraphs(tb, lambda t: re.search(r'Reason [123]|^\s*etc\.?\s*$', t) is not None)
        if k == 'excluded_ft':
            reasons = ft_l if col == 'L' else ft_r
            for tb in g:
                ps = tb.findall('.//w:p', ns)
                for q in ps[1:]:
                    q.getparent().remove(q)
                if ps:
                    set_text(ps[0], 'Reports excluded')
                    prev = ps[0]
                    for text in ['(n = %d)' % sum(n for _, n in reasons)] + ['%s (n = %d)' % (r_, n) for r_, n in reasons]:
                        line = etree.fromstring(etree.tostring(ps[0])); prev.addnext(line); set_text(line, text); prev = line
                    resize_box(tb, ONE_LINE_BOX_H + LINE_H * len(reasons))
            log.append('%s | 全文排除框：%s' % (col, '；'.join('%s %d' % x for x in reasons) or '0，不列理由'))
            expected.append((col, k, '(n = %d)' % sum(n for _, n in reasons)))
            continue
        vals = plan.get((col, k))
        if vals is None:
            continue
        for tb in g:
            n = fill_slots(tb, vals)
            if n != len(vals):
                die('%s 栏的「%s」框里有 %d 个空位，但要填 %d 个数——模板结构不符' % (col, k, n, len(vals)))
            tidy(tb)
        log.append('%s | %-13s ← %s' % (col, k, ', '.join(fmt(v) for v in vals)))
        expected.append((col, k, ['(n = %s)' % fmt(v) for v in vals]))

    # ── 回读核对：每个数字都要出现在对应的框里 ──
    got = {}
    for g in shape_groups(root):
        k = kind(txt(g[0]))
        if k:
            got.setdefault((column(g[0]), k), []).append(re.sub(r'\s+', ' ', txt(g[0])))
    for col_, k_, want in expected:
        key = (col_, k_)
        wants = want if isinstance(want, list) else [want]
        for tb_text in got.get(key, []):
            for w_ in wants:
                if w_ not in tb_text:
                    die('回读核对失败：%s 栏「%s」里找不到 %s' % (key[0], key[1], w_))
    leftovers = [m.group(0) for m in re.finditer(r'n\s*=\s*\)', re.sub(r'<[^>]+>', ' ', etree.tostring(root, encoding='unicode')))]
    if leftovers:
        die('图里还有 %d 处 (n = ) 没填上' % len(leftovers))

    # ── 配色与文字 ──
    for sp in root.iter('{%s}spPr' % WPS):
        if not any(sp.find('{%s}%s' % (A, f)) is not None for f in ('noFill', 'solidFill', 'gradFill', 'blipFill', 'pattFill', 'grpFill')):
            # 两条标题条没有自带填充定义（沿用主题的橙色）：补一个显式的浅灰填充；已有"无填充"定义的形状不动，否则一个形状里出现两种填充，Word 打不开
            geom = sp.find('{%s}prstGeom' % A)
            fill = etree.Element('{%s}solidFill' % A)
            etree.SubElement(fill, '{%s}srgbClr' % A).set('val', 'D9D9D9')
            sp.insert(list(sp).index(geom) + 1 if geom is not None else 0, fill)
    for c in root.iter('{%s}color' % W):
        if (c.get('{%s}val' % W) or '').upper() == 'FFFFFF':
            c.set('{%s}val' % W, '000000')
    if not use_auto:
        for p_ in list(root.iter('{%s}p' % W)):
            if txt(p_).replace('\xa0', ' ').startswith('**If automation tools were used'):
                p_.getparent().remove(p_)
        for tb in root.iter('{%s}txbxContent' % W):    # 只去掉"Records excluded"后面的双星号（自动化工具的标记）；单星号（各库命中数）保留
            for p_ in tb.findall('.//w:p', ns):
                flat = re.sub(r'\s+', '', txt(p_))
                if flat.startswith('Recordsexcluded') and flat.endswith('**'):
                    set_text(p_, 'Records excluded')
    dbs = N.get('db_by_source')
    if dbs:
        for p_ in root.iter('{%s}p' % W):
            if txt(p_).replace('\xa0', ' ').startswith('*Consider, if feasible'):
                set_text(p_, STAR_NOTE + 'In this review: ' + '; '.join('%s, %s' % (n_, fmt(v)) for n_, v in dbs) + '.')
    doc_xml = etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True).decode('utf-8')
    if not a.color:
        doc_xml = greyscale(doc_xml)

    # ── 写出新文件：除 document.xml 与页眉外，其余部件原样复制 ──
    tmp = a.out + '.tmp'
    with zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == 'word/document.xml':
                data = doc_xml.encode('utf-8')
            elif item.filename.startswith('word/header') and item.filename.endswith('.xml'):
                hdr = etree.fromstring(data)           # 页眉里的图题被拆成好几段：整段换成 --title
                for p_ in hdr.iter('{%s}p' % W):
                    if 'PRISMA 2020 flow diagram' in txt(p_):
                        set_text(p_, a.title)
                data = etree.tostring(hdr, xml_declaration=True, encoding='UTF-8', standalone=True)
            zout.writestr(item, data)
    os.replace(tmp, a.out)
    z = zipfile.ZipFile(a.out)
    if z.testzip() is not None:
        die('写出的文件损坏')
    etree.fromstring(z.read('word/document.xml'))
    print('\n'.join(log))
    print('回读核对：%d 个框的全部数字都已填入；模板：%s' % (len(expected), 'v2' if is_v2 else 'v1'))
    print('written', os.path.normpath(a.out))


if __name__ == '__main__':
    main()
