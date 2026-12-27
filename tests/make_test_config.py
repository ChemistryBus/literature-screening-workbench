#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从建台 config 与记录表生成测试配置：smoke_generic / regression_generic / e2e_full_generic / e2e_demo
共用这一份，不需要手填任何条数或编号。

用法:
  python3 -I tests/make_test_config.py --config config.json --records records.csv --out test_config.json

config 里的页面路径（guide_html / design_html / hint_html）相对路径按 config 所在目录解析；
生成器会从这几份页面文件里各抽两段纯文字，写成 topic_expect（检查"题目文案确实注入到了页面上"）。
"""
import argparse, csv, json, os, re, sys
from collections import Counter

CJK = re.compile(r'[\u4e00-\u9fff]')
R1_MAJOR = ('候选', '疑似', '')


def dig(no, prefix):
    return no[len(prefix):] if no.startswith(prefix) else no


def snippets(path, n=2):
    """从页面文件里抽几段不含标签、不换行的纯文字，作为"页面已注入"的检查串（已做正则转义）。"""
    try:
        s = open(path, encoding='utf-8').read()
    except OSError:
        return []
    out = []
    for m in re.finditer(r'>([^<>]+)<', s):
        t = m.group(1).strip()
        if len(t) < 10 or '\n' in t or '&' in t:
            continue
        t = re.sub(r'([.*+?^${}()|\[\]\\/])', r'\\\1', t)
        if t not in out:
            out.append(t)
        if len(out) >= n:
            break
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', required=True)
    ap.add_argument('--records', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--removed-ids', default='', help='筛选前已移出、不应出现在池内的编号（逗号分隔），可选；填了回归测试才会跑 N17')
    a = ap.parse_args()
    cfg = json.load(open(a.config, encoding='utf-8'))
    rows = list(csv.DictReader(open(a.records, encoding='utf-8-sig')))
    P = cfg['id_prefix']
    g = lambda r, *names: next(((r.get(k) or '').strip() for k in names if (r.get(k) or '').strip()), '')
    nos = [g(r, 'no') or '%s%03d' % (P, i) for i, r in enumerate(rows, 1)]
    have = set(nos)
    id_max = max(int(re.sub(r'\D', '', n) or 0) for n in nos)
    major = sum(1 for r in rows if g(r, 'r1') in R1_MAJOR)
    rev = cfg.get('reviewers') or [{'name': '复核人甲'}, {'name': '复核人乙'}]
    base = os.path.dirname(os.path.abspath(a.config))
    page = lambda k: os.path.join(base, cfg[k]) if cfg.get(k) and not os.path.isabs(cfg[k]) else cfg.get(k, '')

    # 关键词：题名里出现最多的 5 字母以上英文词；全是中文题名时取第一条题名的前两个字
    words = Counter(w for r in rows for w in re.findall(r'[a-z]{5,}', (r.get('title') or '').lower()))
    kw = words.most_common(1)[0][0] if words else (rows[0].get('title') or '').strip()[:2]
    probe = {
        'first': nos[0], 'matrix': nos[0], 'links': nos[0], 'kw': kw,
        'd1': next((n for n, r in zip(nos, rows) if g(r, 'r1') in R1_MAJOR), nos[0]),   # 默认队列（重点复核）里的一条，用于搜索框精确查找
        'nav': [nos[-1], nos[min(2, len(nos) - 1)]],
        'ids': [['#' + dig(nos[0], P), nos[0]], [nos[0], nos[0]], [dig(nos[0], P), nos[0]], [P.lower() + dig(nos[0], P), nos[0]]],
        'registry': [x.strip() for x in a.removed_ids.split(',') if x.strip()],
    }
    full = [n for n, r in zip(nos, rows) if all(g(r, k) for k in ('authors', 'journal', 'doctype', 'keywords'))]
    if full:
        probe['matrix'] = full[0]
    both = [n for n, r in zip(nos, rows) if g(r, 'doi') and g(r, 'pmid')]
    probe['links'] = (both or [n for n, r in zip(nos, rows) if g(r, 'doi')] or nos[:1])[0]
    tr = [n for n, r in zip(nos, rows) if g(r, 'translation_zh', 'trans')]
    # 不该出现译文块的两种记录：没有译文的中文题名记录；既无摘要又无译文的记录
    cn = [n for n, r in zip(nos, rows) if CJK.search(r.get('title') or '') and not g(r, 'translation_zh', 'trans')]
    if cn:
        probe['cn'] = cn[0]
    noabs = [n for n, r in zip(nos, rows) if not g(r, 'abstract') and not g(r, 'translation_zh', 'trans')]
    if noabs:
        probe['noAbs'] = noabs[0]
    if tr:
        probe['trans_ids'] = tr[:3]
    if len(nos) >= 4:
        probe['migOld'] = {dig(nos[0], P): {'decision': '纳入'}, '%s-%s' % (P, dig(nos[1], P)): {'decision': '待定'}, nos[2]: {'decision': '排除', 'code': cfg['codes'][0]['id']}}
        probe['migNew'] = nos[:3]
        probe.update(hold2=nos[1], hold3=nos[2], hold4=nos[3])
    topic_expect = []
    for name, key, page_name in (('判定指引页已注入页面', 'guide_html', 'guide'), ('研究设计页已注入页面', 'design_html', 'design'), ('纳入提示卡已注入页面', 'hint_html', 'hint')):
        must = snippets(page(key)) if page(key) else []
        if must:
            topic_expect.append({'name': name, 'page': page_name, 'must': must})

    out = {
        'bench_name': cfg['bench_name'], 'app_version': cfg['app_version'],
        'id_prefix': P, 'ls_prefix': cfg['ls_prefix'], 'password': cfg['password'],
        'export_prefix': cfg.get('export_prefix', 'R2复核结果_'), 'export_prefix_r3': cfg.get('export_prefix_r3', 'R3分歧清单_'),
        'dbname': cfg.get('dbname', {}), 'db_order': cfg.get('db_order') or list((cfg.get('dbname') or {}).keys()),
        'codes': cfg['codes'], 'code_ids': [c['id'] for c in cfg['codes']], 'citation_tracking': bool(cfg.get('citation_tracking')),
        'reviewerA': rev[0]['name'], 'reviewerB': rev[1]['name'],
        'reviewers': rev,
        'n_records': len(rows), 'max_no': nos[-1], 'id_max': id_max,
        'removed_ids': ['%s%03d' % (P, i) for i in range(1, id_max + 1) if '%s%03d' % (P, i) not in have],
        'major': major, 'expect_translations': len(tr),
        'ai_precheck': any(g(r, 'r1') for r in rows),   # 记录表里有没有 AI 初判
        'probe': probe, 'topic_expect': topic_expect,
    }
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)   # 输出目录不存在就建
    json.dump(out, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('测试配置已生成：%s（记录 %d 条，最大编号 %s，空号 %d 个，重点复核 %d 条）' % (a.out, len(rows), nos[-1], len(out['removed_ids']), major))


if __name__ == '__main__':
    main()
