# literature-screening-workbench

**版本 1.0.0** · [在线演示](https://chemistrybus.github.io/literature-screening-workbench/)（英文首页）

**一个离线、单文件的"双人文献筛选工作台"，用于系统综述和 Meta 分析；并配齐 PRISMA 2020 的整套流程工具。**

文献检索做完以后，需要两个人独立筛选每一条记录、算出一致性（kappa）、处理分歧、读全文、画 PRISMA 2020 流程图。这个 skill 给你一个打磨好的复核台来完成这一步，再给你前后各环节的脚本：注册辅导、检索式、去重、引文追踪、合并与一致性、全文筛选、官方流程图填数。

**判定全部由人做出，复核台只是工具。** AI 初判（如果用）只用来排阅读顺序，不做决定。

![全流程](images/workflow-zh.png)

**不用装任何东西就能试**：[在线演示](https://chemistrybus.github.io/literature-screening-workbench/) 是用 120 条编造记录建出来的复核台。用 Chrome 或 Edge 打开，口令是 `demo`，选任意一位复核人。再换一个浏览器配置打开一次扮演另一位复核人，然后在台内的「一致性复核」页对比两个人。

## 为什么做它

- PRISMA 2020 要求**两位复核人独立筛选**并报告一致性。用邮件和表格来回传，判定容易丢、版本容易混，算 kappa 也很麻烦。
- 成熟的商业工具多是网页服务，记录要上传到它们的服务器。这个复核台是**一个 HTML 文件，完全离线**：什么都不上传，每个人的判定存在自己的浏览器里，导出 CSV 才离开本机。
- 整套流程由 `SKILL.md` 驱动，任何能读 skill 文件的 AI 助手（ZCode、Claude Code 等）都能照着跑完——而所有决定都在人手里。

## 长什么样

![复核台界面示意](images/workbench-ui-zh.png)

![双人判定与一致性](images/dual-review-zh.png)

![由数字文件填出的 PRISMA 2020 流程图](images/prisma-example.png)

## 里面有什么

| 部件 | 位置 | 作用 |
|---|---|---|
| 壳子模板 | `shell/workbench_shell_v1.19_clean.html` | 成熟的单文件复核台，记录清空、题目位留空 |
| 建台脚本 | `scripts/build_workbench.py` | config + 记录表 → 你的复核台；每处替换必须对得上，否则中止 |
| 测试 | `tests/` | 冒烟（普通 20 项、引文追踪 24 项）、交互回归、双人全流程 38 项、独立重算 57 项；`make_test_config.py` 从你的 config 和记录表算出全部测试参数 |
| PubMed 检索 | `scripts/search_pubmed.py` | 在 PubMed 执行检索式，直接生成标准记录表和检索记录 |
| 导出转换 | `scripts/convert_exports.py` | 把各库的导出对到标准记录表（映射示例见 `examples/colmap_example.json`） |
| RIS 导入 | `scripts/convert_ris.py` | 读 RIS 格式的导出文件（Web of Science、EndNote、Zotero 等都能导出 RIS），转成标准记录表 |
| 去重 | `scripts/dedup_records.py` | 四层规则（DOI、PMID、紧凑标题、题名相似度），每移除一条留审计 |
| 题录核对 | `scripts/audit_records.py` | 逐条和 Crossref 比对，列出可疑的题名、年份、DOI |
| 引文追踪 | `scripts/fetch_citations.py` | 向后查参考文献（Crossref、OpenAlex），向前查引用（Europe PMC、Semantic Scholar、OpenAlex）；补摘要；原始返回全部存档 |
| 合并与一致性 | `scripts/merge_generic.py` | 校验两份 CSV，算 Cohen's kappa 和置信区间，出合并表与分歧清单 |
| 流程图填数 | `scripts/fill_prisma.py` | 在**官方 PRISMA 2020 Word 模板**（v1、v2）里填数，数字对不上就中止 |
| 分阶段说明 | `docs/stages/` | 九个阶段各一份，写给第一次做综述的人 |
| 示意图 | `scripts/gen_diagrams.py` | 用代码重新生成本页所有示意图 |

## 怎么用

1. 先读 `SKILL.md`（路线图和红线），再看你所处阶段的分册。
2. 把记录整理成标准表（见 `docs/record_format.md` 和 `examples/records_example.csv`）：`title`、`year`、`db` 必填，`doi`、`pmid`、`abstract`、`authors`、`journal` 建议。PubMed 可以用 `scripts/search_pubmed.py` 直接生成。
3. 复制 `configs/config_example_db.json`，填上台名、编号前缀、存储前缀、口令、排除码；写本题目三份文案（示例在 `topics/`）。
4. 建台并测试：

```bash
python3 -I scripts/build_workbench.py --config config.json --records records.csv --out bench.html
python3 -I tests/make_test_config.py --config config.json --records records.csv --out test.json
node tests/smoke_generic.mjs bench.html test.json        # 应全部通过
```

5. 把 `bench.html` 发给两位复核人。各自在 Chrome 或 Edge 里打开，输口令、选姓名、逐条判定、导出 CSV。
6. 合并与裁决：

```bash
python3 -I scripts/merge_generic.py 甲.csv 乙.csv --out out/ --prefix EXA --codes E1,E2,E3,E4,E6
```

7. 全文阶段：换成全文排除码再建一个台（见 `docs/stages/08_fulltext.md`），同样流程。
8. 所有数字写进一个 `numbers.json`（示例见 `examples/prisma_numbers_*.json`），出流程图：

## 怎么用

1. 先读 `SKILL.md`（路线图和红线），再看你所处阶段的分册。
2. 把记录整理成标准表（见 `examples/records_example.csv` 和 `docs/record_format.md`）：`title`、`year`、`db` 必填，`doi`、`pmid`、`abstract`、`authors`、`journal` 建议。
3. 复制 `configs/config_example_db.json`，填上台名、编号前缀、存储前缀、口令、排除码；写本题目三份文案（示例在 `topics/`）。
4. 建台并测试：

```bash
python3 -I scripts/build_workbench.py --config config.json --records records.csv --out bench.html
node tests/smoke_generic.mjs bench.html smoke.json      # 应 19/19 通过
```

5. 把 `bench.html` 发给两位复核人。各自在 Chrome 或 Edge 里打开，输口令、选姓名、逐条判定、导出 CSV。
6. 合并与裁决：

```bash
python3 -I scripts/merge_generic.py A.csv B.csv --out out/ --prefix EXA --codes E1,E2,E3,E4,E6
```

7. 全文阶段：换成全文排除码再建一个台（见 `docs/stages/08_fulltext.md`），同样流程。
8. 所有数字写进一个 `numbers.json`，出流程图：

```bash
# 只检索了数据库：
python3 -I scripts/fill_prisma.py --numbers numbers.json --template prisma/PRISMA_2020_flow_diagram_new_SRs_v1.docx --out flow.docx
# 数据库加引文追踪等其他方法：
python3 -I scripts/fill_prisma.py --numbers numbers.json --template prisma/PRISMA_2020_flow_diagram_new_SRs_v2.docx --out flow.docx
```

## 如何引用

引用信息见 `CITATION.cff`。在系统综述里使用本工具时，请在方法部分写明：纳入排除判定全部由两位复核人做出，本软件只起辅助作用。

## 免责声明

本软件按"现状"提供，不作任何担保。它只是辅助筛选流程，不做纳入排除决定，也不能代替方法学判断。作者不对使用本软件或据此做出的决定承担任何责任。

## 设计上的几条原则

- **用模板，不重新生成。** 壳子经过多轮真实双人测试打磨（键盘、焦点、实时保存、导出格式），模型不重写它，建台脚本只注入数据和题目文案，对不上就中止。
- **编号不重排、不回收。** 判定按编号存在浏览器里，重建后台里已有的判定不会错位。
- **每台一个存储前缀。** 浏览器把所有本地文件当同一来源，前缀撞了会串数据。
- **论文里的 kappa 以合并脚本为准**，复核台里显示的只作交叉核对。
- **每个数字都要对得上账**，流程图填数脚本先核账再出图。

## 和现有工具的关系

"有可视化的筛选界面"并不是我们独有的——几个开源工具和商业平台都有。区别在于交付方式和它能保证什么：

- **Covidence、Rayyan、DistillerSR、EPPI-Reviewer**：成熟的付费或免费增值网页服务，功能更全，记录存在它们的服务器上。本项目离线、免费、范围更窄：只管筛选、一致性和流程图，不做数据提取和偏倚风险评价。
- **开源网页平台**（`prismatica`、`prisma-review-tool`）：有带 PRISMA 计数和复核人队列的仪表盘，但需要自己运行服务或安装。这里的复核台是**一个 HTML 文件**，不用装、不用部署，发给两位复核人各自用浏览器打开就行。
- **桌面程序**（`screening-workbench`）：同样在本地读 CSV 工作，但需要安装。本项目什么都不用装，每个人的判定存在自己的浏览器里，导出 CSV 才离开本机。
- **ASReview**（开源）：重点是机器学习排序、给单个筛选人省力。本项目重点是两个人的流程，不用模型提前停止筛选。
- **各类 agent skill 和插件**（`systematic-review-skill`、`prisma-systematic-review`）：在命令行里自动检索和 AI 筛选。本项目把打磨好的离线复核台留给人做决定，agent 只做建台、测试、合并、出图。

带来源的详细对比见 `docs/landscape.md`。

## 运行环境

Chrome 或 Edge（Safari 对本地文件可能不让存数据）、Node 18 以上（跑测试）、Python 3 + `lxml`（填流程图）。测试脚本默认在 macOS 的标准位置找 Google Chrome；其他系统请把环境变量 `CHROME` 设成浏览器的可执行文件路径。引文追踪需要联网访问 Crossref、Europe PMC、Semantic Scholar、OpenAlex；API 密钥只放本机配置文件，不进仓库。

## 验证情况

- 三种示例复核台（数据库检索、全文、引文追踪）冒烟全过；120 条编造池通过交互回归、双人全流程和独立重算。
- 一个已经完成的真实综述（数据库检索 621 条、引文追踪 753 条，编号有空号）在仓库之外隔离重建：与原件逐字段一致，两台的全部测试通过，用两位复核人真实导出的 CSV 重算的 kappa 与原报告一致。
- 用真实接口跑通了整条链路：PubMed 两条检索式（155 条）→ 去重（145 条）→ 建台 → 全部测试；真实引文追踪（203 条）→ 建台 → 全部测试。
- 流程图填数在官方 v1、v2 模板上各跑一份，渲染为一页，在 Microsoft Word 里能正常打开；四类错误输入都被拦下，不产出文件。

验收步骤见 `docs/acceptance_checklist.md`。

## 状态与许可

版本 1.0.0（首次公开）。许可证：[MIT](LICENSE)。仓库不含任何真实综述数据，示例记录全部编造。各版本的改动见 `CHANGELOG.md`。

PRISMA 2020 流程图模板来自 Page MJ 等，*BMJ* 2021;372:n71（CC BY 4.0），`prisma/` 里的副本未做改动。
