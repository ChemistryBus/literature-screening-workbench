---
name: literature-screening-workbench
description: Build and run the full PRISMA 2020 dual-reviewer workflow for a systematic review / meta-analysis — from topic idea, PROSPERO registration and search strings, through PubMed search, record dedup and citation tracking, to an offline single-file dual-screening workbench (title/abstract AND full-text stages), merged Cohen's κ, and the official PRISMA 2020 flow diagram. Use when the user has (or is preparing) a record pool for a new SR/MA topic and needs two humans to independently screen it.
---

# literature-screening-workbench：系统综述双人筛选全流程

给 AI 助手看。完整工作流分九个阶段，每个阶段一份分册（`docs/stages/`）；这里只放路线图、红线和命令。假定用户是第一次做系统综述：每一步都要告诉用户"谁做、给什么文件、跑什么命令"，不要只给概念。

## 何时用
- 用户拿到（或正在准备）文献记录池，要做 PRISMA 2020 的双人标题 / 摘要筛选或全文筛选。
- 用户要注册 PROSPERO、写检索式、去重、跑引文追踪、画 PRISMA 流程图——从对应分册入手，但先通读本文件。

## 红线（先读再动手）
1. **不重新生成复核台的 HTML。** 壳子是打磨过的模板（`shell/`），只能由 `scripts/build_workbench.py` 注入数据。建台脚本对模板做两类事：填入你的数据和文案，以及一组**写死的固定修正**（都要求恰好命中一次，对不上就中止；清单见 `docs/topics_to_replace.md` 的「建台脚本的固定修正」）。不要手改 HTML。要改壳子的行为 = 在建台脚本里加一处修正 → 跑全套测试 → 更新那份清单。
2. **判定全部由人做出。** AI 初判（如果有）只用来排阅读顺序，不是筛选结论，没有任何记录因为 AI 初判被排除。
3. **编号一旦发给复核人就不再改**：不重排、不回收（判定按编号存在浏览器里）。重建时记录表带 `no` 列。
4. **每台复核台的存储前缀（`ls_prefix`）必须不同**——浏览器把所有本地文件当同一个来源，前缀撞了会串判定。
5. **口令和密钥**：建台后页面里只有口令的 SHA-256；带明文口令的 config 不进任何仓库；API 密钥只放本机配置文件。
6. **注册方案是判定的唯一依据**：纳入排除标准以注册文本为准；AI 提出的任何操作化规则都要用户逐条确认。流程图用官方 Word 模板填数，不手绘、不写代码另画。
7. **测试输出目录放在仓库之外**；示例和测试数据只用编造的记录；真实综述的记录表、判定导出、全文 PDF 不进仓库。
8. **交付前**：测试全过 + 截图亲眼看过 + 逐条内容自查（"建台成功 + 冒烟通过"不等于内容完整：题名、摘要、译文要按内容核对）。所有测试由你来跑，不要让用户自测。

## 九个阶段

| 阶段 | 分册 | 谁 | 主要工具 |
|---|---|---|---|
| 1 选题与研究问题 | `01_topic.md` | 用户为主，AI 查新 | — |
| 2 注册 PROSPERO | `02_register.md` | 用户逐栏确认 | `topics/prospero_worksheet.md` |
| 3 检索式与逐库检索 | `03_searchstrings.md` | AI 拆词改写，用户在订阅库里执行 | `scripts/search_pubmed.py`、`convert_exports.py` |
| 4 去重 → 标准记录表 | `04_dedup.md` | 脚本 + AI 核对 | `dedup_records.py`、`audit_records.py` |
| 5 引文追踪（可选） | `05_citation.md` | AI 跑脚本 | `fetch_citations.py` |
| 6 建标题摘要复核台 | `06_build.md` | AI 建台，用户确认文案 | `build_workbench.py`、`tests/` |
| 7 双人筛选与一致性 | `07_dualscreen.md` | **人判定**，AI 合并 | `merge_generic.py` |
| 8 全文筛选 | `08_fulltext.md` | **人读全文**，AI 合并 | 同上（换成全文排除码） |
| 9 PRISMA 2020 流程图 | `09_prisma.md` | AI 填数出图，用户核对数字 | `fill_prisma.py`、`prisma/` |

## 命令速查

```bash
# 3 检索（PubMed 不需要密钥；--log 记下检索式、命中数和日期）
python3 -I scripts/search_pubmed.py --query '(...)' --retmax 500 --out pubmed.csv --log pubmed_log.json
python3 -I scripts/convert_exports.py --map colmap.json --in 其他库导出.csv --out wos.csv --db-label WoS
python3 -I scripts/convert_ris.py --in wos.ris --out wos.csv --db-label WoS          # RIS 格式（Web of Science、EndNote、Zotero 等）

# 4 去重 + 题录核对
python3 -I scripts/dedup_records.py --in pubmed.csv wos.csv --out-dir dedup --priority "PubMed,WoS,CENTRAL"
python3 -I scripts/audit_records.py --records dedup/deduplicated_records.csv --out-dir audit

# 5 引文追踪（可选）：seeds.txt 每行 标签,DOI,PMID
python3 -I scripts/fetch_citations.py --seeds seeds.txt --out-dir ct_run --max-forward 1000

# 6 建台 + 测试（测试参数由 make_test_config.py 从 config 和记录表算出）
python3 -I scripts/build_workbench.py --config config.json --records records.csv --out 复核台.html
python3 -I tests/make_test_config.py --config config.json --records records.csv --out test.json
node tests/smoke_generic.mjs 复核台.html test.json                 # 普通 25 项 / 引文追踪 29 项
node tests/regression_generic.mjs 复核台.html test.json           # 交互回归（记录 ≥ 30 条才有意义；想留截图就设 SHOT_DIR=<目录>）
node tests/e2e_full_generic.mjs 复核台.html /tmp/e2e test.json     # 双人全流程 38 项
node tests/e2e_demo.mjs judge 复核台.html test.json A /tmp/d/A.csv   # 双人演示：甲判完并导出
node tests/e2e_demo.mjs judge 复核台.html test.json B /tmp/d/B.csv   # 乙判完并导出（A/B 的 CSV 路径放在同一目录）
node tests/e2e_demo.mjs compare 复核台.html test.json /tmp/d/A.csv /tmp/d   # 乙导入甲的 CSV，页面给出 κ
python3 -I tests/xcheck_generic.py /tmp/e2e/run_<e2e 刚生成的目录名> --merge scripts/merge_generic.py   # 独立重算 57 项
# 每个测试脚本：全过退出码 0，有未通过项或中断退出码 1。输出目录不存在会自动建。项数随记录表变化（无 AI 初判、无译文、无空号时有些项按条件跳过，看「通过/跳过」）。
# 测试脚本的临时浏览器配置写在系统临时目录（可用环境变量 TMPDIR 改到别处）；测试输出目录请指到项目之外

# 7/8 合并（--prefix、--codes 与 config 一致）
python3 -I scripts/merge_generic.py 甲.csv 乙.csv --out out/ --prefix EXA --codes E1,E2,E3,E4,E6

# 9 流程图（只检索数据库用 v1；另有引文追踪等"其他方法"用 v2）
python3 -I scripts/fill_prisma.py --numbers numbers.json --template prisma/PRISMA_2020_flow_diagram_new_SRs_v2.docx --out 流程图.docx
```

改动过 skill 之后，照 `docs/acceptance_checklist.md` 全部跑一遍；推送之前照 `docs/publish_checklist.md` 检查。

## 版本与发布
- 当前版本 1.0.0（见 `CHANGELOG.md`、`CITATION.cff`）。在线演示站在 `gh-pages` 分支，由 `sh scripts/build_pages.sh` 重新生成（数据由 `examples/make_demo_records.py` 编造）。

## 文件在哪
- 标准记录表的字段：`docs/record_format.md`；示例：`examples/records_example*.csv`
- config 每一项的含义：`docs/topics_to_replace.md`；示例：`configs/`
- 判定指引、研究设计、纳入提示卡的示例：`topics/`
- 可替换的经验教训：`docs/experience.md`；同类工具对比：`docs/landscape.md`
- PRISMA 数字文件示例：`examples/prisma_numbers_v1.json`、`examples/prisma_numbers_v2.json`

## 依赖
- Chrome 或 Edge（Safari 对本地文件的 localStorage 不可靠）；Node ≥ 18（测试）；Python 3；`lxml`（填流程图）；LibreOffice（渲染核对，建议装）。
- 联网的部分：PubMed（NCBI 公开接口）、Crossref、Europe PMC、Semantic Scholar、OpenAlex——都不要密钥。OpenAlex 建议把邮箱放在本机 `~/.config/openalex/mailto`。
- `prisma/` 里的两个模板是 PRISMA 官网的原件拷贝（未改动），CC BY 4.0。

## 验证情况（2026-12-26）
- 三种示例复核台（数据库检索、全文、引文追踪）冒烟全过；120 条编造池：回归 86 项、双人全流程 38 项、独立重算 57 项全过。
- 一个已经完成的真实综述（数据库检索 621 条、引文追踪 753 条，有空号）在仓库之外隔离重建：与原件逐字段一致；两台的冒烟、回归（79 / 78 项）、双人全流程（各 38 项）、独立重算（各 57 项）全过；两位复核人真实导出的 CSV 重算出的 κ 与原报告一致。
- 真实检索链路：PubMed 两条检索式（155 条）→ 去重（145 条）→ 建台 → 冒烟 / 双人全流程 / 独立重算全过；真实引文追踪（203 条）→ 建台 → 冒烟 24 项、回归 75 项全过。
- 流程图：官方 v1、v2 模板各填一份编造数字，渲染为一页、两栏各自算账，在 Word 里能正常打开；四种错误输入（算不上账、各库合计不符、模板与数字文件不匹配）都被拦下且不产出文件。
