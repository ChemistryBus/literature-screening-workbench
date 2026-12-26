#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""各库原始导出 → 标准记录表（records.csv）。列名映射写在一张 map 表里（JSON），逐库可加。

用法:
  python3 -I convert_exports.py --map colmap.json --in 原始导出1.csv [更多] --out records.csv [--db-label PubMed]
colmap.json 形如：
  {"title": ["Article Title", "TI", "题名"], "authors": ["Authors"], "year": ["Publication Year"],
   "doi": ["DOI"], "pmid": ["PMID"], "abstract": ["Abstract"], "journal": ["Source Title", "期刊"],
   "db": null,        // null = 用 --db-label 统一填
   "doctype": ["Document Type"], "keywords": ["Author Keywords"]}
映射不到的列留空；无 title 的行跳过并计数提示。
"""
import argparse, csv, json, sys

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--map', required=True); ap.add_argument('--in', nargs='+', required=True, dest='inputs')
    ap.add_argument('--out', required=True); ap.add_argument('--db-label', default='')
    a = ap.parse_args()
    colmap = json.load(open(a.map, encoding='utf-8'))
    out_rows, skipped = [], 0
    for path in a.inputs:
        with open(path, encoding='utf-8-sig', newline='') as f:
            for r in csv.DictReader(f):
                r = {k.strip(): (v or '').strip() for k, v in r.items()}
                row = {}
                for std, cands in colmap.items():
                    if std == 'db':
                        row['db'] = a.db_label or (r.get(cands[0], '') if cands else '')
                        continue
                    v = ''
                    for c in (cands or []):
                        if r.get(c): v = r[c]; break
                    row[std] = v
                if not row.get('title'):
                    skipped += 1; continue
                pm = row.get('pmid', '')
                if pm.upper().startswith('PUBMED '): row['pmid'] = pm[7:]   # CENTRAL 的 "PUBMED " 前缀
                out_rows.append(row)
    cols = ['title', 'authors', 'journal', 'year', 'doi', 'pmid', 'abstract', 'db', 'doctype', 'keywords', 'raw_citation', 'r1', 'r1_code', 'r1_reason', 'r1_evidence', 'translation_zh']
    with open(a.out, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction='ignore'); w.writeheader(); w.writerows(out_rows)
    print('转换 %d 条 → %s；无题名跳过 %d 条（请先补题名再入池）' % (len(out_rows), a.out, skipped))

if __name__ == '__main__':
    main()
