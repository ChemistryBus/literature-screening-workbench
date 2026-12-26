#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""引文追踪取数：以纳入研究（种子）为起点，向后查参考文献，向前查引用它的文章，输出标准记录表。

  python3 -I fetch_citations.py --seeds seeds.txt --out-dir ct_run/ [--max-forward 1000] [--sleep 0.5] [--no-resolve] [--no-enrich]

seeds.txt 每行一个种子，三种写法：
    DOI                              只有 DOI
    DOI,PMID                         DOI + PMID（有的话尽量给：Europe PMC 的向前引用按 PMID 查）
    标签,DOI,PMID                    再加一个标签（如研究编号或"作者 年份"），页面上的「来源」行会写"被 标签 列为参考文献"
  # 开头是注释。种子自己如果出现在结果里（两篇种子互相引用），会被剔除并记录。

做什么：
  向后（种子列出的参考文献）：Crossref 登记的参考文献列表 + OpenAlex 的 referenced_works，取并集。
      只有原始引文、没有题名和 DOI 的条目，默认用 Crossref 按整条引文去找回题名和 DOI（--no-resolve 关掉）；
      找回的条目标记来源，原始引文保留在 raw_citation 列里；找不回的题名留空、只留原始引文——**这些必须人工核对后才能建台**。
  补摘要（默认开启，--no-enrich 关掉）：参考文献那一侧的记录通常没有摘要，不能直接做标题摘要筛选。
      对每条没有摘要的记录，依次用 Europe PMC（按 DOI 或 PMID）和 OpenAlex（按 DOI）去找摘要；找不到的保持为空，数量写进日志。
  向前（引用了种子的文章）：Europe PMC、Semantic Scholar、OpenAlex 三个引文索引，取并集，各自翻页到上限。

产出（都在 --out-dir 下）：
    records.csv        标准记录表（带 track_dir / origin 两列，db 列 = 引文追踪；_sources 列记着每条来自哪几个来源）
    ct_log.json        检索日期、每个种子的各来源条数——写方法和填流程图要用
    raw/               每个接口的原始返回（联网抓取不可复现，必须存档）

说明：
  - Web of Science、Scopus 的引文索引需要订阅，不在本脚本范围内；没查要在局限性里写明。
  - 接口都不要密钥。OpenAlex 建议把邮箱放在本机 ~/.config/openalex/mailto（礼貌池）；任何密钥只放本机配置文件。
  - 抓取之后照常走 dedup_records.py 去重、audit_records.py 核对题录，再 build_workbench.py 建台（config 里 citation_tracking: true）。
"""
import argparse, csv, json, os, re, sys, time, urllib.parse, urllib.request

COLS = ['title', 'authors', 'journal', 'year', 'doi', 'pmid', 'abstract', 'db', 'doctype', 'keywords', 'raw_citation',
        'r1', 'r1_code', 'r1_reason', 'r1_evidence', 'translation_zh', 'track_dir', 'origin', '_sources']
UA = 'literature-screening-workbench/1.0 (citation tracking)'


def mailto():
    try:
        return open(os.path.expanduser('~/.config/openalex/mailto')).read().strip()
    except OSError:
        return ''


def norm_doi(d):
    d = (d or '').strip().lower()
    return re.sub(r'^https?://(dx\.)?doi\.org/', '', d)


def norm_title(t):
    return re.sub(r'[^0-9a-z\u4e00-\u9fff]+', '', (t or '').lower())


def words(t):
    return set(re.findall(r'[a-z0-9]+', (t or '').lower()))


class Fetch:
    def __init__(self, out_dir, sleep):
        self.raw = os.path.join(out_dir, 'raw'); os.makedirs(self.raw, exist_ok=True)
        self.sleep = sleep; self.n = 0; self.errors = []

    def get(self, url):
        self.n += 1
        tag = '%03d_%s' % (self.n, re.sub(r'[^a-z0-9]+', '_', urllib.parse.urlparse(url).netloc)[:30])
        for attempt in range(4):
            try:
                req = urllib.request.Request(url, headers={'User-Agent': UA + (' (mailto: %s)' % mailto() if mailto() else '')})
                with urllib.request.urlopen(req, timeout=60) as r:
                    data = r.read()
                open(os.path.join(self.raw, tag + '.txt'), 'wb').write(data)
                time.sleep(self.sleep)
                return json.loads(data.decode('utf-8'))
            except Exception as e:
                if attempt == 3:
                    self.errors.append('%s → %s' % (url[:100], e))
                    return None
                time.sleep(3 * (attempt + 1))


def paged(fetch, url, items, cap):
    """翻页：url 里带 {cursor} 或 {offset} 占位；items(data) 取出条目列表。"""
    out, cursor, offset = [], '*', 0
    while len(out) < cap:
        u = url.replace('{cursor}', urllib.parse.quote(cursor)).replace('{offset}', str(offset))
        d = fetch.get(u)
        if not d:
            break
        got = items(d)
        out += got
        nxt = d.get('meta', {}).get('next_cursor') if isinstance(d.get('meta'), dict) else None
        if not got or len(got) < 2:
            break
        if '{cursor}' in url:
            if not nxt or nxt == cursor:
                break
            cursor = nxt
        else:
            offset += len(got)
            if '{offset}' not in url:
                break
    return out[:cap]


def main():
    ap = argparse.ArgumentParser(description='引文追踪取数')
    ap.add_argument('--seeds', required=True)
    ap.add_argument('--out-dir', required=True)
    ap.add_argument('--max-forward', type=int, default=1000, help='每个种子、每个来源最多取多少条向前引用（默认 1000）')
    ap.add_argument('--sleep', type=float, default=0.5)
    ap.add_argument('--no-resolve', action='store_true', help='不用 Crossref 找回"只有原始引文"的参考文献')
    ap.add_argument('--no-enrich', action='store_true', help='不给缺摘要的记录补摘要')
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)

    seeds = []
    for ln, line in enumerate(open(a.seeds, encoding='utf-8'), 1):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        f = [x.strip() for x in line.split(',')]
        if len(f) == 1:
            label, doi, pmid = f[0], f[0], ''
        elif len(f) == 2:
            label, doi, pmid = (f[0], f[0], f[1]) if f[1].isdigit() else (f[0], f[1], '')
        else:
            label, doi, pmid = f[0], f[1], f[2]
        seeds.append({'label': label, 'doi': norm_doi(doi), 'pmid': pmid})
    if not seeds:
        sys.exit('seeds.txt 为空')
    seed_dois = {s['doi'] for s in seeds}
    F = Fetch(a.out_dir, a.sleep)

    cand = {}     # 键 → 记录（多个来源合并）
    def add(key, rec, origin, direction, src):
        if not key:
            return
        e = cand.get(key)
        if e is None:
            e = cand[key] = {'title': '', 'authors': '', 'journal': '', 'year': '', 'doi': '', 'pmid': '', 'abstract': '',
                             'raw_citation': '', 'origins': [], 'directions': [], 'sources': []}
        for k in ('title', 'authors', 'journal', 'year', 'pmid', 'abstract'):
            if not e[k] and rec.get(k):
                e[k] = rec[k]
        if not e['doi'] and rec.get('doi'):
            e['doi'] = rec['doi']
        if not e['raw_citation'] and rec.get('raw_citation'):
            e['raw_citation'] = rec['raw_citation']
        if origin and origin not in e['origins']:
            e['origins'].append(origin)
        if direction not in e['directions']:
            e['directions'].append(direction)
        if src not in e['sources']:
            e['sources'].append(src)

    def key_of(doi, pmid, title):
        return ('d:' + doi) if doi else (('p:' + pmid) if pmid else ('t:' + norm_title(title)[:80] if norm_title(title) else ''))

    log = {'searched_at': time.strftime('%Y-%m-%d %H:%M'), 'max_forward_per_source': a.max_forward, 'seeds': [], 'dropped_seed_records': [], 'errors': []}
    for s in seeds:
        lab, doi, pmid = s['label'], s['doi'], s['pmid']
        back_o, fwd_o = '被 %s 列为参考文献' % lab, '引用了 %s' % lab
        L = {'label': lab, 'doi': doi, 'pmid': pmid, 'backward_crossref': 0, 'backward_openalex': 0, 'resolved': 0, 'unresolved': 0,
             'forward_europepmc': 0, 'forward_semanticscholar': 0, 'forward_openalex': 0}
        # ── 向后：Crossref 的参考文献列表 ──
        w = F.get('https://api.crossref.org/works/' + urllib.parse.quote(doi))
        unresolved = []
        if w:
            for ref in (w.get('message', {}).get('reference') or []):
                t = (ref.get('article-title') or '').strip()
                rd = norm_doi(ref.get('DOI') or '')
                raw = (ref.get('unstructured') or '').strip()
                au = ref.get('author', '') if isinstance(ref.get('author'), str) else ', '.join(ref.get('author', []) if isinstance(ref.get('author'), list) else [])
                yr = str(ref.get('year') or ref.get('issued', '') or '')
                if not t and not rd and not raw:
                    continue
                add(key_of(rd, '', t), {'title': t, 'authors': au, 'year': yr, 'doi': rd, 'raw_citation': raw}, back_o, 'backward', 'crossref')
                if not t and raw:
                    unresolved.append(raw)
                L['backward_crossref'] += 1
        # ── 向后：OpenAlex 的 referenced_works ──
        oa = F.get('https://api.openalex.org/works/doi:' + urllib.parse.quote(doi) + '?select=id,referenced_works')
        if oa:
            ids = [x.rsplit('/', 1)[-1] for x in (oa.get('referenced_works') or [])]
            for i in range(0, len(ids), 40):
                d = F.get('https://api.openalex.org/works?filter=openalex:' + '|'.join(ids[i:i + 40]) + '&per-page=50&select=title,doi,publication_year,authorships,ids,primary_location')
                for x in (d or {}).get('results', []):
                    src_loc = (x.get('primary_location') or {}).get('source') or {}
                    add(key_of(norm_doi(x.get('doi')), '', x.get('title')),
                        {'title': x.get('title') or '', 'doi': norm_doi(x.get('doi')), 'year': str(x.get('publication_year') or ''),
                         'authors': ', '.join(au_.get('author', {}).get('display_name', '') for au_ in (x.get('authorships') or [])),
                         'journal': src_loc.get('display_name', '')}, back_o, 'backward', 'openalex')
                    L['backward_openalex'] += 1
        # ── 向后：只有原始引文的条目，用 Crossref 按整条引文找回题名和 DOI ──
        if unresolved and not a.no_resolve:
            for raw in unresolved:
                d = F.get('https://api.crossref.org/works?rows=1&query.bibliographic=' + urllib.parse.quote(raw[:300]))
                it = ((d or {}).get('message', {}) or {}).get('items') or []
                if it:
                    x = it[0]
                    t = (x.get('title') or [''])[0]
                    rw, tw = words(raw), words(t)
                    au_ok = any(words(a_.get('family', '')) and words(a_['family']) <= rw for a_ in (x.get('author') or []) if isinstance(a_, dict))
                    if (tw and len(tw & rw) / len(tw) >= 0.8) or au_ok:     # 题名几乎全部出现在引文里，或作者姓对得上
                        rd = norm_doi(x.get('DOI'))
                        add(key_of(rd, '', t), {'title': t, 'doi': rd, 'year': str((x.get('issued', {}) or {}).get('date-parts', [['']])[0][0] or ''),
                                                'authors': ', '.join((a_.get('family', '') + ' ' + a_.get('given', '')[:1]) for a_ in (x.get('author') or []) if isinstance(a_, dict)),
                                                'journal': (x.get('container-title') or [''])[0], 'raw_citation': raw}, back_o, 'backward', 'crossref-resolved')
                        L['resolved'] += 1
                        continue
                L['unresolved'] += 1
        # ── 向前：Europe PMC（按 PMID；没有就先用 DOI 查出 PMID）──
        if not pmid:
            d = F.get('https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=DOI:%s&format=json&pageSize=1' % urllib.parse.quote('"' + doi + '"'))
            pmid = str((((d or {}).get('resultList', {}) or {}).get('result') or [{}])[0].get('pmid', '') or '')
            L['pmid'] = pmid; L['pmid_lookup'] = 'by DOI via Europe PMC' if pmid else 'not found'
        if pmid:
            lst = paged(F, 'https://www.ebi.ac.uk/europepmc/webservices/rest/MED/%s/citations?page=1&pageSize=100&format=json' % pmid, lambda d: d.get('citationList', {}).get('citation', []), a.max_forward)
            for x in lst:
                add(key_of(norm_doi(x.get('doi')), x.get('id', ''), x.get('title')),
                    {'title': x.get('title', ''), 'authors': x.get('authorString', ''), 'year': str(x.get('pubYear', '')), 'doi': norm_doi(x.get('doi')), 'pmid': x.get('id', ''), 'journal': x.get('journalAbbreviation', '')}, fwd_o, 'forward', 'europepmc')
            L['forward_europepmc'] = len(lst)
        # ── 向前：Semantic Scholar ──
        lst = paged(F, 'https://api.semanticscholar.org/graph/v1/paper/DOI:%s/citations?fields=title,abstract,year,authors,externalIds&limit=100&offset={offset}' % urllib.parse.quote(doi), lambda d: [x.get('citingPaper', {}) for x in d.get('data', [])], a.max_forward)
        for x in lst:
            ext = x.get('externalIds') or {}
            add(key_of(norm_doi(ext.get('DOI')), ext.get('PubMed', ''), x.get('title')),
                {'title': x.get('title') or '', 'authors': ', '.join(au_.get('name', '') for au_ in (x.get('authors') or [])), 'year': str(x.get('year') or ''),
                 'doi': norm_doi(ext.get('DOI')), 'pmid': ext.get('PubMed', ''), 'abstract': x.get('abstract') or ''}, fwd_o, 'forward', 'semanticscholar')
        L['forward_semanticscholar'] = len(lst)
        # ── 向前：OpenAlex ──
        if oa and oa.get('id'):
            wid = oa['id'].rsplit('/', 1)[-1]
            lst = paged(F, 'https://api.openalex.org/works?filter=cites:%s&per-page=200&cursor={cursor}&select=title,doi,publication_year,authorships,ids,abstract_inverted_index' % wid, lambda d: d.get('results', []), a.max_forward)
            for x in lst:
                inv = x.get('abstract_inverted_index') or {}
                pos = {p: wd for wd, ps in inv.items() for p in ps}
                add(key_of(norm_doi(x.get('doi')), '', x.get('title')),
                    {'title': x.get('title') or '', 'doi': norm_doi(x.get('doi')), 'year': str(x.get('publication_year') or ''),
                     'authors': ', '.join(au_.get('author', {}).get('display_name', '') for au_ in (x.get('authorships') or [])),
                     'abstract': ' '.join(pos[i] for i in sorted(pos))}, fwd_o, 'forward', 'openalex')
            L['forward_openalex'] = len(lst)
        log['seeds'].append(L)
        print('%s：向后 Crossref %d / OpenAlex %d（找回 %d，未找回 %d）；向前 EuropePMC %d / S2 %d / OpenAlex %d' % (
            lab, L['backward_crossref'], L['backward_openalex'], L['resolved'], L['unresolved'], L['forward_europepmc'], L['forward_semanticscholar'], L['forward_openalex']))

    # ── 补摘要：没有摘要的记录没法做标题摘要筛选 ──
    if not a.no_enrich:
        need = [e for e in cand.values() if not e['abstract'] and (e['doi'] or e['pmid'])]
        got = {'europepmc': 0, 'openalex': 0}
        for e in need:
            if e['pmid'] or e['doi']:
                q = ('EXT_ID:%s AND SRC:MED' % e['pmid']) if e['pmid'] else ('DOI:"%s"' % e['doi'])
                d = F.get('https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=%s&resultType=core&format=json&pageSize=1' % urllib.parse.quote(q))
                res = (((d or {}).get('resultList', {}) or {}).get('result') or [{}])[0]
                if res.get('abstractText'):
                    e['abstract'] = re.sub(r'<[^>]+>', '', res['abstractText']); got['europepmc'] += 1
                    if not e['pmid'] and res.get('pmid'): e['pmid'] = res['pmid']
                    continue
            if e['doi']:
                d = F.get('https://api.openalex.org/works/doi:%s?select=abstract_inverted_index' % urllib.parse.quote(e['doi']))
                inv = (d or {}).get('abstract_inverted_index') or {}
                pos = {p_: wd for wd, ps in inv.items() for p_ in ps}
                if pos:
                    e['abstract'] = ' '.join(pos[i] for i in sorted(pos)); got['openalex'] += 1
        log['abstract_enrichment'] = {'needed': len(need), 'from_europepmc': got['europepmc'], 'from_openalex': got['openalex'], 'still_missing': len(need) - got['europepmc'] - got['openalex']}
        print('补摘要：%d 条缺摘要，Europe PMC 补上 %d 条、OpenAlex 补上 %d 条，仍缺 %d 条' % (len(need), got['europepmc'], got['openalex'], len(need) - got['europepmc'] - got['openalex']))

    rows = []
    for k, e in cand.items():
        if norm_doi(e['doi']) in seed_dois:            # 种子自己（被别的种子引用）不进复核台
            log['dropped_seed_records'].append(e['title'][:80])
            continue
        rows.append({'title': e['title'], 'authors': e['authors'], 'journal': e['journal'], 'year': e['year'], 'doi': e['doi'], 'pmid': e['pmid'],
                     'abstract': e['abstract'], 'db': '引文追踪', 'raw_citation': e['raw_citation'], '_sources': ';'.join(e['sources']),
                     'track_dir': 'both' if len(e['directions']) > 1 else e['directions'][0], 'origin': '；'.join(e['origins'])})
    rows.sort(key=lambda r: (r['track_dir'] != 'backward', r['year']))
    with open(os.path.join(a.out_dir, 'records.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        wr = csv.DictWriter(f, fieldnames=COLS, extrasaction='ignore'); wr.writeheader(); wr.writerows(rows)
    log['errors'] = F.errors
    log['totals'] = {'records': len(rows), 'with_abstract': sum(1 for r in rows if r['abstract'].strip()), 'backward_only': sum(1 for r in rows if r['track_dir'] == 'backward'),
                     'forward_only': sum(1 for r in rows if r['track_dir'] == 'forward'), 'both': sum(1 for r in rows if r['track_dir'] == 'both'),
                     'no_title': sum(1 for r in rows if not r['title'].strip()), 'no_doi': sum(1 for r in rows if not r['doi'])}
    json.dump(log, open(os.path.join(a.out_dir, 'ct_log.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print('合计 %d 条（只向后 %d，只向前 %d，两向 %d）；有摘要 %d 条；没有题名 %d 条、没有 DOI %d 条 → %s' % (
        len(rows), log['totals']['backward_only'], log['totals']['forward_only'], log['totals']['both'], log['totals']['with_abstract'], log['totals']['no_title'], log['totals']['no_doi'], os.path.join(a.out_dir, 'records.csv')))
    if log['totals']['no_title']:
        print('注意：有 %d 条参考文献只有原始引文、没找回题名——建台前必须人工核对（可用 audit_records.py 再查一遍）' % log['totals']['no_title'])
    if F.errors:
        print('有 %d 次接口请求失败（见 ct_log.json 的 errors），对应的来源可能不全' % len(F.errors))


if __name__ == '__main__':
    main()
