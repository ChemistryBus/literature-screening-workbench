#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用代码生成 README 用的示意图（SVG），中英两套。风格：灰/黑、横平竖直、无重叠。
用法: python3 -I gen_diagrams.py [--out images]   然后 node svg2png.mjs 或用 Chrome headless 截图。
"""
import os, sys

OUT = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else 'images'
os.makedirs(OUT, exist_ok=True)

FONT = "font-family=\"Helvetica, Arial, 'PingFang SC', 'Microsoft YaHei', sans-serif\""
DARK, LINE, GREY, LIGHT = '#3f3f3f', '#444444', '#8c8c8c', '#f2f2f2'

def svg(w, h, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" {FONT}>'
            f'<rect width="{w}" height="{h}" fill="#ffffff"/>'
            f'<text x="{w/2}" y="38" text-anchor="middle" font-size="24" font-weight="bold" fill="#111">{title}</text>'
            f'<defs><marker id="a" markerWidth="10" markerHeight="10" refX="9" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{LINE}"/></marker></defs>'
            + body + '</svg>')

def box(x, y, w, h, lines, human=False, dashed=False):
    fill = DARK if human else '#ffffff'
    fg = '#ffffff' if human else '#111'
    sub = '#e6e6e6' if human else '#595959'
    dash = ' stroke-dasharray="6 5"' if dashed else ''
    out = f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{DARK}" stroke-width="1.5"{dash}/>'
    n = len(lines)
    for i, (txt, size, bold) in enumerate(lines):
        yy = y + h / 2 + (i - (n - 1) / 2) * (size + 7) + size * 0.35
        color = fg if i == 0 else sub
        fw = ' font-weight="bold"' if bold else ''
        out += f'<text x="{x + w/2}" y="{yy:.0f}" text-anchor="middle" font-size="{size}"{fw} fill="{color}">{txt}</text>'
    return out

def arrow(x1, y1, x2, y2):
    if y1 == y2: return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{LINE}" stroke-width="1.5" marker-end="url(#a)"/>'
    return f'<path d="M{x1},{y1} L{x2},{y1} L{x2},{y2}" fill="none" stroke="{LINE}" stroke-width="1.5" marker-end="url(#a)"/>'

def legend(w, y, human, script):
    return (f'<rect x="40" y="{y}" width="18" height="18" fill="{DARK}"/><text x="66" y="{y+14}" font-size="14" fill="#333">{human}</text>'
            f'<rect x="330" y="{y}" width="18" height="18" fill="#fff" stroke="{DARK}"/><text x="356" y="{y+14}" font-size="14" fill="#333">{script}</text>')

# ---------- 1) workflow ----------
def workflow(lang):
    en = lang == 'en'
    title = 'End-to-end workflow: from topic to the PRISMA 2020 flow diagram' if en else '全流程：从选题到 PRISMA 2020 流程图'
    stages = ([('1 Topic', 'question + PICO', 1), ('2 Register', 'PROSPERO', 1), ('3 Search strings', 'per database', 0), ('4 Deduplicate', 'audit trail', 0), ('5 Citation tracking', 'optional', 0),
               ('6 Build workbench', 'single HTML file', 0), ('7 Dual screening', '2 reviewers, κ, R3', 1), ('8 Full-text screening', '2 reviewers', 1), ('9 PRISMA diagram', 'official template', 0)]
              if en else
              [('1 选题', '研究问题 + PICO', 1), ('2 注册', 'PROSPERO', 1), ('3 检索式', '逐库改写', 0), ('4 去重', '留审计记录', 0), ('5 引文追踪', '可选', 0),
               ('6 建复核台', '单文件 HTML', 0), ('7 双人筛选', '两人独立 + κ + 裁决', 1), ('8 全文筛选', '两人独立', 1), ('9 流程图', '官方模板填数', 0)])
    W, H = 1500, 640
    b = f'<rect x="30" y="70" width="{W-60}" height="470" fill="{LIGHT}"/>'
    bw, bh, gap, x0, y0 = 250, 96, 30, 70, 100
    for i, (t, s, human) in enumerate(stages[:5]):
        x = x0 + i * (bw + gap); b += box(x, y0, bw, bh, [(t, 16, True), (s, 13, False)], human)
        if i: b += arrow(x - gap + 2, y0 + bh/2, x - 4, y0 + bh/2)
    y1 = y0 + bh + 90
    for i, (t, s, human) in enumerate(stages[5:]):
        x = x0 + (i + 1) * (bw + gap); b += box(x, y1, bw, bh, [(t, 15, True), (s, 12, False)], human)
        if i: b += arrow(x - gap + 2, y1 + bh/2, x - 4, y1 + bh/2)
    # row link: stage 5 -> 6
    xa = x0 + 4 * (bw + gap) + bw/2; xb = x0 + 1 * (bw + gap) + bw/2
    b += f'<path d="M{xa},{y0+bh} L{xa},{y0+bh+45} L{xb},{y0+bh+45} L{xb},{y1-4}" fill="none" stroke="{LINE}" stroke-width="1.5" marker-end="url(#a)"/>'
    b += legend(W, 565, 'Done by a person' if en else '人来做、人负责', 'Done by a script' if en else '脚本自动完成')
    return svg(W, H, b, title)

# ---------- 2) UI schematic ----------
def ui(lang):
    en = lang == 'en'
    title = 'The screening workbench (one offline HTML file)' if en else '复核台界面示意（一个离线 HTML 文件）'
    W, H = 1500, 720
    b = f'<rect x="30" y="70" width="{W-60}" height="60" fill="{DARK}"/>'
    b += f'<text x="60" y="107" font-size="17" font-weight="bold" fill="#fff">{"Workbench name · version" if en else "复核台名称 · 版本号"}</text>'
    b += f'<text x="{W-70}" y="107" text-anchor="end" font-size="14" fill="#e6e6e6">{"Reviewer: A · judged 0 / N" if en else "复核人：甲 · 已判 0 / N"}</text>'
    b += f'<rect x="30" y="130" width="330" height="520" fill="{LIGHT}" stroke="{DARK}"/>'
    b += box(50, 150, 290, 60, [('Priority queue' if en else '重点复核', 15, True), ('AI pre-check said: candidate / unsure' if en else 'AI 初判为候选或疑似', 12, False)])
    b += box(50, 220, 290, 60, [('Routine check' if en else '常规核对', 15, True), ('AI pre-check said: exclude (still judged by humans)' if en else 'AI 初判为排除（仍需人工判定）', 12, False)])
    for i in range(5):
        b += f'<rect x="50" y="{300+i*56}" width="290" height="46" fill="#fff" stroke="#cccccc"/><text x="62" y="{329+i*56}" font-size="13" fill="#555">{"record title …" if en else "文献题名 …"}</text>'
    b += f'<rect x="380" y="130" width="680" height="520" fill="#fff" stroke="{DARK}"/>'
    b += f'<text x="400" y="165" font-size="18" font-weight="bold" fill="#111">{"Title of the record" if en else "文献题名"}</text>'
    b += f'<text x="400" y="195" font-size="13" fill="#595959">{"source database · year · authors · journal · links to full text" if en else "来源库 · 年份 · 作者 · 期刊 · 找全文的链接"}</text>'
    b += f'<rect x="400" y="215" width="640" height="250" fill="{LIGHT}"/>'
    for i in range(7):
        b += f'<line x1="415" y1="{240+i*32}" x2="{800 + (i*37)%230}" y2="{240+i*32}" stroke="#bfbfbf" stroke-width="8"/>'
    b += f'<text x="415" y="505" font-size="13" fill="#595959">{"optional Chinese reference translation (machine translation, for reading only)" if en else "可选的中文参考译文（机器翻译，仅供参考）"}</text>'
    b += f'<rect x="1080" y="130" width="390" height="520" fill="#fff" stroke="{DARK}"/>'
    b += f'<text x="1100" y="162" font-size="15" font-weight="bold" fill="#111">{"My decision" if en else "我的判定"}</text>'
    for i, (t, sub) in enumerate([('Include', '1'), ('Hold', '2'), ('Exclude', '3')] if en else [('纳入', '1'), ('待定', '2'), ('排除', '3')]):
        x = 1100 + i * 125
        b += f'<rect x="{x}" y="180" width="110" height="70" fill="#fff" stroke="{DARK}"/><text x="{x+55}" y="210" text-anchor="middle" font-size="14">{t}</text><text x="{x+55}" y="232" text-anchor="middle" font-size="12" fill="#8c8c8c">{sub}</text>'
    b += f'<rect x="1100" y="270" width="360" height="80" fill="#fffdf4" stroke="#c9b458" stroke-dasharray="5 4"/>'
    b += f'<text x="1112" y="295" font-size="13" font-weight="bold" fill="#7a5c00">{"AI pre-check (advice only — never a decision)" if en else "AI 初判（只是建议，不是决定）"}</text>'
    b += f'<text x="1112" y="322" font-size="12" fill="#7a5c00">{"one-line reason + quoted evidence from the abstract" if en else "一句依据 + 摘要原文摘录"}</text>'
    b += f'<rect x="1100" y="370" width="360" height="60" fill="#fff" stroke="{DARK}"/><text x="1112" y="395" font-size="13" fill="#111">{"Exclusion reason (required when excluding)" if en else "排除理由（选排除时必选）"}</text><text x="1112" y="416" font-size="12" fill="#8c8c8c">{"E1 population · E2 intervention · E3 design …" if en else "E1 人群 · E2 干预 · E3 设计 …"}</text>'
    b += f'<rect x="1100" y="450" width="360" height="70" fill="#fff" stroke="{DARK}"/><text x="1112" y="480" font-size="13" fill="#111">{"Note (free text)" if en else "备注（自由填写）"}</text>'
    b += f'<rect x="1100" y="545" width="360" height="60" fill="{DARK}"/><text x="1280" y="582" text-anchor="middle" font-size="15" font-weight="bold" fill="#fff">{"Save and go to next (Enter)" if en else "保存并下一条（回车）"}</text>'
    note = ("Every judgement is saved in the reviewer's own browser at once. A Compare page imports the other reviewer's CSV and shows kappa and disagreements." if en
            else "每次判定立即保存在复核人自己的浏览器里。另有「一致性复核」页：导入对方的 CSV，算 κ、列分歧。")
    b += f'<text x="30" y="690" font-size="13" fill="#595959">{note}</text>'
    return svg(W, H, b, title)

# ---------- 3) agreement flow ----------
def agree(lang):
    en = lang == 'en'
    title = 'Two independent reviewers → agreement (Cohen\'s κ) → adjudication' if en else '两人独立判定 → 一致性（Cohen\'s κ）→ 分歧裁决'
    W, H = 1500, 520
    b = f'<rect x="30" y="70" width="{W-60}" height="380" fill="{LIGHT}"/>'
    b += box(70, 110, 300, 110, [('Reviewer A — own computer' if en else '复核人甲 — 自己的电脑', 16, True), ('judges every record, never sees B' if en else '逐条判定，不看乙的结果', 13, False)], True)
    b += box(70, 300, 300, 110, [('Reviewer B — own computer' if en else '复核人乙 — 自己的电脑', 16, True), ('judges every record, never sees A' if en else '逐条判定，不看甲的结果', 13, False)], True)
    b += box(450, 110, 260, 110, [('Export CSV A' if en else '导出 CSV（甲）', 16, True), ('name + date + time in the file name' if en else '文件名带姓名、日期、时间', 12, False)])
    b += box(450, 300, 260, 110, [('Export CSV B' if en else '导出 CSV（乙）', 16, True)])
    b += box(790, 205, 280, 110, [('Merge script' if en else '合并脚本', 16, True), ('validates both files, computes κ, Po, PABAK' if en else '校验两份文件，算 κ、Po、PABAK', 12, False)])
    b += box(1140, 110, 300, 110, [('Merged table + agreement JSON' if en else '合并表 + 一致性结果', 16, True), ('records that agree + κ (the number reported in the paper)' if en else '一致的记录 + κ（论文里报告的数字）', 12, False)])
    b += box(1140, 300, 300, 110, [('Disagreement list → adjudication' if en else '分歧清单 → 裁决（R3）', 16, True), ('decided by people; original exports never edited' if en else '由人裁决；原始导出永不改动', 12, False)], True, dashed=True)
    b += arrow(370, 165, 446, 165) + arrow(370, 355, 446, 355)
    b += f'<path d="M710,165 L750,165 L750,235 L786,235" fill="none" stroke="{LINE}" stroke-width="1.5" marker-end="url(#a)"/>'
    b += f'<path d="M710,355 L750,355 L750,285 L786,285" fill="none" stroke="{LINE}" stroke-width="1.5" marker-end="url(#a)"/>'
    b += f'<path d="M1070,260 L1100,260 L1100,165 L1136,165" fill="none" stroke="{LINE}" stroke-width="1.5" marker-end="url(#a)"/>'
    b += f'<path d="M1100,165 L1100,355 L1136,355" fill="none" stroke="{LINE}" stroke-width="1.5" marker-end="url(#a)"/>'
    b += f'<text x="30" y="495" font-size="13" fill="#595959">{"The κ shown inside the workbench is only a cross-check; the merge script is the source of truth." if en else "复核台里显示的 κ 只作交叉核对，论文数字以合并脚本为准。"}</text>'
    return svg(W, H, b, title)

for lang in ('en', 'zh'):
    for name, fn in (('workflow', workflow), ('workbench-ui', ui), ('dual-review', agree)):
        open(os.path.join(OUT, f'{name}-{lang}.svg'), 'w', encoding='utf-8').write(fn(lang))
print('written to', OUT)
