# 阶段 6：建标题摘要复核台

## 谁做什么
AI 助手按本阶段建台并跑测试；研究者确认本题目三份文案后才能把复核台发给复核人。

## 做什么
1. **写本题目三份文案**（研究者确认后才用；示例在 `topics/`）：
   - 判定指引页（`guide_html`）：按顺序自问的几步，每步写明"不符 → 哪个排除码"；
   - 研究设计页（`design_html`）：注册方案的 P / I / C / O、注册号、检索过程；
   - 纳入提示卡（`hint_html`）：三五行速记。
2. **填 config.json**（以 `configs/config_example_db.json` 为底子；每项的含义见 `docs/topics_to_replace.md`）：台名、题目、注册号、编号前缀、**存储前缀（每台必须不同）**、版本号、口令、排除码、复核人名单、来源库映射。带真实口令的 config 不要提交到任何仓库。
3. **建台**：
   ```bash
   python3 -I scripts/build_workbench.py --config config.json --records records.csv --out 复核台.html
   ```
   先核对输出打印的**记录条数、编号范围、两个队列的条数**，和记录表对得上再往下。任何一处替换对不上，脚本会中止、不产出文件。
4. **生成测试参数并测试**：
   ```bash
   python3 -I tests/make_test_config.py --config config.json --records records.csv --out test.json
   node tests/smoke_generic.mjs 复核台.html test.json          # 普通 25 项，引文追踪 29 项，全过才交付
   ```
   记录池 ≥ 30 条时再跑交互回归和双人全流程（命令见 `docs/acceptance_checklist.md`）。
5. **交付前自查**：截图打开看一眼版式；逐条内容检查——题名真实、摘要覆盖、译文完整（按内容验，不要数缓存条数）。
6. 把复核台文件发给两位复核人，**口令另行单独发**。建议用 Chrome 或 Edge 打开。

## 红线
- 不让模型重新生成复核台的 HTML；壳子模板 `shell/` 只由建台脚本注入数据。要改壳子的行为 = 改模板 → 跑全套测试 → 更新 `docs/topics_to_replace.md`。
- 编号一旦发给了复核人就不再改；重建时记录表带 `no` 列。
- 每台的存储前缀必须不同，否则两台的判定会串。

## 产出
- `复核台.html`（单文件、离线）
- 测试全过的输出
