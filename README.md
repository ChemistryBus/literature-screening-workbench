<p align="right"><a href="README.en.md"><img src="https://img.shields.io/badge/English-README-2f81f7?style=flat-square" alt="English"></a></p>

<h1 align="center">literature-screening-workbench</h1>

<p align="center"><strong>系统综述的双人文献筛选工作台</strong></p>
<p align="center">两位复核人各在自己的电脑上筛同一批文献，互不可见；导出后由脚本算一致性、列分歧。</p>
<p align="center"><strong>v1.0.1 — Offline Dual-Reviewer Screening Workbench with the PRISMA 2020 Workflow</strong></p>

<p align="center">
  <a href="https://github.com/ChemistryBus/literature-screening-workbench/releases/tag/v1.0.1"><img src="https://img.shields.io/github/v/release/ChemistryBus/literature-screening-workbench?color=blue&cacheSeconds=300" alt="release"></a>
  <a href="https://doi.org/10.5281/zenodo.25679250"><img src="https://zenodo.org/badge/1512557887.svg" alt="DOI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="MIT"></a>
  <img src="https://img.shields.io/badge/python-3.11-blue" alt="Python 3.11">
  <a href="https://chemistrybus.github.io/literature-screening-workbench/"><img src="https://img.shields.io/badge/在线演示-demo-1f3a5f?style=flat-square" alt="在线演示"></a>
</p>

![双筛复核工作台总览](images/hero-zh.png)

## 解决什么问题

PRISMA 2020 要求**两位复核人独立筛选**每一篇文献，并报告两人的一致性。实际做起来有几个常见的坑：

- 用邮件和表格来回传，判定容易丢、版本容易混，最后算 κ 还要另外写代码。
- 常见的商业工具（Covidence、Rayyan 等）是网页服务，**文献记录要上传到别人的服务器**，而且要付费。
- 从选题、注册、检索到画流程图，第一次做综述的人不知道每一步该交给谁、产出什么文件。

`literature-screening-workbench` 把这套流程做成两样东西：

1. 一个**离线的单文件复核台**。它是一个 HTML 文件，发给两位复核人，各自双击打开、逐条判定、导出 CSV，再用脚本合并。
2. 一份 **agent skill**。它把系统综述从选题到流程图的整条流程写成九个阶段的说明，你用的 AI 助手（ZCode、Claude Code、Codex 等）读了就能带着你一步步做：注册指引、检索式、去重、引文追踪、双人筛选、一致性、官方 PRISMA 2020 流程图。

## 适合谁

- **第一次做系统综述或 Meta 分析的研究生和研究者**，尤其是运动科学、医学、营养学这类需要双人筛选的领域。
- **拿不出工具预算的课题组**。它免费，不需要安装软件，也不需要服务器。
- **文献记录不能外传的研究**。判定和记录都留在各自的电脑上，复核台不上传任何数据。
- **用 AI 助手辅助做综述的人**。skill 会替你跑脚本、查资料、核对数字，但纳入排除的决定始终由人来做。

不适合的情况：你想让 AI 替你决定哪些文献纳入，或者你只有一个人筛选。这个工具的前提是两位复核人各自独立判断。

## 三件事它始终不做

- **不替人做纳入排除决定。** AI 初判只用来排阅读顺序；每一条都由复核人自己读、自己判。
- **不上传任何数据。** 复核台是本地文件，判定存在各自的浏览器里。
- **不手绘流程图。** 只在官方 PRISMA 2020 Word 模板里填数，数字对不上就中止。

## 30 秒开始

### 先试一下

[在线演示](https://chemistrybus.github.io/literature-screening-workbench/)是用 120 条编造记录建的复核台。用 Chrome 或 Edge 打开，口令 `demo`，选任意一位复核人。换一个浏览器配置再打开一次可以扮演另一位，然后在台内的「一致性复核」页对比两个人。

### 方式一：让 agent 帮你装

把下面这段直接发给 Claude Code / ZCode / MiniMax / Codex：

```text
请先问我用的是哪个 harness、技能目录在哪里，得到回答后再执行：
git clone https://github.com/ChemistryBus/literature-screening-workbench.git <技能目录>/literature-screening-workbench
不要改动我已有的其他技能；装完后读一遍里面的 SKILL.md，告诉我它能帮我做什么。
```

装好后，在自己的研究项目里对 agent 说"用 literature-screening-workbench 帮我建筛选复核台"即可。想从选题开始走完整流程，就说"用 literature-screening-workbench 带我做系统综述"。

### 方式二：手动安装

```bash
# ZCode
git clone https://github.com/ChemistryBus/literature-screening-workbench.git ~/.zcode/skills/literature-screening-workbench
# Claude Code
git clone https://github.com/ChemistryBus/literature-screening-workbench.git ~/.claude/skills/literature-screening-workbench
```

只想用脚本不想装 skill：克隆到任意目录，按下面的命令跑。

### 建一个复核台

```bash
python3 -I scripts/build_workbench.py --config config.json --records records.csv --out bench.html
python3 -I tests/make_test_config.py --config config.json --records records.csv --out test.json
node tests/smoke_generic.mjs bench.html test.json        # 必须全部通过
python3 -I scripts/merge_generic.py 甲.csv 乙.csv --out out/ --prefix EXA --codes E1,E2,E3,E4,E6
python3 -I scripts/fill_prisma.py --numbers numbers.json --template prisma/PRISMA_2020_flow_diagram_new_SRs_v2.docx --out flow.docx
```

记录表的格式见 [`docs/record_format.md`](docs/record_format.md)，示例在 `examples/`。

## 整个流程：九个阶段，每一步谁做什么

| 阶段 | 你做什么 | skill 给你什么 |
|---|---|---|
| 1 选题 | 定研究方向，判断可行性 | 查新，把想法写成一句 PICO 研究问题 |
| 2 注册 | 在 PROSPERO 上提交 | 注册指引和一张填写工作表，列出必须准备的项 |
| 3 检索 | 用自己的账号在各数据库执行检索并导出 | 按你的 PICO 写出各库语法的检索式；PubMed 是免费接口，可以用脚本直接检索并留日志。需要订阅的数据库（Web of Science、Embase、CENTRAL、CNKI 等）不代检索：你在自己的账号里执行、导出，skill 接住导出文件 |
| 4 去重 | 检查去重结果 | 把各库导出对成标准记录表；四层去重，每移除一条留审计；逐条和 Crossref 核对题录 |
| 5 引文追踪（可选） | 给出几篇种子文献 | 向后查参考文献、向前查引用，补摘要，原始返回全部存档 |
| 6 建复核台 | 准备好记录表和三份题目文案 | 建出一个离线复核台，跑完冒烟测试再交给你 |
| 7 双人筛选 | 两位复核人各自逐条判定，导出 CSV | 合并脚本算 Cohen's κ、列出分歧，交两位复核人裁决 |
| 8 全文筛选 | 读全文，判定，导出 CSV | 建一个全文阶段的复核台，带找全文的链接；同样合并算一致性 |
| 9 流程图 | 把各步的数字写进一个文件 | 在官方 PRISMA 2020 Word 模板里填数；两栏各自算账，对不上就中止 |

每个阶段各有一份写给第一次做综述的人的说明，在 [`docs/stages/`](docs/stages/)。

## 复核台怎么工作

1. **两人各自判定**：左栏是阅读队列，中间是题名、来源和摘要，右栏是判定面板。排除必须选理由代码；判定即时存在各自的浏览器里，刷新、关机不丢。
2. **各自导出 CSV**：文件名带姓名、日期和时间。
3. **合并脚本**：校验两份文件，算 Cohen's κ、Po、Pe、PABAK 和 95% 置信区间，输出逐条合并表和分歧清单。原始导出永不改动。
4. **流程图**：所有数字写进一个 `numbers.json`，脚本填进官方 Word 模板。两栏各自算账，对不上就中止，填完再回读核对一遍。

下面是流程图的示例：用一组编造的数字填入官方 v2 模板（带引文追踪一栏）后的样子。数字是假的，模板是 PRISMA 官网的原件。

![示例：用编造数字填入官方 PRISMA 2020 模板后的流程图](images/prisma-example.png)

## 里面有什么

| 部件 | 位置 | 作用 |
|---|---|---|
| 技能入口 | `SKILL.md` | 给 AI 助手看的路线图、红线和命令速查 |
| 壳子模板 | `shell/workbench_shell_v1.19_clean.html` | 成熟的单文件复核台，记录清空、题目位留空 |
| 建台脚本 | `scripts/build_workbench.py` | config + 记录表 → 你的复核台；每处替换必须对得上，否则中止 |
| PubMed 检索（唯一能直接检索的库） | `scripts/search_pubmed.py` | PubMed 是免费接口，可以用脚本执行检索式，直接生成标准记录表和检索记录 |
| 导出转换 | `scripts/convert_exports.py`、`scripts/convert_ris.py` | 把订阅数据库（Web of Science、Embase、CENTRAL、CNKI、万方、维普等）的导出文件对到标准记录表：RIS 格式有现成转换，其他格式按列名映射 |
| 去重 | `scripts/dedup_records.py` | 四层规则（DOI、PMID、紧凑标题、题名相似度），每移除一条留审计 |
| 题录核对 | `scripts/audit_records.py` | 逐条和 Crossref 比对，列出可疑的题名、年份、DOI |
| 引文追踪 | `scripts/fetch_citations.py` | 向后查参考文献、向前查引用；补摘要；原始返回全部存档 |
| 合并与一致性 | `scripts/merge_generic.py` | 校验两份 CSV，算 Cohen's kappa，出合并表与分歧清单 |
| 流程图填数 | `scripts/fill_prisma.py` | 在**官方 PRISMA 2020 Word 模板**（v1、v2）里填数，数字对不上就中止 |
| 测试 | `tests/` | 冒烟（25 项，引文追踪 29 项）、交互回归、双人全流程 38 项、独立重算 57 项 |
| 分阶段说明 | `docs/stages/` | 九个阶段各一份，写给第一次做综述的人 |

## 设计上的几条原则

- **用模板，不重新生成。** 壳子在真实的双人筛选里打磨过多轮（键盘操作、防误触、实时保存、备注不丢）。模型不重写它，建台脚本只注入数据和题目文案，对不上就中止。
- **编号不重排、不回收。** 判定按编号存在浏览器里，重建后台里已有的判定不会错位。
- **每台一个存储前缀。** 浏览器把所有本地文件当同一个来源，前缀撞了会串数据。
- **论文里的 κ 以合并脚本为准**，复核台里显示的只作交叉核对。
- **每个数字都要对得上账**，流程图填数脚本先核账再出图。

## 和现有工具的关系

"有可视化的筛选界面"并不是我们独有的：开源的 Prismatica、PRISMA Review Tool、Screening Workbench 都有，商业平台本身也都是网页应用。区别在于交付方式和它能保证什么：

- **Covidence、Rayyan、DistillerSR**：付费的网页服务，记录存在它们的服务器上。
- **开源网页平台**（`prismatica`、`prisma-review-tool`）：有仪表盘，但需要自己运行服务。
- **桌面程序**（`screening-workbench`）：同样在本地工作，但需要安装。这里的复核台是**一个 HTML 文件**，什么都不用装；每个人的判定存在自己的浏览器里。
- **ASReview**：用机器学习给单个筛选人排序、可以提前停止。本项目面向两个人的流程，不用模型提前停止筛选。
- **agent skill 和插件**（`systematic-review-skill`、`prisma-systematic-review`）：偏自动检索和 AI 筛选。本项目把判定留给人。

带来源的详细对比见 [`docs/landscape.md`](docs/landscape.md)。

## 支持哪些 harness

<table width="960">
  <colgroup><col width="260"><col width="700"></colgroup>
  <thead><tr><th width="260" align="left">Harness</th><th width="700" align="left">状态</th></tr></thead>
  <tbody>
    <tr><td width="260" align="left">ZCode</td><td width="700" align="left">已实测：新对话里只凭技能目录和一份记录表，从零建台并通过全部测试</td></tr>
    <tr><td width="260" align="left">MiniMax Code</td><td width="700" align="left">已实测（技能目录 <code>~/.minimax/skills/</code>）：新对话里自行安装、建台并通过全部测试</td></tr>
    <tr><td width="260" align="left">Antigravity</td><td width="700" align="left">已实测（技能目录 <code>~/.gemini/config/skills/</code>）：新对话里自行安装，用自定的复核人姓名和排除码建台并通过全部测试</td></tr>
    <tr><td width="260" align="left">Codex</td><td width="700" align="left">已实测（技能目录 <code>~/.codex/skills/</code>）：新对话里自行安装，用自定的复核人姓名和排除码建台并通过全部测试</td></tr>
    <tr><td width="260" align="left">Claude Code</td><td width="700" align="left">已实测（技能目录 <code>~/.claude/skills/</code>，接入的是 DeepSeek 模型）：新对话里自行安装，用自定的复核人姓名、排除码和很长的台名建台并通过全部测试</td></tr>
    <tr><td width="260" align="left">DSH（DeepSeek Harness）</td><td width="700" align="left">已实测（技能目录 <code>~/.dsh/skills/</code>；当时直连 GitHub 超时，改从本机副本克隆）：新对话里用自定的复核人姓名和排除码建台并通过全部测试</td></tr>
  </tbody>
</table>

六个 harness 的测试都是让全新的对话只凭技能目录和一份 40 条的编造记录表，从安装到建台、跑完全部测试。

## 运行环境

- Chrome 或 Edge（Safari 对本地文件可能不让存数据）；测试脚本默认在 macOS 的标准位置找 Chrome，其他系统把环境变量 `CHROME` 设成浏览器路径。
- Python 3.11（实测版本），`lxml`（填流程图用）；Node 18+（跑测试）；Microsoft Word（流程图的版式以它为准）；LibreOffice 可选，只用来核对数字。
- 联网的部分（PubMed、Crossref、Europe PMC、Semantic Scholar、OpenAlex）都不要密钥。OpenAlex 建议把邮箱放在本机 `~/.config/openalex/mailto`。
- 复核台界面目前是中文的。

## 验证情况

- 三种示例复核台（数据库检索、全文、引文追踪）冒烟全过；120 条编造池通过交互回归、双人全流程和独立重算。
- 在六个 agent harness 上做了安装实测（ZCode、MiniMax Code、Antigravity、Codex、Claude Code 接 DeepSeek 模型、DSH）：每个都是新对话里只凭技能目录和一份编造记录表完成安装和建台。
- 一个已完成的真实综述（数据库检索 621 条、引文追踪 753 条，编号有空号）在仓库之外隔离重建：与原件逐字段一致（修正建台脚本后重比，差异 0），全部测试通过，用两位复核人真实导出的 CSV 重算的 κ 与原报告一致。
- 用真实接口跑通了整条链路：PubMed 两条检索式（155 条）→ 去重（145 条）→ 建台 → 全部测试；真实引文追踪（203 条）→ 建台 → 全部测试。
- 流程图填数在官方 v1、v2 模板上各跑一份，渲染为一页，在 Microsoft Word 里能正常打开；四类错误输入都被拦下，不产出文件。

验收步骤见 [`docs/acceptance_checklist.md`](docs/acceptance_checklist.md)。

## 如何引用

引用信息见 [`CITATION.cff`](CITATION.cff)。在系统综述里使用本工具时，请在方法部分写明：纳入排除判定全部由两位复核人做出，本软件只起辅助作用。

## 免责声明

本软件按"现状"提供，不作任何担保。它只是辅助筛选流程，不做纳入排除决定，也不能代替方法学判断。作者不对使用本软件或据此做出的决定承担任何责任。

## 许可

[MIT](LICENSE)。各版本的改动见 [`CHANGELOG.md`](CHANGELOG.md)。`prisma/` 里的两个流程图模板是 PRISMA 官网的原文拷贝（未改动），出自 Page MJ 等，BMJ 2021;372:n71，CC BY 4.0。仓库不含任何真实综述数据，示例记录全部编造。
