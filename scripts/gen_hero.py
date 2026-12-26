#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成 README 用的主图（hero）：中英两版，用代码生成 HTML 再由 Chrome 截成 PNG。

  python3 -I scripts/gen_hero.py --shot <演示台截图.png> --out images
  node scripts/svg2png.mjs images/hero-zh.html images/hero-zh.png 1600
  node scripts/svg2png.mjs images/hero-en.html images/hero-en.png 1600

一张图讲清三件事：复核台长什么样（真实截图 + 三处标注）、两个人怎么配合（三步）、它在整个流程里的位置（九个阶段）。
截图必须来自编造数据的演示台（tests/shot_generic.mjs 生成），不能含真实文献。
"""
import argparse, base64, os

TPL = """<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><style>
* {{ box-sizing: border-box; margin: 0; }}
body {{ width: 1600px; height: 1192px; font-family: "Helvetica Neue", Arial, "PingFang SC", "Microsoft YaHei", sans-serif; color: #1a1a1a; background: #fff; }}
.top {{ padding: 34px 48px 18px; }}
.pills {{ margin-top: 14px; white-space: nowrap; }}
h1 {{ font-size: 40px; line-height: 1.2; }}
.tag {{ font-size: 21px; color: #444; margin-top: 8px; }}
.pill {{ font-size: 16px; color: #fff; background: #3f3f3f; border-radius: 999px; padding: 7px 16px; margin-right: 8px; display: inline-block; }}
.shot {{ position: relative; margin: 0 48px; border: 1px solid #c9c9c9; border-radius: 8px; overflow: hidden; height: 722px; background: #f2f2f2; }}
.shot img {{ width: 1440px; display: block; margin: 0 auto; }}
.num {{ position: absolute; width: 40px; height: 40px; border-radius: 50%; background: #1f3a5f; color: #fff; font-size: 22px; font-weight: 700; display: flex; align-items: center; justify-content: center; border: 3px solid #fff; box-shadow: 0 1px 4px rgba(0,0,0,.35); }}
.steps {{ display: flex; gap: 18px; padding: 22px 48px 0; }}
.step {{ flex: 1; background: #f2f2f2; border-radius: 8px; padding: 18px 22px 18px 70px; position: relative; min-height: 118px; }}
.step b {{ font-size: 22px; display: block; margin-bottom: 6px; }}
.step span {{ font-size: 17px; color: #333; line-height: 1.45; display: block; }}
.step .num {{ position: absolute; left: 18px; top: 18px; }}
.arrow {{ align-self: center; font-size: 30px; color: #777; }}
.ribbon {{ display: flex; gap: 6px; padding: 22px 48px 0; }}
.chip {{ flex: 1; text-align: center; font-size: 16px; padding: 9px 2px; border-radius: 6px; background: #e6e6e6; color: #333; }}
.chip.core {{ background: #1f3a5f; color: #fff; font-weight: 700; }}
.cap {{ font-size: 15px; color: #666; padding: 10px 48px 0; }}
</style></head><body>
<div class="top"><h1>{title}</h1><div class="tag">{tag}</div><div class="pills">{pills}</div></div>
<div class="shot"><img src="data:image/png;base64,{img}">
  <div class="num" style="left:{x1}px;top:{y1}px">1</div>
  <div class="num" style="left:{x2}px;top:{y2}px">2</div>
  <div class="num" style="left:{x3}px;top:{y3}px">3</div>
</div>
<div class="steps">
  <div class="step"><div class="num">1</div><b>{s1b}</b><span>{s1}</span></div><div class="arrow">→</div>
  <div class="step"><div class="num">2</div><b>{s2b}</b><span>{s2}</span></div><div class="arrow">→</div>
  <div class="step"><div class="num">3</div><b>{s3b}</b><span>{s3}</span></div>
</div>
<div class="ribbon">{chips}</div>
<div class="cap">{cap}</div>
</body></html>"""

ZH = dict(title='双筛复核工作台', tag='两位复核人各在自己的电脑上筛同一批文献，互不可见；导出后由脚本算一致性。',
          pills='<span class="pill">单个离线 HTML 文件</span><span class="pill">不用安装</span><span class="pill">数据不出本机</span>',
          s1b='两人各自判定', s1='打开同一个复核台文件，逐条读摘要，选纳入 / 待定 / 排除；排除必须选理由。判定即时存在各自的浏览器里。',
          s2b='各自导出 CSV', s2='全部判完后一键导出，文件名带姓名和时间。',
          s3b='合并，算一致性', s3='脚本校验两份文件，算出 Cohen\'s κ，列出分歧，交给两位复核人裁决。',
          stages=['选题', '注册', '检索式', '去重', '引文追踪', '建复核台', '双人筛选', '全文筛选', '流程图'],
          cap='下方九个阶段是 skill 覆盖的完整流程；深色的是复核台本身（判定全部由人做出）。截图为编造的演示数据。')
EN = dict(title='Dual-reviewer screening workbench', tag='Two reviewers screen the same records on their own computers, blind to each other; a script then measures their agreement.',
          pills='<span class="pill">One offline HTML file</span><span class="pill">Nothing to install</span><span class="pill">Data never leaves the machine</span>',
          s1b='Each reviewer judges', s1='Both open the same workbench file, read each abstract and pick Include / Hold / Exclude; an exclusion needs a reason code. Judgements are saved in each browser at once.',
          s2b='Each exports a CSV', s2='One click when done; the file name carries the reviewer and the time.',
          s3b='Merge and measure', s3='A script validates both files, computes Cohen\'s kappa and lists the disagreements for adjudication.',
          stages=['Topic', 'Register', 'Search', 'Dedup', 'Citations', 'Build', 'Dual screening', 'Full text', 'Diagram'],
          cap='The nine stages below are the full workflow covered by the skill; the dark ones are the workbench itself (every judgement is made by a person). The screenshot shows fabricated demo data.')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--shot', required=True, help='演示复核台的截图（1440 宽）')
    ap.add_argument('--out', default='images')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    img = base64.b64encode(open(a.shot, 'rb').read()).decode()
    for lang, d in (('zh', ZH), ('en', EN)):
        chips = ''.join('<div class="chip%s">%s</div>' % (' core' if i in (6, 7) else '', s) for i, s in enumerate(d['stages']))
        # 标注位置对应截图里的三栏，落在空白处：左栏（搜索框上）、中间题录区（信息矩阵右侧）、右侧判定面板（右上角）；截图 1440 宽，在 1600 宽的框里居中
        html = TPL.format(lang='zh-CN' if lang == 'zh' else 'en', img=img, chips=chips,
                          x1=252, y1=404, x2=1058, y2=168, x3=1500, y3=92, **d)
        open(os.path.join(a.out, 'hero-%s.html' % lang), 'w', encoding='utf-8').write(html)
    print('已生成 images/hero-zh.html 与 hero-en.html；用 scripts/svg2png.mjs 渲染成 PNG；页面 1600×1192）')


if __name__ == '__main__':
    main()
