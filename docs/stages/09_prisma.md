# 阶段 9：PRISMA 2020 流程图

## 谁做什么
研究者把各环节的数字确认一遍；AI 助手填数、出图、渲染核对。

## 怎么选模板
| 情况 | 模板 |
|---|---|
| 只检索了数据库（和注册库） | `prisma/PRISMA_2020_flow_diagram_new_SRs_v1.docx` |
| 另外用了引文追踪、网站、组织等"其他方法" | `prisma/PRISMA_2020_flow_diagram_new_SRs_v2.docx` |

两个都是 PRISMA 官网的原文拷贝（未改动），按 CC BY 4.0 分发；出处：Page MJ 等，BMJ 2021;372:n71。

## 做什么
1. 所有数字写进**一个** `numbers.json`（唯一来源；字段说明见 `scripts/fill_prisma.py` 文件头，示例见 `examples/prisma_numbers_v1.json` 和 `examples/prisma_numbers_v2.json`）。每个数字都要能对回原始文件。
2. 运行：
   ```bash
   python3 -I scripts/fill_prisma.py --numbers numbers.json --template prisma/PRISMA_2020_flow_diagram_new_SRs_v2.docx --out 流程图.docx
   ```
   脚本会先核算再填数，填完再回读核对：
   - 每一栏：识别 − 重复 − 自动化 − 其他 = 筛选；筛选 − 标题摘要排除 = 调取全文；调取全文 − 未获取 = 评估全文
   - 两栏"评估全文 − 全文排除"相加 = 纳入报告数 ≥ 纳入研究数
   - `db_by_source` 各库合计 = 左栏识别数
   - 任何一项对不上、模板与数字文件不匹配、或填完发现还有空位：立即中止，**不产出文件**
3. 右栏（引文追踪等"其他方法"）有两种填法：
   - 这些记录**没有**单独做标题摘要筛选：不写 `screened` / `excluded_ta`，保持官方模板原来的版式（识别 → 调取全文）。
   - 这些记录**做了**标题摘要筛选：填上 `screened` / `excluded_ta`，脚本会把左栏的"去除 / 筛选 / 排除"三个框和箭头复制一份到右栏（PRISMA 2020 条目 16a 要求每个来源都报告这几项）。
4. 不适用的行脚本会按图注删掉：注册库为 0 删 Registers 行；没用自动化工具删"automation tools"一行和 `**` 脚注；网站 / 组织为 0 删对应行。`*` 脚注（各库命中数）在给了 `db_by_source` 时自动写入。
5. 图上不写"进入 Meta 分析 n = …"——PRISMA 2020 没有这个框，这类数字写进结果文字。
6. 渲染核对：LibreOffice 转 PDF → PNG，打开看一遍（一页、两栏各自算账、没有空位）。左侧竖排的阶段标签在 LibreOffice 里会和框重叠，那是渲染器的问题（官方模板本身也这样），以 Word 里的显示为准；交付前在 Word 里打开确认一次。

## 产出
- `流程图.docx`（官方模板填数，可直接投稿）；另存 PDF 留档
