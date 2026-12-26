# 同类产品调研（2026-12-26 联网检索）

> 只写查得到的内容；查不到的标"未确认"。星数为检索当天的 GitHub 数据。

## 一、GitHub 上的同类项目

星数为 2026-12-26 的 GitHub 数据；"界面"一栏按各项目 README 的原文核对过。

| 项目 | ★ | 许可证 | 是什么 | 有没有可视化的筛选界面 |
|---|---|---|---|---|
| [asreview/asreview](https://github.com/asreview/asreview) | 1108 | Apache-2.0 | 机器学习"主动学习"辅助筛选，本地可运行 | 有（本机运行的网页界面）；重点是给**单个**筛选人排序省力。本项目重点是**两个人独立判定**、κ 与裁决 |
| [ChaokunHong/MetaScreener](https://github.com/ChaokunHong/MetaScreener) | 1348 | Apache-2.0 | AI 驱动的摘要与 PDF 筛选 | AI 做筛选；本项目 AI 只排序，判定由人做 |
| [fwanderlingh/prismatica](https://github.com/fwanderlingh/prismatica) | 14 | MIT | 开源的 PRISMA 评审平台（网页服务） | **有**：带 PRISMA 计数、审计记录、复核人队列的仪表盘。需要自己部署服务器 |
| [Black-Lights/prisma-review-tool](https://github.com/Black-Lights/prisma-review-tool) | 12 | MIT | 自动化 PRISMA 2020 流程，AI 辅助筛选 | **有**：本机启动后端 + 网页仪表盘，另有命令行和 MCP 两种用法 |
| [nateriera/screening-workbench](https://github.com/nateriera/screening-workbench) | 0 | MIT | 本地优先的筛选工作台（桌面程序） | **有**：导入 CSV、逐条判定、PRISMA 与审计页。和我们最像，但它是需要安装的桌面程序 |
| [AngelChen-HC/systematic-review-skill](https://github.com/AngelChen-HC/systematic-review-skill) | 13 | Apache-2.0 | AI 辅助系统综述与 Meta 分析的 skill，强调独立双筛、算 Cohen's kappa | README 里没看到专门的筛选界面（以表格和文件为主） |
| [prabhakar349/prisma-systematic-review](https://github.com/prabhakar349/prisma-systematic-review) | 1 | MIT | Claude Code 插件，全 PRISMA 流程 | README 里没看到专门的筛选界面（命令行 + 状态记录） |
| [Kishaz/systematic-literature-review](https://github.com/Kishaz/systematic-literature-review) | 1 | MIT | 可复现的 PRISMA 管线（多库检索、去重、人工筛选审计） | 管线思路相近；界面情况未确认 |
| [imbad0202/academic-research-skills](https://github.com/imbad0202/academic-research-skills) | 61825 | 未标注 | Claude Code 学术研究技能合集（含系统综述模式） | 大合集；本 skill 是专注筛选环节的独立工具 |
| [brycewang-stanford/lit-review-agent-tools](https://github.com/brycewang-stanford/lit-review-agent-tools) | 71 | CC0 | 70 多种文献综述 AI 工具的清单 | 可作为继续调研的入口 |

**所以"有可视化界面"并不是我们独有的**：开源的 Prismatica、PRISMA Review Tool、Screening Workbench 都有界面，商业工具本身也都是网页应用。我们的不同在于这几点的组合：

- 复核台是**一个离线的 HTML 文件**——不用装、不用开服务器、不用部署，发给两位复核人各自双击打开就行，记录不出本机；
- 两个人的判定各自存在自己的浏览器里，**互相看不见**，导出后由脚本算 κ、列分歧；
- 从检索、注册、去重、引文追踪到官方 PRISMA 流程图是一条链，并且有成套的自动测试；
- 界面在真实的双人筛选里打磨过多轮（键盘操作、防误触、实时保存、备注不丢等细节）。

## 二、市面上的产品

| 产品 | 类型 | 说明 |
|---|---|---|
| Covidence | 订阅制网页服务 | 最常用的商业筛选平台之一，Cochrane 作者曾免费（[对比文章](https://journals.library.ualberta.ca/jchla/index.php/jchla/en/article/view/28214/20998)） |
| Rayyan | 免费增值网页服务 | 以免费、上手快著称的筛选专用工具（同上；[2026 对比](https://casrai.org/compare/covidence-vs-rayyan-vs-distillersr)） |
| DistillerSR | 订阅制网页服务 | 面向受监管行业的证据合成平台（[对比](https://healthydata.science/top-3-evidence-synthesis-platforms-for-healthcare-and-life-sciences)） |
| EPPI-Reviewer | 订阅制网页服务 | 功能全的证据合成软件（[综述比较](https://pmc.ncbi.nlm.nih.gov/articles/PMC12947929)） |
| ASReview | 开源软件 | 见上表 |
| Elicit / Consensus | AI 文献助手 | 偏检索与问答，是否支持规范的双人筛选：未确认 |
| Research Rabbit / Connected Papers / Litmaps | 引文可视化 | 可辅助引文追踪；是否输出可筛的记录表：未确认 |
| Claude Science（Anthropic） | AI 科研工作台 | 官方的科研 agent 工作台（[介绍](https://www.anthropic.com/news/claude-science-ai-workbench)）；是否含双人筛选流程：未确认 |

## 三、我们的位置（事实陈述）

- 离线、单文件、免费、数据不出本机；
- 判定由人做，AI 初判只排序；
- 双人独立 → κ → 分歧裁决 → 全文筛选 → 官方 PRISMA 2020 流程图，一条链打通；
- 复核台经过多轮真实双人使用打磨，有成套自动测试，并用真实数据做过隔离重建验证；
- 可被任意能读 `SKILL.md` 的 agent 驱动。

## 四、来源
- 检索式：`best systematic review screening tools Covidence Rayyan DistillerSR ASReview comparison`；`github open source systematic review abstract screening dual reviewer kappa PRISMA workbench offline`；`AI agent literature screening workbench Claude Code skill systematic review PRISMA 2020`
- GitHub API：仓库元数据（星数、许可证、描述）
- 综述比较：Silva 等 2026（PMC12947929）；Couban 等 2016（JCHLA/JABSC）；[Systematic Review Toolbox](https://hslib.jabsom.hawaii.edu/systematicreview/softwarecomparison)
- 其他对比文：[ResearchGold](https://researchgold.org/blog/best-systematic-review-software-tools)、[Study Screener](https://study-screener.com/blog/best-screening-tools-systematic-reviews)、[ScribeLab](https://www.scribelabwriter.com/blog/rayyan-vs-covidence-choosing-the-right-tool-for-your-systematic-review)、[ResearchCrave](https://researchcrave.com/blog/systematic-review-software)
- agent 工作流：[research-memex Claude Code SLR workflow](https://research-memex.org/docs/case-studies/systematic-reviews/claude-code-slr-workflow)
