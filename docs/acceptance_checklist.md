# 验收清单（给 AI 助手用：每次改动 skill 后照此跑，全部通过才算交付）

设 `B` = 本仓库目录，`W` = 一个工作目录（放在仓库之外）。测试一律用一次性浏览器配置，不碰任何人自己的 Chrome。

## 0. 准备

```bash
W=/tmp/lsw_run_$(date +%Y%m%d); mkdir -p $W
python3 -I $B/scripts/build_workbench.py --config $B/configs/config_example_db.json --records $B/examples/records_example.csv --out $W/bench.html
python3 -I $B/tests/make_test_config.py --config $B/configs/config_example_db.json --records $B/examples/records_example.csv --out $W/test.json
```

`make_test_config.py` 会从 config 和记录表算出全部测试参数（条数、编号、探针记录、关键词），不需要手填。

## 1. 逐项

| # | 命令 | 期望 |
|---|---|---|
| 1 | 上面的建台命令 | 打印的记录数 = 记录表行数；无"建台中止" |
| 2 | `node $B/tests/smoke_generic.mjs $W/bench.html $W/test.json` | 全部通过，退出码 0（普通复核台 25 项，引文追踪复核台 29 项） |
| 3 | `node $B/tests/regression_generic.mjs $W/bench.html $W/test.json` | 全过、无 ✗，退出码 0。**池子小于 30 条时会提示不适用并退出**（示例池只跑冒烟）。跳过的项里，N17（已移出的编号不在池内）只有生成 test.json 时加了 `--removed-ids 编号1,编号2` 才会跑 |
| 4 | `node $B/tests/e2e_full_generic.mjs $W/bench.html $W/e2e $W/test.json` | `合计：38/38 项通过`（需要 ≥ 30 条记录） |
| 5 | `python3 -I $B/tests/xcheck_generic.py $W/e2e/run_<上一步生成的目录名> --merge $B/scripts/merge_generic.py` | `合计：57/57 项通过` |
| 6 | `node $B/tests/e2e_demo.mjs judge $W/bench.html $W/test.json A $W/d/A.csv`；`… judge $W/bench.html $W/test.json B $W/d/B.csv`；再 `node $B/tests/e2e_demo.mjs compare $W/bench.html $W/test.json $W/d/A.csv $W/d`（三个命令依次跑，A、B 的 CSV 放在同一目录） | 2/2、2/2 与 3/3；打印的 `KAPPA_PAGE=` 是一个数；结束后 `$W/d` 里没有 `drb_e2e_profiles/` |
| 7 | `python3 -I $B/scripts/merge_generic.py $W/d/A.csv $W/d/compare_B_export.csv --out $W/m --prefix <前缀> --codes <码表逗号分隔>` | 脚本算出的 κ = 第 6 步页面显示的 κ |
| 8 | `node $B/tests/shot_generic.mjs $W/bench.html $W/test.json $W/s.png <编号>` | 保存成功、`errors: 0`；**把截图打开看一眼** |
| 9 | 改过流程图脚本：`python3 -I $B/scripts/fill_prisma.py --numbers … --template … --out …` → 用 Microsoft Word 导出 PDF → 转 PNG | 一页；两栏各自算账；把图打开看一眼。**版式以 Word 为准**：LibreOffice 渲染时会把左侧的阶段标签和方框挤在一起，只用它核对数字 |
| 10 | 改过模板或建台脚本：把三种示例都建一遍（`config_example_db` / `_ft` / `_ct`，各配对应的 `examples/records_example*.csv`），各跑冒烟 | 三个都全部通过 |
| 11 | 交付前扫描仓库 | 无口令 / 口令哈希 / 真人姓名 / 真实记录 / PDF / 数据库原始导出；英文 README 没有中文字符 |

第 3–5 项要在一个 ≥ 30 条记录的池子上跑：用一份编造的记录表（几十条，带摘要、译文、DOI/PMID、中文题名、无摘要记录各一些）建台即可。

空号、短题名、缺作者、缺译文的记录都是正常数据，相关规则已经放宽，不要再收紧。

## 2. 最近一次全量验收

2026-12-26：三种示例台冒烟全过；120 条编造池回归、双人全流程、独立重算全过；用一个已完成的真实综述（数据库检索 621 条、引文追踪 753 条）在仓库之外隔离重建，与原件逐字段一致、全部测试通过，两位复核人真实导出的 CSV 重算出的 κ 与原报告一致；另用真实 PubMed 检索和真实引文追踪各建一台，全部测试通过。
