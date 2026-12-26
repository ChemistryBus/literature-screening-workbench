#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""在 PubMed 上执行一条检索式，把结果整理成标准记录表（records.csv）。

  python3 -I search_pubmed.py --query '("beta-alanine"[tiab]) AND (sprint[tiab])' --retmax 200 --out pubmed.csv [--log search_log.json]

- --query 直接给检索式；或 --file 从文本文件读（一行或多行都行，会合并成一行）。
- --retmax 最多取多少条（PubMed 一次检索最多返回 9999 条；默认 200）。
- --log 把检索式、命中总数、检索日期、实际取回条数写成 JSON——这是写方法学和填流程图要用的"检索记录"。
- 走的是 NCBI 公开接口，不需要密钥；有 NCBI_API_KEY 环境变量时自动带上（额度更高）。请求之间留间隔，不并发。
- 只做检索和格式转换：不去重、不筛选。去重用 dedup_records.py，筛选在复核台里由人完成。
- 其他数据库（Web of Science、Embase、CENTRAL、CNKI 等）需要订阅账号，请在本人的账号下导出后用 convert_exports.py 转换。
"""
import argparse, csv, json, os, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

API = 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
COLS = ['title', 'authors', 'journal', 'year', 'doi', 'pmid', 'abstract', 'db', 'doctype', 'keywords', 'raw_citation',
        'r1', 'r1_code', 'r1_reason', 'r1_evidence', 'translation_zh', 'track_dir', 'origin']


def get(url, tries=4):
    key = os.environ.get('NCBI_API_KEY')
    if key:
        url += '&api_key=' + urllib.parse.quote(key)
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'literature-screening-workbench/1.0'})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:                       # 网络抖动或限流：等一下再试
            if i == tries - 1:
                sys.exit('NCBI 接口请求失败：%s（%s）' % (url[:90], e))
            time.sleep(2 * (i + 1))


def text(el):
    return ''.join(el.itertext()).strip() if el is not None else ''


def main():
    ap = argparse.ArgumentParser(description='PubMed 检索 → 标准记录表')
    ap.add_argument('--query'); ap.add_argument('--file')
    ap.add_argument('--out', required=True)
    ap.add_argument('--retmax', type=int, default=200)
    ap.add_argument('--log')
    a = ap.parse_args()
    if a.file:
        q = ' '.join(x.strip() for x in open(a.file, encoding='utf-8').read().splitlines() if x.strip() and not x.strip().startswith('#'))
    else:
        q = a.query
    if not q:
        sys.exit('请用 --query 或 --file 给出检索式')

    count_url = API + 'esearch.fcgi?' + urllib.parse.urlencode({'db': 'pubmed', 'term': q, 'retmax': 0, 'retmode': 'json'})
    total = int(json.loads(get(count_url))['esearchresult']['count'])
    n = min(a.retmax, total)
    ids = []
    for start in range(0, n, 500):
        u = API + 'esearch.fcgi?' + urllib.parse.urlencode({'db': 'pubmed', 'term': q, 'retmax': min(500, n - start), 'retstart': start, 'retmode': 'json'})
        ids += json.loads(get(u))['esearchresult']['idlist']
        time.sleep(0.4)

    rows = []
    for i in range(0, len(ids), 150):
        u = API + 'efetch.fcgi?' + urllib.parse.urlencode({'db': 'pubmed', 'id': ','.join(ids[i:i + 150]), 'retmode': 'xml'})
        root = ET.fromstring(get(u))
        for art in root.findall('.//PubmedArticle'):
            mc = art.find('MedlineCitation'); art_el = mc.find('Article')
            pmid = text(mc.find('PMID'))
            abst = ' '.join((text(s.find('Label')) + ': ' if s.find('Label') is not None else '') + text(s) for s in art_el.findall('.//Abstract/AbstractText'))
            authors = ', '.join((text(x.find('LastName')) or text(x.find('CollectiveName'))) + (' ' + text(x.find('Initials')) if x.find('Initials') is not None else '')
                                for x in art_el.findall('.//AuthorList/Author'))
            doi = next((text(x) for x in art.findall('.//ArticleIdList/ArticleId') if x.get('IdType') == 'doi'), '')
            pd = art_el.find('Journal/JournalIssue/PubDate')
            year = text(pd.find('Year')) or text(pd.find('MedlineDate'))[:4]
            rows.append({
                'title': text(art_el.find('ArticleTitle')), 'authors': authors,
                'journal': text(art_el.find('Journal/ISOAbbreviation')) or text(art_el.find('Journal/Title')),
                'year': year, 'doi': doi, 'pmid': pmid, 'abstract': abst, 'db': 'PubMed',
                'doctype': '; '.join(text(x) for x in art_el.findall('.//PublicationTypeList/PublicationType')),
                'keywords': '; '.join(text(x) for x in mc.findall('.//KeywordList/Keyword')),
            })
        time.sleep(0.4)

    with open(a.out, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction='ignore'); w.writeheader(); w.writerows(rows)
    log = {'database': 'PubMed', 'query': q, 'hits_total': total, 'retrieved': len(rows), 'retmax': a.retmax,
           'searched_at': time.strftime('%Y-%m-%d %H:%M'), 'source': 'NCBI E-utilities (esearch + efetch)'}
    if a.log:
        json.dump(log, open(a.log, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print('PubMed 命中 %d 条，取回 %d 条（上限 %d）→ %s' % (total, len(rows), a.retmax, a.out))
    if len(rows) != len(ids):
        sys.exit('取回的条数（%d）和检索到的编号数（%d）不一致，请重跑' % (len(rows), len(ids)))
    no_abs = sum(1 for r in rows if not r['abstract'])
    if no_abs:
        print('其中 %d 条没有摘要（综述、评论、通讯等常见），复核台上只显示题录' % no_abs)


if __name__ == '__main__':
    main()
