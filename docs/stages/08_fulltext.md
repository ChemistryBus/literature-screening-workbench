# 阶段 8：全文筛选

## 谁做什么
两位复核人逐篇读全文并独立判定（人）；AI 助手建台与合并。

## 做什么
1. **确定池子**：从标题摘要的最终结果里取"纳入 + 待定"的记录（待定此时必须逐条定案）。
2. **建全文筛选复核台**：和阶段 6 同一个模板、同一套流程，只是排除码换成全文阶段的码（示例 F1–F5，可按注册方案增删），文案换成全文版（`topics/guide_fulltext_example.html`、`topics/hint_fulltext_example.html`），示例配置 `configs/config_example_ft.json`。记录表可以用 `examples/records_example_fulltext.csv` 的格式。
3. **找全文**：记录页顶部有「DOI 解析」「PubMed」「百度学术」「Scholar」链接。合法渠道拿不到全文的记 F5，并在备注里写明试过哪些渠道；不使用有版权风险的渠道。
4. **两人独立判定**：排除必须给排除码，备注写完整——哪几条标准符合、哪一条不符合。
5. **合并与裁决**：同阶段 7，`--codes F1,F2,F3,F4,F5`。
6. 每篇纳入研究的全文存档，文件名带编号和判定。
7. 把全文阶段的数字填进阶段 9 的 `numbers.json`：`sought`、`not_retrieved`、`assessed`、`excluded_ft`（每条理由和条数）、`included_studies`、`included_reports`。

## 产出
- 全文筛选结果表 + 分歧处理记录
