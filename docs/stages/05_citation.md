# 阶段 5：引文追踪（可选项）

## 谁做什么
AI 助手跑脚本、核对题录；研究者确认种子清单。

## 做什么
1. **种子** = 标题摘要筛选后纳入的研究（通常是全文筛选之前先做一轮；纳入清单变了要重跑）。把种子写进一个文本文件：
   ```
   # 标签,DOI,PMID
   Smith 2019,10.xxxx/abcd,12345678
   Jones 2021,10.yyyy/efgh,
   ```
   有 PMID 尽量给；没有的话脚本会按 DOI 自己查。标签可以是研究编号或"作者 年份"，会显示在复核台的「来源」行。
2. **取数**：
   ```bash
   python3 -I scripts/fetch_citations.py --seeds seeds.txt --out-dir ct_run/ --max-forward 1000
   ```
   - 向后（种子列出的参考文献）：Crossref 的参考文献列表 + OpenAlex，取并集。只有原始引文、没有题名的条目会用 Crossref 按整条引文找回来；找不回的题名留空，**必须人工核对后才能建台**。
   - 向前（引用了种子的文章）：Europe PMC、Semantic Scholar、OpenAlex，取并集，各自翻页到上限。
   - **补摘要**：参考文献那一侧的记录通常没有摘要，脚本会依次用 Europe PMC 和 OpenAlex 补。仍缺的保持为空，数量写进日志。
   - 产出 `records.csv`（带 `track_dir` / `origin` 两列）和 `ct_log.json`（检索日期、每个种子各来源的条数）——写方法和填流程图的右栏都用它。每个接口的原始返回都存在 `raw/` 下：**联网抓取的结果不可复现，必须存档**。
3. **核对题录**：`python3 -I scripts/audit_records.py --records ct_run/records.csv --out-dir audit`，处理疑点。
4. **去重**：`dedup_records.py`（种子自己如果出现在结果里，脚本已剔除并记录）。
5. **建台**：config 里 `citation_tracking: true`，用 `configs/config_example_ct.json` 做底子。复核台左栏会多出"追踪方向"筛选，记录页多出「🔗 来源」行。
6. **不做关键词预过滤**：一条被种子引用的文献题名摘要里没有关键词，也应该由复核人来排除，而不是被程序悄悄筛掉。
7. Web of Science、Scopus 的引文索引需要订阅，脚本不查；没查要在局限性里如实说明。只追一轮。

## 实跑记录（验证脚本用）

2026-12-26 用一篇公开论文做种子实测：向后取到 Crossref 86 条、OpenAlex 76 条（只有原始引文的 4 条里找回 2 条）；向前每个来源各取 40 条（测试时的上限）；118 条缺摘要的记录补上 112 条。合并后 203 条，建出的引文追踪复核台通过冒烟（24 项）和回归（75 项）测试。

## 产出
- 引文追踪标准记录表 + `ct_log.json` + 原始返回存档
- 引文追踪复核台
