#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用去重脚本：多个数据库导出合并后去重，四层规则，每移除一条留一行审计。

  层1 DOI 归一化相同 → 层2 PMID 相同 → 层3 标题紧凑化相同（含跨语言）→ 层4 英文题名 Jaccard ≥ 0.92
保留优先级按 config 的库顺序（先出现的库保留）；未列出的库一律让位。

用法:
  python3 -I dedup_records.py --in a.csv b.csv [更多.csv] --out-dir 输出目录 --priority "PubMed,WoS,CENTRAL,..."
输出: deduplicated_records.csv（去重后，带 _kept_from 列）、dedup_audit.csv（逐条审计）、终端摘要。
"""
import argparse, csv, os, re, sys, unicodedata

def die(m): sys.exit('去重中止：' + m)

def norm_doi(d):
    d = (d or '').strip().lower().replace('https://doi.org/', '').replace('http://dx.doi.org/', '')
    return d or ''

def norm_pmid(p):
    m = re.search(r'\d+', p or '')
    return m.group(0) if m else ''

def compact_title(t):
    t = unicodedata.normalize('NFKC', t or '').lower()
    return re.sub(r'[^0-9a-z\u4e00-\u9fff]+', '', t)

def words(t):
    return set(re.findall(r'[a-z0-9]+', (t or '').lower()))

def jaccard(a, b):
    A, B = words(a), words(b)
    return len(A & B) / len(A | B) if A and B else 0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', nargs='+', required=True, dest='inputs')
    ap.add_argument('--out-dir', required=True)
    ap.add_argument('--priority', default='PubMed,WoS,CENTRAL,CINAHL,SPORTDiscus,CNKI,万方,维普,Embase',
                    help='库保留优先级（先者保留；未列出的库让位）')
    ap.add_argument('--title-jaccard', type=float, default=0.92)
    a = ap.parse_args()
    rank = {n: i for i, n in enumerate(x.strip() for x in a.priority.split(',') if x.strip())}

    rows = []
    for path in a.inputs:
        with open(path, encoding='utf-8-sig', newline='') as f:
            for i, r in enumerate(csv.DictReader(f), 1):
                r = {k.strip(): (v or '').strip() for k, v in r.items()}
                if not r.get('title'):
                    continue
                r['_src_file'] = os.path.basename(path); r['_src_row'] = str(i)
                rows.append(r)
    if not rows: die('输入为空')

    def db_rank(r): return rank.get(r.get('db', ''), len(rank) + 1)
    rows.sort(key=db_rank)

    kept, audit = [], []
    seen_doi, seen_pmid, seen_title = {}, {}, []
    for r in rows:
        why = None
        d, p, ct = norm_doi(r.get('doi')), norm_pmid(r.get('pmid')), compact_title(r['title'])
        if d and d in seen_doi: why = '层1 DOI=%s 与 %s（%s）重复' % (d, seen_doi[d]['_temp_id'], seen_doi[d]['db'])
        elif p and p in seen_pmid: why = '层2 PMID=%s 与 %s（%s）重复' % (p, seen_pmid[p]['_temp_id'], seen_pmid[p]['db'])
        elif len(ct) >= 8 and ct in seen_title: why = '层3 紧凑标题与 %s 重复' % seen_title_idx[ct]['_temp_id']
        if not why:
            for k in kept:
                if re.search(r'[a-z]', r['title']) and jaccard(r['title'], k['title']) >= a.title_jaccard:
                    why = '层4 题名 Jaccard %.2f 与 %s（%s）重复' % (jaccard(r['title'], k['title']), k['_temp_id'], k['db']); break
        if why:
            audit.append({'removed_title': r['title'][:80], 'db': r.get('db'), 'src': r['_src_file'] + '#' + r['_src_row'], 'reason': why})
            continue
        r['_temp_id'] = 'R%04d' % (len(kept) + 1)   # 仅用于本脚本内部和审计记录的临时号；不写 no 列——no 是发给复核人的正式编号，由建台脚本分配（输入表自带 no 列时原样保留）
        kept.append(r)
        if d: seen_doi[d] = r
        if p: seen_pmid[p] = r
        if len(ct) >= 8: seen_title.append(ct); seen_title_idx[ct] = r

    os.makedirs(a.out_dir, exist_ok=True)
    cols = list(kept[0].keys())
    with open(os.path.join(a.out_dir, 'deduplicated_records.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(kept)
    with open(os.path.join(a.out_dir, 'dedup_audit.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=['removed_title', 'db', 'src', 'reason']); w.writeheader(); w.writerows(audit)
    print('输入 %d 条（%d 个文件）→ 去重后 %d 条；移除 %d 条（逐条见 dedup_audit.csv）' % (len(rows), len(a.inputs), len(kept), len(audit)))
    for lay in ('层1', '层2', '层3', '层4'):
        n = sum(1 for x in audit if x['reason'].startswith(lay))
        if n: print('  %s：%d' % (lay, n))

if __name__ == '__main__':
    seen_title_idx = {}
    main()
