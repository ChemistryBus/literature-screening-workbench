#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""双人端到端测试（tests/e2e_full_generic.mjs）的独立核对

不信任工作台自己显示的数字：用 Python 直接读【真实导出的 CSV】，按事先写好的判定方案（plan.json）
独立重算 κ / Po / Pe / 分歧清单，再与页面显示值、以及 scripts/merge_generic.py 的输出三方比对。

用法: python3 -I tests/xcheck_generic.py <run 目录> --merge scripts/merge_generic.py
编号前缀、池内编号、复核人姓名、拆分点都取自 run 目录里 plan.json 的 meta。
"""
import argparse, csv, json, os, re, shutil, subprocess, sys
from collections import Counter

DEC = ('纳入', '待定', '排除')
TS = '2023-11-14T22:13:20.000Z'          # e2e 脚本给每条判定写入的固定时间
PREFIX = ''
REMOVED = set()
ALL_IDS = []          # 池内编号（按序）；全部由 plan.json 的 meta 给出
CODES = []
A_ = B_ = ''
SPLIT = 0
REC = None          # 台内记录的题录字段（e2e 写出的 records.json）
res = []


def check(name, cond, detail=None):
    res.append((name, bool(cond)))
    d = '' if detail is None else '：' + (detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False))
    print(('  ✓ ' if cond else '  ✗ ') + name + d)


def read_csv(path):
    rows = list(csv.reader(open(path, encoding='utf-8-sig', newline='')))
    hdr = rows[0]
    return hdr, [dict(zip(hdr, r)) for r in rows[1:] if any(x.strip() for x in r)]


def kappa(pairs):
    n = len(pairs)
    ra, rb, agree = Counter(), Counter(), 0
    for a, b in pairs:
        ra[a] += 1
        rb[b] += 1
        agree += a == b
    po = agree / n
    pe = sum(ra[c] * rb[c] for c in DEC) / n ** 2
    return dict(n=n, agree=agree, po=po, pe=pe, k=(po - pe) / (1 - pe))


def disagg(w, z):
    """方案层面的分歧：返回 {序号: 'major' | 'code'}。"""
    out = {}
    for k in w:
        if w[k]['d'] != z[k]['d']:
            out[k] = 'major'
        elif w[k]['d'] == '排除' and w[k]['c'] != z[k]['c']:
            out[k] = 'code'
    return out


def shown_po_pe(box):
    return float(re.search(r'Po = ([\d.]+)', box).group(1)), float(re.search(r'Pe = ([\d.]+)', box).group(1))


def close(a, b):
    return abs(a - b) < 0.00051           # 页面显示 3 位小数


def expect_export(tag, path, plan, who, n):
    hdr, rows = read_csv(path)
    check('%s：表头' % tag, hdr == ['序号', 'my_decision', 'my_code', 'my_reason', 'reviewer', 'judged_at', 'title', 'authors', 'journal', 'doi', 'pmid'], hdr)
    if REC:
        bad_meta = [r['序号'] for r in rows if r['序号'] in REC and (r['authors'], r['journal'], r['doi'], r['pmid'], r['title'])
                    != (REC[r['序号']]['authors'], REC[r['序号']]['journal'], REC[r['序号']]['doi'], REC[r['序号']]['pmid'], REC[r['序号']]['title'])]
        check('%s：作者 / 期刊 / DOI / PMID / 标题与复核台里的记录逐格一致' % tag, not bad_meta and all(r['序号'] in REC for r in rows), bad_meta[:5])
    else:
        check('%s：authors/journal 列已带出' % tag, sum(1 for r in rows if r['authors'].strip()) >= len(rows) * 0.95 and sum(1 for r in rows if r['journal'].strip()) >= len(rows) * 0.95,
              (sum(1 for r in rows if r['authors'].strip()), sum(1 for r in rows if r['journal'].strip()), len(rows)))
    check('%s：%d 行，序号与池内编号一致且顺序正确' % (tag, n), [r['序号'] for r in rows] == ALL_IDS[:n],
          (len(rows), rows[0]['序号'] if rows else None))
    bad = [r['序号'] for r in rows
           if (r['my_decision'], r['my_code'], r['my_reason'], r['reviewer'], r['judged_at'])
           != (plan[r['序号']]['d'], plan[r['序号']]['c'], plan[r['序号']]['r'], who, TS)]
    check('%s：判定 / 代码 / 备注 / 复核人 / 判定时间 逐格与方案一致' % tag, not bad, bad[:5])
    reasons = [r['my_reason'] for r in rows]
    check('%s：备注里的换行与引号原样保留' % tag, any('\n' in x and '"' in x for x in reasons))
    check('%s：备注里的逗号与引号原样保留' % tag, any(',' in x and '"' in x for x in reasons))
    check('%s：标题列不为空' % tag, all(r['title'].strip() for r in rows))
    return rows


def expect_r3(tag, path, exp, me, pe, me_plan, pe_plan):
    hdr, rows = read_csv(path)
    check('%s：表头' % tag, hdr == ['序号', 'title', 'source_db', 'year', 'R1', '分歧类型', 'me_name', 'me_decision', 'me_code',
                                    'me_reason', 'peer_name', 'peer_decision', 'peer_code', 'peer_reason', 'authors', 'journal', 'doi', 'pmid'], hdr)
    check('%s：%d 条，与方案推出的分歧集合完全相同、按序号排序' % (tag, len(exp)),
          [r['序号'] for r in rows] == sorted(exp), (len(rows), sorted(exp)[:3], [r['序号'] for r in rows[:3]]))
    bad = [r['序号'] for r in rows if r['序号'] in exp and (
        (r['分歧类型'], r['me_name'], r['me_decision'], r['me_code'], r['me_reason'], r['peer_name'], r['peer_decision'], r['peer_code'], r['peer_reason'])
        != (exp[r['序号']], me, me_plan[r['序号']]['d'], me_plan[r['序号']]['c'], me_plan[r['序号']]['r'],
            pe, pe_plan[r['序号']]['d'], pe_plan[r['序号']]['c'], pe_plan[r['序号']]['r']))]
    check('%s：每条的分歧类型与双方判定 / 代码 / 备注逐格正确' % tag, not bad, bad[:5])
    fields = [x for r in rows for x in (r['me_reason'], r['peer_reason'])]
    check('%s：换行、逗号、引号在分歧清单里原样保留' % tag,
          any('\n' in x and '"' in x for x in fields) and any(',' in x and '"' in x for x in fields))
    check('%s：source_db / year / R1 / title 均已带出' % tag, all(r['source_db'] and r['year'] and r['title'].strip() for r in rows))
    return rows


def run_merge(merge_py, a, b, out, boots=2000):
    p = subprocess.run([sys.executable, merge_py, a, b, '--out', out, '--bootstrap', str(boots), '--prefix', PREFIX, '--codes', ','.join(CODES)], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('run_dir')
    ap.add_argument('--merge', required=True, help='合并脚本路径，如 scripts/merge_generic.py')
    a = ap.parse_args()
    run = a.run_dir
    e = json.load(open(os.path.join(run, 'e2e_summary.json'), encoding='utf-8'))
    plan = json.load(open(os.path.join(run, 'plan.json'), encoding='utf-8'))
    # 编号前缀、池内编号、复核人、拆分点都来自 plan.json 的 meta（e2e_full_generic.mjs 写入）
    global PREFIX, ALL_IDS, REMOVED, CODES, A_, B_, SPLIT, TS
    meta = plan.get('meta') or {}
    for k in ('prefix', 'total', 'reviewers', 'codes'):
        if not meta.get(k):
            sys.exit('plan.json 缺 meta.%s：请用 tests/e2e_full_generic.mjs 生成运行目录' % k)
    PREFIX = meta['prefix']
    A_, B_ = meta['reviewers'][0], meta['reviewers'][1]
    CODES = meta['codes']
    SPLIT = meta.get('split') or 0
    TS = meta.get('ts', TS)
    REMOVED = set(meta.get('removed_ids', []))
    total = int(meta['total'])
    ALL_IDS = ['%s%03d' % (PREFIX, i) for i in range(1, total + 1) if '%s%03d' % (PREFIX, i) not in REMOVED]
    global REC
    _rp = os.path.join(run, 'records.json')
    if os.path.exists(_rp):
        REC = {r['no']: r for r in json.load(open(_rp, encoding='utf-8'))}
    W, Z = plan['W'], plan['Z']
    ids = sorted(W)

    print('\n[1] 导出文件内容 = 判定方案（导出是否忠实）')
    w_rows = expect_export(A_ + ' 导出', e['W_sent'], W, A_, len(ALL_IDS))
    zp_rows = expect_export(B_ + ' 导出（未判完）', e['Z_sent1'], Z, B_, SPLIT)
    z_rows = expect_export(B_ + ' 导出（完整）', e['Z_sent2'], Z, B_, len(ALL_IDS))

    print('\n[2] κ / Po / Pe / 分歧条数：方案推算 vs 从 CSV 重算 vs 页面显示')
    for tag, zrows, cmp, limit in (('未判完（前 %d 条）' % SPLIT, zp_rows, e['cmp_partial'], SPLIT), ('完整（%d 条）' % len(ALL_IDS), z_rows, e['cmp_full'], len(ALL_IDS))):
        wk, zk = dict(W), {k: v for k, v in Z.items()}
        zj = {r['序号'] for r in zrows}
        exp_pairs = [(W[k]['d'], Z[k]['d']) for k in ids if k in zj]
        exp_dis = disagg({k: W[k] for k in zj}, {k: Z[k] for k in zj})
        csv_pairs = [(dict((x['序号'], x['my_decision']) for x in w_rows)[k], dict((x['序号'], x['my_decision']) for x in zrows)[k]) for k in sorted(zj)]
        k_plan, k_csv = kappa(exp_pairs), kappa(csv_pairs)
        s_po, s_pe = shown_po_pe(cmp['box'])
        check('%s：从 CSV 重算的 κ = 方案推算的 κ' % tag, close(k_plan['k'], k_csv['k']), (round(k_plan['k'], 4), round(k_csv['k'], 4)))
        check('%s：页面 κ = 重算值' % tag, cmp['k'] == '%.3f' % k_csv['k'], (cmp['k'], '%.3f' % k_csv['k']))
        check('%s：页面 Po / Pe = 重算值' % tag, close(s_po, k_csv['po']) and close(s_pe, k_csv['pe']),
              ((s_po, s_pe), (round(k_csv['po'], 3), round(k_csv['pe'], 3))))
        cnt = Counter(exp_dis.values())
        check('%s：主决策 / 代码 / 仅一方已判 条数正确' % tag,
              (cmp['major'], cmp['diffcode']) == (cnt['major'], cnt['code']) and len(ALL_IDS) - limit == len(ids) - len(zj)
              and cmp['sum'].endswith('仅一方已判 %d 条。' % (len(ids) - len(zj))),
              (cmp['major'], cmp['diffcode'], cmp['sum']))
        if limit == len(ALL_IDS):
            st = {r[0]: r for r in cmp['stats']}
            wc, zc = Counter(r['my_decision'] for r in w_rows), Counter(r['my_decision'] for r in z_rows)
            check('%s：页面分布表 = CSV 实际分布' % tag, all((st[c][1], st[c][2]) == (str(wc[c]), str(zc[c])) for c in DEC)
                  and st['双方一致'][1].startswith('%d 条' % k_csv['agree']), {c: (st[c][1], st[c][2]) for c in DEC})

    print('\n[3] R3 分歧清单（工作台导出）')
    exp = disagg(W, Z)
    r3w = expect_r3(A_ + ' 导出的 R3 清单', e['r3_W_sent'], exp, A_, B_, W, Z)
    r3z = expect_r3(B_ + ' 导出的 R3 清单', e['r3_Z_sent'], exp, B_, A_, Z, W)
    check('两份 R3 清单是同一批记录、同一种分歧类型', [(r['序号'], r['分歧类型']) for r in r3w] == [(r['序号'], r['分歧类型']) for r in r3z])

    print('\n[4] 合并脚本（独立程序）对同一批真实 CSV 的结果')
    if not os.path.exists(a.merge):
        check('找到合并脚本', False, a.merge)
    else:
        out = os.path.join(run, 'merge_full')
        code, txt = run_merge(a.merge, e['W_sent'], e['Z_sent2'], out)
        check('完整：运行成功', code == 0, txt[-400:] if code else '')
        if code == 0:
            sj = [f for f in os.listdir(out) if f.endswith('.json')][0]
            s = json.load(open(os.path.join(out, sj), encoding='utf-8'))
            check('完整：κ / Po / Pe 与页面一致', e['cmp_full']['k'] == '%.3f' % s['agreement']['kappa']
                  and close(s['agreement']['po'], shown_po_pe(e['cmp_full']['box'])[0]) and close(s['agreement']['pe'], shown_po_pe(e['cmp_full']['box'])[1]),
                  (s['agreement']['kappa'], s['agreement']['ci95']))
            check('完整：分歧条数与页面一致', (s['disagreement']['major'], s['disagreement']['code']) == (e['cmp_full']['major'], e['cmp_full']['diffcode']), s['disagreement'])
            hdr, rows = read_csv(s['outputs']['r3'])
            by_id = {r['序号']: r for r in rows}
            kind = {'分歧·主决策': 'major', '分歧·排除代码': 'code'}
            # 两边排序不同（merge_r2 主决策在前；工作台按序号），按序号对齐后比较
            same_set = set(by_id) == {r['序号'] for r in r3w} and all(kind.get(by_id[r['序号']]['R2_status']) == r['分歧类型'] for r in r3w)
            check('完整：R3 清单与工作台导出的是同一批记录、同一种类型', same_set, (len(rows), len(r3w)))
            check('完整：R3 清单逐条的双方判定 / 代码 / 备注一致', same_set and all(
                (by_id[r['序号']][A_ + '_decision'], by_id[r['序号']][A_ + '_code'], by_id[r['序号']][A_ + '_reason'],
                 by_id[r['序号']][B_ + '_decision'], by_id[r['序号']][B_ + '_code'], by_id[r['序号']][B_ + '_reason'])
                == (r['me_decision'], r['me_code'], r['me_reason'], r['peer_decision'], r['peer_code'], r['peer_reason']) for r in r3w))
            check('完整：95% CI 有上下界且夹住点估计', s['agreement']['ci95'] and s['agreement']['ci95'][0] < s['agreement']['kappa'] < s['agreement']['ci95'][1], s['agreement']['ci95'])
            print('     ' + [l for l in txt.splitlines() if 'κ' in l][0])
        out = os.path.join(run, 'merge_partial')
        code, txt = run_merge(a.merge, e['W_sent'], e['Z_sent1'], out)
        check('未判完：运行成功', code == 0, txt[-400:] if code else '')
        if code == 0:
            sj = [f for f in os.listdir(out) if f.endswith('.json')][0]
            s = json.load(open(os.path.join(out, sj), encoding='utf-8'))
            check('未判完：κ 与页面一致，"仅'" +B_+"'已判"= 0、"仅'" +A_+"'已判"= %d' % (len(ALL_IDS) - SPLIT),
                  e['cmp_partial']['k'] == '%.3f' % s['agreement']['kappa'] and s['only_A'] == len(ALL_IDS) - SPLIT and s['only_B'] == 0 and s['both_judged'] == SPLIT,
                  (s['agreement']['kappa'], s['only_A'], s['only_B'], s['both_judged']))

        print('  —— 校验拦截（应拒绝并退出码 2、不产出文件）')
        neg = os.path.join(run, 'merge_negative')
        os.makedirs(neg, exist_ok=True)
        raw = open(e['Z_sent2'], encoding='utf-8-sig').read()
        hdr = raw.split('\n')[0]
        body = [r for r in csv.reader(raw.splitlines(True))][1:]
        BAD = next(c for c in ('E9', 'X0', 'Z9', 'Q0') if c not in CODES)   # 一个本台没有的排除码
        HB = '"' + B_ + '"'   # 负向用例里的第二位复核人（名字取自本台配置）
        cases = {
            '同一人两个文件': open(e['W_sent'], encoding='utf-8-sig').read(),
            '判定值非法': hdr + '\n' + ('"%s001","纳入()","","",' + HB + ',"x","t"') % PREFIX + ", '', '', '', ''" + '\n',
            '序号重复': hdr + '\n' + ('"%s001","纳入","","",' + HB + ',"x","t"') % PREFIX + ", '', '', '', ''" + '\n' + ('"%s001","排除","%s","",' + HB + ',"x","t"') % (PREFIX, CODES[0]) + ", '', '', '', ''" + '\n',
            '排除代码非法': hdr + '\n' + ('"%s001","排除","%s","",' + HB + ',"x","t"') % (PREFIX, BAD) + ", '', '', '', ''" + '\n',
            '缺少 my_decision 列': raw.replace('my_decision', 'decision', 1),
        }
        for name, txt_in in cases.items():
            f = os.path.join(neg, name + '.csv')
            open(f, 'w', encoding='utf-8').write(txt_in)
            o = os.path.join(neg, 'out_' + name)
            code, log = run_merge(a.merge, e['W_sent'], f, o, boots=200)
            check('拦截：%s' % name, code == 2 and not (os.path.exists(o) and os.listdir(o)), (code, log.strip().splitlines()[-1][:120] if log.strip() else ''))
        # 警告但不拦截：排除缺代码
            open(f, 'w', encoding='utf-8').write(hdr + '\n' + ('"%s001","排除","","",' + HB + ',"x","t"') % PREFIX + ", '', '', '', ''" + '\n' + ('"%s002","纳入","","",' + HB + ',"x","t"') % PREFIX + ", '', '', '', ''" + '\n')
            open(f, 'w', encoding='utf-8').write(hdr + '\n' + ('"%s001","排除","","",' + HB + ',"x","t"') % PREFIX + ", '', '', '', ''" + '\n' + ('"%s002","纳入","","",' + HB + ',"x","t"') % PREFIX + ", '', '', '', ''" + '\n')
        o = os.path.join(neg, 'out_排除缺代码')
        code, log = run_merge(a.merge, e['W_sent'], f, o, boots=200)
        check('警告：排除缺代码 → 仍合并但给出提示', code == 0 and '未填排除代码' in log, log.strip().splitlines()[:2])

    print('\n[5] 换电脑恢复后再导出')
    if e.get('W2_file'):
        _, w2 = read_csv(e['W2_file'])
        cols = ['序号', 'my_decision', 'my_code', 'my_reason', 'reviewer', 'title']
        check('新电脑再导出：判定 / 代码 / 备注与原文件逐格一致', [{c: r[c] for c in cols} for r in w2] == [{c: r[c] for c in cols} for r in w_rows])
        check('新电脑再导出：判定时间（judged_at）与原文件一致', [r['judged_at'] for r in w2] == [r['judged_at'] for r in w_rows],
              (w2[0]['judged_at'] if w2 else None, w_rows[0]['judged_at']))

    ok = sum(1 for _, v in res if v)
    bad = [n for n, v in res if not v]
    json.dump(dict(passed=ok, total=len(res), failed=bad, checks=[dict(name=n, ok=v) for n, v in res]),
              open(os.path.join(run, 'xcheck_summary.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print('\n合计：%d/%d 项通过' % (ok, len(res)) + ('；未通过：' + '；'.join(bad) if bad else ''))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
