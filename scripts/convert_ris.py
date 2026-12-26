#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 RIS 格式的导出文件转成标准记录表。Web of Science、EndNote、Zotero、许多图书馆系统都能导出 RIS。

  python3 -I convert_ris.py --in 导出1.ris 导出2.txt --out wos.csv --db-label WoS

- RIS 每条记录以 `TY  - ` 开头、`ER  - ` 结尾，中间每行是"两个字母的标签 - 内容"。
- --db-label 是这些记录的来源库短标签（要和 config 的 dbname 对得上）；不给时用 "RIS"。
- 没有 TI（题名）的记录跳过并计数——先补好题名再入池。
- 多个文件可以一起给；输出字段与其他转换脚本一致（见 docs/record_format.md）。
"""
import argparse, csv, os, re, sys

COLS = ['title', 'authors', 'journal', 'year', 'doi', 'pmid', 'abstract', 'db', 'doctype', 'keywords', 'raw_citation',
        'r1', 'r1_code', 'r1_reason', 'r1_evidence', 'translation_zh', 'track_dir', 'origin']
TAG = re.compile(r'^([A-Z][A-Z0-9])  - ?(.*)$')


def parse_ris(text):
    """返回 [{标签: [值, …]}, …]。同一个标签出现多次（作者、关键词）都保留。"""
    recs, cur = [], None
    for line in text.splitlines():
        m = TAG.match(line.rstrip('\r'))
        if not m:
            continue
        tag, val = m.group(1), m.group(2).strip()
        if tag == 'TY':
            cur = {}
        if cur is None:
            continue
        if tag == 'ER':
            recs.append(cur); cur = None
        else:
            cur.setdefault(tag, []).append(val)
    if cur:
        recs.append(cur)
    return recs


def one(rec, *tags):
    for t in tags:
        if rec.get(t):
            return rec[t][0]
    return ''


def main():
    ap = argparse.ArgumentParser(description='RIS → 标准记录表')
    ap.add_argument('--in', nargs='+', required=True, dest='inputs')
    ap.add_argument('--out', required=True)
    ap.add_argument('--db-label', default='RIS')
    a = ap.parse_args()
    rows, skipped = [], 0
    for path in a.inputs:
        raw = open(path, 'rb').read()
        try:
            text = raw.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = raw.decode('gb18030', errors='replace')       # 部分中文库的导出是国标编码
        for r in parse_ris(text):
            title = one(r, 'TI', 'T1', 'CT')
            if not title:
                skipped += 1
                continue
            doi = one(r, 'DO').replace('https://doi.org/', '').strip()
            rows.append({
                'title': title,
                'authors': ', '.join(r.get('AU', []) + r.get('A1', [])),
                'journal': one(r, 'JO', 'T2', 'JF', 'JA'),
                'year': (one(r, 'PY', 'Y1', 'DA'))[:4],
                'doi': doi,
                'pmid': one(r, 'AN') if one(r, 'AN').isdigit() else '',
                'abstract': ' '.join(r.get('AB', []) + r.get('N2', [])),
                'db': a.db_label,
                'doctype': one(r, 'TY', 'M3'),
                'keywords': '; '.join(r.get('KW', []) + r.get('DE', [])),
            })
    with open(a.out, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
    print('转换 %d 条 → %s；无题名跳过 %d 条（请先补题名再入池）' % (len(rows), a.out, skipped))


if __name__ == '__main__':
    main()
