#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""题录核对：把记录表里的每一条和 Crossref 的登记信息比一遍，列出疑点。只读输入，不改记录表。

  python3 -I audit_records.py --records records.csv --out-dir audit/ [--sleep 0.4] [--limit 0]

做什么：
  - 有 DOI 的：按 DOI 取 Crossref 的题名、年份，和记录表比对。题名不算疑点的条件：规范化之后一方包含另一方
    （Crossref 常只登记主标题，题名里的副标题、方括号年份都不算错）。年份差 1 年只提示不算疑点（网络首发和正式出版的年份常常不同）。
  - 没有 DOI、有题名的：用题名到 Crossref 检索，列出题名高度吻合的候选 DOI，供人工确认。
  - 连题名都没有的（只有原始引文）：用原始引文检索，列出候选。
  - 另外统计：没有摘要的条数。

产出（--out-dir 下）：
  audit_report.md     给人看的疑点清单
  audit_issues.csv    每条疑点一行（编号、类型、记录表里的值、Crossref 的值）
  audit_cache.json    Crossref 的返回缓存（重跑时不再重复请求）
"""
import argparse, csv, json, os, re, sys, time, urllib.parse, urllib.request

UA = 'literature-screening-workbench/1.0 (record audit)'


def get(url, tries=4):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode('utf-8'))
        except Exception as e:
            if i == tries - 1:
                return {'_err': str(e)[:120]}
            time.sleep(3 * (i + 1))


def norm(t):
    t = re.sub(r'\[\d{4}\]$', '', (t or '').strip())            # Crossref 的题名末尾有时带方括号年份
    return re.sub(r'[^0-9a-z\u4e00-\u9fff]+', '', t.lower())


def words(t):
    return set(re.findall(r'[a-z0-9]+', re.sub(r'\[\d{4}\]$', '', (t or '').lower())))


def main():
    ap = argparse.ArgumentParser(description='题录核对')
    ap.add_argument('--records', required=True)
    ap.add_argument('--out-dir', required=True)
    ap.add_argument('--sleep', type=float, default=0.4)
    ap.add_argument('--limit', type=int, default=0, help='只核对前 N 条（调试用）')
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    cache_p = os.path.join(a.out_dir, 'audit_cache.json')
    cache = json.load(open(cache_p, encoding='utf-8')) if os.path.exists(cache_p) else {}
    rows = [r for r in csv.DictReader(open(a.records, encoding='utf-8-sig')) if (r.get('title') or r.get('doi') or r.get('raw_citation'))]
    if a.limit:
        rows = rows[:a.limit]
    issues, nodoi = [], []

    def label(r, i):
        return r.get('no') or (r.get('title') or r.get('raw_citation') or '')[:40] or '#%d' % (i + 1)

    def crossref_work(doi):
        if doi not in cache:
            w = get('https://api.crossref.org/works/' + urllib.parse.quote(doi))
            cache[doi] = {'_err': w['_err']} if '_err' in w else w.get('message', {})
            time.sleep(a.sleep)
        return cache[doi]

    for i, r in enumerate(rows):
        lab = label(r, i)
        doi, year, title = (r.get('doi') or '').strip(), (r.get('year') or '').strip(), (r.get('title') or '').strip()
        if doi:
            m = crossref_work(doi)
            if m.get('_err'):
                issues.append({'id': lab, 'type': 'Crossref 查不到这个 DOI', 'record': doi, 'crossref': m['_err'][:60]}); continue
            cr_title = (m.get('title') or [''])[0]
            nt, nc = norm(title), norm(cr_title)
            if not title:
                issues.append({'id': lab, 'type': '记录表里没有题名', 'record': '', 'crossref': cr_title[:90]})
            elif nc and not (nc in nt or nt in nc or nc[:50] == nt[:50]):
                issues.append({'id': lab, 'type': '题名与 Crossref 不一致', 'record': title[:90], 'crossref': cr_title[:90]})
            cr_year = str(((m.get('issued', {}) or {}).get('date-parts') or [['']])[0][0] or '')
            if year and cr_year and year != cr_year:
                issues.append({'id': lab, 'type': '年份差 1 年（提示）' if abs(int(year) - int(cr_year)) == 1 else '年份不一致', 'record': year, 'crossref': cr_year})
            continue
        # 没有 DOI：找候选
        q = title or (r.get('raw_citation') or '').strip()
        if not q:
            continue
        w = get('https://api.crossref.org/works?rows=3&query.bibliographic=' + urllib.parse.quote(q[:300]))
        time.sleep(a.sleep)
        cand = []
        for x in ((w.get('message', {}) or {}).get('items') or [])[:3]:
            ct = (x.get('title') or [''])[0]
            cw = words(ct)
            ov = len(words(q) & cw) / len(cw) if cw else 0
            if ct and (norm(ct) == norm(title) or ov >= 0.9):
                cand.append({'doi': x.get('DOI', ''), 'title': ct[:90], 'overlap': round(ov, 2)})
        nodoi.append({'id': lab, 'type': '没有题名，只有原始引文' if not title else '没有 DOI', 'query': q[:90], 'candidates': cand})

    sev = [x for x in issues if '提示' not in x['type']]
    no_abs = sum(1 for r in rows if not (r.get('abstract') or '').strip())
    with open(os.path.join(a.out_dir, 'audit_issues.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        wr = csv.DictWriter(f, fieldnames=['id', 'type', 'record', 'crossref']); wr.writeheader()
        wr.writerows(issues + [{'id': x['id'], 'type': x['type'], 'record': x['query'], 'crossref': ' | '.join('%s (%s)' % (c['title'][:60], c['doi']) for c in x['candidates'])} for x in nodoi])
    with open(os.path.join(a.out_dir, 'audit_report.md'), 'w', encoding='utf-8') as f:
        f.write('# 题录核对报告\n\n核对 %d 条。疑点 %d 条（另有 %d 条年份差 1 年的提示）；没有 DOI 的 %d 条，其中找到候选 DOI 的 %d 条；没有摘要 %d 条。\n\n'
                % (len(rows), len(sev), len(issues) - len(sev), len(nodoi), sum(1 for x in nodoi if x['candidates']), no_abs))
        f.write('## 疑点（需要人工处理）\n\n')
        for x in sev:
            f.write('- **%s**（%s）\n  - 记录表：%s\n  - Crossref：%s\n' % (x['id'], x['type'], x['record'], x['crossref']))
        f.write('\n## 没有 DOI 的记录（候选 DOI 需要人工确认后再用）\n\n')
        for x in nodoi:
            f.write('- **%s**（%s）%s\n' % (x['id'], x['type'], x['query']))
            for c in x['candidates']:
                f.write('  - 候选：%s  DOI %s（重合度 %.2f）\n' % (c['title'], c['doi'], c['overlap']))
        f.write('\n## 年份差 1 年（提示，通常是网络首发与正式出版年份不同）\n\n')
        for x in issues:
            if x not in sev:
                f.write('- %s：%s / %s\n' % (x['id'], x['record'], x['crossref']))
    json.dump(cache, open(cache_p, 'w', encoding='utf-8'), ensure_ascii=False)
    print('核对 %d 条：疑点 %d，年份提示 %d，没有 DOI %d（有候选 %d），没有摘要 %d → %s' % (
        len(rows), len(sev), len(issues) - len(sev), len(nodoi), sum(1 for x in nodoi if x['candidates']), no_abs, os.path.join(a.out_dir, 'audit_report.md')))


if __name__ == '__main__':
    main()
