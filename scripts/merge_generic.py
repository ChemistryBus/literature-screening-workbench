#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""双人复核结果合并：校验 → 一致性检验（Cohen's κ）→ 分歧清单

编号前缀（--prefix）与合法排除码（--codes）必须按复核台 config 指定；标题摘要阶段与全文阶段各跑一次。

独立于复核工作台：直接读两位复核人各自导出的 CSV，自行校验并重算 κ。
工作台"一致性复核"页显示的 κ 仅供现场参考；论文 Methods 报告的数值以本脚本输出为准。

用法:
  python3 -I merge_generic.py <复核人A.csv> <复核人B.csv> --prefix EXA --codes E1,E2,E3,E4,E6 \\
      [--out 输出目录] [--bootstrap 10000] [--seed 20261125]

输出（默认写到 A 文件所在目录）:
  merged_<A>_vs_<B>_<日期>.csv          逐条合并表（R2_status / need_R3 两列标明状态）
  disagreements_<A>_vs_<B>_<日期>.csv   裁决清单（仅分歧条目，附待填的 R3_final_* 列）
  agreement_<A>_vs_<B>_<日期>.json      κ、Po、Pe、PABAK、95% CI、3×3 混淆矩阵、各类条数、输入文件指纹

校验不通过（列缺失、判定值非法、序号重复或无法识别、两人姓名相同等）时不产出任何文件，退出码 2。
"""
import argparse, csv, hashlib, json, os, random, re, sys
from collections import Counter
from datetime import date, datetime

DECISIONS = ('纳入', '待定', '排除')
CODES = ()             # 由 --codes 覆盖（main 里赋值）
REQUIRED = ('序号', 'my_decision', 'my_code', 'my_reason', 'reviewer')
MERGED_COLS = ('序号', 'title', '{A}_decision', '{A}_code', '{A}_reason', '{B}_decision', '{B}_code', '{B}_reason',
               'R2_status', 'need_R3', 'R3_final_decision', 'R3_final_code', 'R3_note')


class ValidationError(Exception):
    pass


PREFIX = ''            # 由 --prefix 覆盖（main 里赋值）

def norm_id(raw):
    """序号归一：兼容 12 / #EXA-12 / exa012 等写法 → 前缀+补零三位；无法识别返回 None。"""
    s = (raw or '').strip().lstrip('#').upper()
    m = re.fullmatch(PREFIX + r'-?(\d+)', s) or re.fullmatch(r'(\d+)', s)
    return '%s%03d' % (PREFIX, int(m.group(1))) if m else None


def id_key(rid):
    return len(rid), rid


def read_r2(path):
    errors, warnings = [], []
    try:
        raw = open(path, 'rb').read()
        text = raw.decode('utf-8-sig')
    except (OSError, UnicodeDecodeError) as e:
        raise ValidationError('%s：无法读取为 UTF-8 文本（%s）' % (path, e))
    rows = list(csv.reader(text.splitlines(True)))
    if not rows or not rows[0]:
        raise ValidationError('%s：文件为空' % path)
    hdr = [h.strip() for h in rows[0]]
    idx = {h: i for i, h in enumerate(hdr)}
    missing = [h for h in REQUIRED if h not in idx]
    if missing:
        raise ValidationError('%s：缺少必要的列 %s（实际表头：%s）' % (path, missing, hdr))
    recs, names, no_code = {}, Counter(), []
    for ln, r in enumerate(rows[1:], start=2):
        if not any(x.strip() for x in r):
            continue
        if len(r) != len(hdr):
            errors.append('第 %d 行：列数 %d 与表头 %d 不符' % (ln, len(r), len(hdr)))
            continue
        rid, dec, code = norm_id(r[idx['序号']]), r[idx['my_decision']].strip(), r[idx['my_code']].strip()
        who = r[idx['reviewer']].strip()
        if rid is None:
            errors.append('第 %d 行：序号无法识别（%r）' % (ln, r[idx['序号']]))
        elif rid in recs:
            errors.append('第 %d 行：序号 %s 重复' % (ln, rid))
        if dec not in DECISIONS:
            errors.append('第 %d 行：判定值 %r 不在 %s 中' % (ln, dec, DECISIONS))
        if dec == '排除':
            if not code:
                no_code.append(rid)
            elif code not in CODES:
                errors.append('第 %d 行：排除代码 %r 不在 %s 中' % (ln, code, CODES))
        elif code:
            warnings.append('%s：判定为"%s"却带有排除代码 %s' % (rid, dec, code))
        if not who:
            errors.append('第 %d 行：reviewer 为空' % ln)
        else:
            names[who] += 1
        if rid and rid not in recs and dec in DECISIONS:
            recs[rid] = dict(decision=dec, code=code, reason=r[idx['my_reason']],
                             judged_at=r[idx['judged_at']].strip() if 'judged_at' in idx else '',
                             title=r[idx['title']] if 'title' in idx else '')
    if no_code:
        warnings.append('有 %d 条判为"排除"但未填排除代码（如 %s）——请回工作台补齐后重新导出' % (len(no_code), '、'.join(no_code[:5])))
    if len(names) > 1:
        errors.append('同一文件里出现多个复核人姓名：%s' % dict(names))
    if not recs and not errors:
        errors.append('文件中没有判定记录')
    if errors:
        more = '\n  …（共 %d 处）' % len(errors) if len(errors) > 12 else ''
        raise ValidationError('%s：\n  - ' % path + '\n  - '.join(errors[:12]) + more)
    return dict(path=os.path.abspath(path), sha256=hashlib.sha256(raw).hexdigest(),
                name=names.most_common(1)[0][0], recs=recs, warnings=warnings)


# ───────────────────────── 一致性统计
def matrix_of(pairs):
    mat = {a: {b: 0 for b in DECISIONS} for a in DECISIONS}
    for a, b in pairs:
        mat[a][b] += 1
    return mat


def kappa_from_matrix(mat):
    """mat[a][b] = A 判 a 且 B 判 b 的条数。κ = (Po − Pe) / (1 − Pe)，Pe 只累加对角线（各类别边际乘积之和）。"""
    n = sum(sum(row.values()) for row in mat.values())
    if not n:
        return None
    ra = {a: sum(mat[a].values()) for a in DECISIONS}
    rb = {b: sum(mat[a][b] for a in DECISIONS) for b in DECISIONS}
    agree = sum(mat[c][c] for c in DECISIONS)
    po = agree / n
    pe = sum(ra[c] * rb[c] for c in DECISIONS) / (n * n)
    return dict(n=n, agree=agree, po=po, pe=pe, kappa=None if abs(1 - pe) < 1e-12 else (po - pe) / (1 - pe),
                pabak=2 * po - 1, matrix={a: dict(mat[a]) for a in DECISIONS}, marginals_A=ra, marginals_B=rb)


def kappa_label(k):
    """Landis & Koch (1977) 分级，与工作台一致。"""
    if k is None:
        return '未定义（Pe = 1，完全一致）'
    for th, lab in ((0.81, 'almost perfect'), (0.61, 'substantial'), (0.41, 'moderate'), (0.21, 'fair')):
        if k >= th:
            return lab
    return 'poor to slight'


def selftest():
    """已知答案自检：κ = 0 / 1 / −1 / 未定义。每次运行都跑，防止公式被改坏。"""
    k = lambda pairs: kappa_from_matrix(matrix_of(pairs))
    assert k([('纳入', '纳入')] * 5 + [('排除', '排除')] * 5 + [('纳入', '排除')] * 5 + [('排除', '纳入')] * 5)['kappa'] == 0
    assert k([('纳入', '纳入')] * 3 + [('待定', '待定')] * 2)['kappa'] == 1
    assert k([('纳入', '排除')] * 5 + [('排除', '纳入')] * 5)['kappa'] == -1
    assert k([('纳入', '纳入')] * 4)['kappa'] is None          # 单一类别：Pe = 1
    a = k([('纳入', '纳入')] * 40 + [('排除', '排除')] * 40 + [('纳入', '排除')] * 10 + [('待定', '待定')] * 10)
    # 手算：n = 100，Po = 90/100；A 的边际 50/40/10，B 的边际 40/50/10 → Pe = (50·40 + 40·50 + 10·10)/100² = 0.41；κ = 0.49/0.59
    assert abs(a['po'] - 0.9) < 1e-12 and abs(a['pe'] - 0.41) < 1e-12 and abs(a['kappa'] - 0.49 / 0.59) < 1e-12


def bootstrap_ci(pairs, b, seed):
    """百分位 bootstrap：对配对判定有放回重抽样 b 次（标准库实现，约 1 万次 × 600 条需数秒）。"""
    n = len(pairs)
    rng, rand, ks, undefined = random.Random(seed), random.Random(seed).randrange, [], 0
    for _ in range(b):
        mat = {a: {x: 0 for x in DECISIONS} for a in DECISIONS}
        for _ in range(n):
            a, x = pairs[rand(n)]
            mat[a][x] += 1
        k = kappa_from_matrix(mat)['kappa']
        if k is None:
            undefined += 1
        else:
            ks.append(k)
    ks.sort()
    if len(ks) < b * 0.5:
        return None, undefined
    return (ks[int(0.025 * len(ks))], ks[int(0.975 * len(ks)) - 1]), undefined


def merge(A, B):
    rows, pairs = [], []
    for rid in sorted(set(A['recs']) | set(B['recs']), key=id_key):
        a, b = A['recs'].get(rid), B['recs'].get(rid)
        if a and b:
            pairs.append((a['decision'], b['decision']))
            if a['decision'] != b['decision']:
                status, need = '分歧·主决策', 1
            elif a['decision'] == '排除' and a['code'] != b['code']:
                status, need = '分歧·排除代码', 1
            else:
                status, need = '一致·' + a['decision'], 0
        elif a:
            status, need = '仅%s已判' % A['name'], 0
        elif b:
            status, need = '仅%s已判' % B['name'], 0
        else:
            continue
        rows.append((rid, a, b, status, need))
    return rows, pairs


def fmt_side(d):
    return '' if not d else d['decision']


def write_csv(path, cols, rows):
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(cols)
        w.writerows(rows)


def main():
    ap = argparse.ArgumentParser(description='双人复核结果合并与一致性检验')
    ap.add_argument('file_a'); ap.add_argument('file_b')
    ap.add_argument('--out', help='输出目录（默认：A 文件所在目录）')
    ap.add_argument('--bootstrap', type=int, default=10000, help='bootstrap 重抽样次数（默认 10000）')
    ap.add_argument('--seed', type=int, default=20261125, help='bootstrap 随机种子（默认 20261125，保证可复现）')
    ap.add_argument('--prefix', required=True, help='记录编号前缀（与复核台 config 的 id_prefix 一致，如 EXA）')
    ap.add_argument('--codes', required=True, help='合法排除码，逗号分隔（与复核台 config 的 codes 一致，如 E1,E2,E3,E4,E6）')
    a = ap.parse_args()
    globals()['PREFIX'] = a.prefix.strip().upper()
    globals()['CODES'] = tuple(x.strip().upper() for x in a.codes.split(',') if x.strip())

    selftest()
    try:
        if os.path.abspath(a.file_a) == os.path.abspath(a.file_b):
            raise ValidationError('两个参数是同一个文件')
        A, B = read_r2(a.file_a), read_r2(a.file_b)
        if A['name'] == B['name']:
            raise ValidationError('两个文件是同一位复核人（%s）的导出，请提供另一位复核人的 CSV' % A['name'])
    except ValidationError as e:
        print('✗ 校验未通过：\n' + str(e))
        sys.exit(2)

    merged, pairs = merge(A, B)
    st = kappa_from_matrix(matrix_of(pairs))
    only_a = sum(1 for r in merged if r[3] == '仅%s已判' % A['name'])
    only_b = sum(1 for r in merged if r[3] == '仅%s已判' % B['name'])
    n_major = sum(1 for r in merged if r[3] == '分歧·主决策')
    n_code = sum(1 for r in merged if r[3] == '分歧·排除代码')
    consensus = {c: sum(1 for r in merged if r[3] == '一致·' + c) for c in DECISIONS}
    ci, undefined = bootstrap_ci(pairs, a.bootstrap, a.seed) if st else (None, 0)

    tag = '%s_vs_%s_%s' % (A['name'], B['name'], date.today().isoformat())
    out_dir = a.out or os.path.dirname(A['path'])
    os.makedirs(out_dir, exist_ok=True)
    outs = dict(merged=os.path.join(out_dir, 'merged_' + tag + '.csv'),
                r3=os.path.join(out_dir, 'disagreements_' + tag + '.csv'),
                summary=os.path.join(out_dir, 'agreement_' + tag + '.json'))

    def cells(rows):
        return [[rid, (x or y or {}).get('title', ''), fmt_side(x), (x or {}).get('code', ''), (x or {}).get('reason', ''),
                 fmt_side(y), (y or {}).get('code', ''), (y or {}).get('reason', ''), status, need, '', '', '']
                for rid, x, y, status, need in rows]

    cols = [c.format(A=A['name'], B=B['name']) for c in MERGED_COLS]
    write_csv(outs['merged'], cols, cells(merged))
    rank = {'分歧·主决策': 0, '分歧·排除代码': 1}
    write_csv(outs['r3'], cols, cells(sorted((r for r in merged if r[4]), key=lambda r: (rank[r[3]], id_key(r[0])))))

    def side(d):
        return dict(name=d['name'], path=d['path'], sha256=d['sha256'], n_judged=len(d['recs']),
                    by_decision={c: sum(1 for x in d['recs'].values() if x['decision'] == c) for c in DECISIONS},
                    warnings=d['warnings'])
    summary = dict(generated=datetime.now().strftime('%Y-%m-%d %H:%M'), A=side(A), B=side(B),
                   both_judged=len(pairs), only_A=only_a, only_B=only_b,
                   agreement=dict(st or {}, label=kappa_label(st['kappa'] if st else None), ci95=ci,
                                  ci_method='percentile bootstrap, B=%d, seed=%d' % (a.bootstrap, a.seed),
                                  bootstrap_undefined=undefined),
                   consensus=consensus, disagreement=dict(major=n_major, code=n_code, total=n_major + n_code),
                   outputs=outs)
    json.dump(summary, open(outs['summary'], 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

    for d, lab in ((A, 'A'), (B, 'B')):
        bd = side(d)['by_decision']
        print('%s %s：已判 %d 条（纳入 %d / 待定 %d / 排除 %d）' % (lab, d['name'], len(d['recs']), bd['纳入'], bd['待定'], bd['排除']))
        for w in d['warnings']:
            print('   ⚠ ' + w)
    print('共同判定 %d 条；仅 %s 已判 %d 条；仅 %s 已判 %d 条' % (len(pairs), A['name'], only_a, B['name'], only_b))
    if st:
        k = st['kappa']
        ktxt = '未定义' if k is None else '%.3f（%s）' % (k, kappa_label(k))
        ctxt = '未定义' if ci is None else '%.3f–%.3f' % ci
        print("Cohen's κ = %s；95%% CI %s；Po = %.3f；Pe = %.3f；PABAK = %.3f" % (ktxt, ctxt, st['po'], st['pe'], st['pabak']))
        print('混淆矩阵（行 = %s，列 = %s）：' % (A['name'], B['name']))
        print('   %-14s' % '' + ''.join('%-8s' % c for c in DECISIONS))
        for x in DECISIONS:
            print('   %-14s' % x + ''.join('%-10d' % st['matrix'][x][y] for y in DECISIONS))
    print('双方一致：纳入 %d / 待定 %d / 排除 %d' % (consensus['纳入'], consensus['待定'], consensus['排除']))
    print('需 R3 裁决 %d 条：主决策分歧 %d + 排除代码差异 %d' % (n_major + n_code, n_major, n_code))
    print('输出：\n   ' + '\n   '.join(outs[k] for k in ('merged', 'r3', 'summary')))


if __name__ == '__main__':
    main()
