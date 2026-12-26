#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成一份编造的记录表，用来演示和测试复核台（不含任何真实文献）。

  python3 -I examples/make_demo_records.py --n 120 --out demo_records.csv [--seed 20261226]

生成的记录刻意覆盖复核台会遇到的各种情况：中英文题名、有无摘要、有无译文、有无 DOI / PMID、
2000 年前发表、缺作者或刊名、AI 初判的三种取值和排除码。固定随机种子，每次生成的结果相同。
"""
import argparse, csv, random

COLS = ['title', 'authors', 'journal', 'year', 'doi', 'pmid', 'abstract', 'db', 'doctype', 'keywords', 'raw_citation',
        'r1', 'r1_code', 'r1_reason', 'r1_evidence', 'translation_zh', 'track_dir', 'origin']
TOPICS = ['supplementation', 'training', 'adolescent', 'soccer', 'swimming', 'cycling', 'nutrition', 'exercise', 'recovery', 'strength']
DBS = ['PubMed', 'WoS', 'CENTRAL', 'CINAHL', 'SPORTDiscus', 'CNKI', '万方', '维普']
CODES = [('E1', '均龄为成人，不符合人群标准'), ('E2', '干预不是目标干预'), ('E3', '综述，不是原始研究'), ('E6', '全文不是中英文')]


def main():
    ap = argparse.ArgumentParser(description='生成编造的演示记录表')
    ap.add_argument('--n', type=int, default=120)
    ap.add_argument('--out', required=True)
    ap.add_argument('--seed', type=int, default=20261226)
    a = ap.parse_args()
    rnd = random.Random(a.seed)
    rows = []
    for i in range(a.n):
        t = ' '.join(rnd.sample(TOPICS, 3))
        cn = i % 9 == 0
        title = ('编造示例记录%03d：青少年运动员补充剂与训练适应的随机对照研究' % (i + 1)) if cn else ('Fabricated record %03d on %s in youth athletes: a randomized trial' % (i + 1, t))
        abstract = '' if i % 13 == 0 else ('Fabricated abstract %d. %d participants (mean age %.1f +/- %.1f y) were randomized to the intervention or placebo; outcomes were measured before and after %d weeks (p < 0.05).' % (i + 1, 20 + i % 30, 14 + (i % 5), 0.8 + (i % 4) * 0.2, 4 + i % 8))
        if i % 17 == 0:
            r1, code, why = '候选', '', '编造的初判：摘要看起来符合全部纳入条件'
        elif i % 3 == 0:
            r1, code, why = '疑似', '', '编造的初判：关键信息不足，需要看全文'
        else:
            code, why = rnd.choice(CODES)
            r1 = '排除'
        trans = ('【题名】编造题名译文%03d 【摘要】这是一段编造的中文参考译文，仅用于演示。' % (i + 1)) if (abstract and i % 3 != 0) else ''
        rows.append({
            'title': title, 'authors': '' if i % 11 == 0 else 'Author%c A, Author%c B' % (65 + i % 26, 66 + i % 26),
            'journal': '' if i % 19 == 0 else 'Journal of Fabricated Studies %d' % (i % 7 + 1),
            'year': str(1995 + i % 5) if i % 23 == 0 else str(2000 + i % 27),
            'doi': '10.0000/fabricated.%03d' % (i + 1) if i % 2 == 0 else '', 'pmid': str(30000000 + i) if i % 5 == 0 else '',
            'abstract': abstract, 'db': DBS[i % len(DBS)], 'doctype': '' if i % 7 == 0 else rnd.choice(['Article', 'Review', 'Randomized Controlled Trial']),
            'keywords': '' if i % 6 == 0 else 'supplementation;youth',
            'raw_citation': 'Fabricated raw citation %d. J Fabr Stud. 2010;1:1-2.' % (i + 1) if abstract == '' else '',
            'r1': r1, 'r1_code': code, 'r1_reason': why, 'r1_evidence': 'participants (mean age' if abstract else '',
            'translation_zh': trans,
        })
    with open(a.out, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
    print('已生成 %d 条编造记录 → %s' % (len(rows), a.out))


if __name__ == '__main__':
    main()
