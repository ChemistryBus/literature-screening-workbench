# PROSPERO 注册表草稿

> 先在这里打好草稿，再逐栏誊进 PROSPERO 的在线表单。括号里是提示，提交前删掉。
> 提交必须用英文；左栏中文只是帮你理清思路，右栏才是要填进去的。
> 官方指南：https://www.crd.york.ac.uk/prospero/documents/Guidance%20for%20registering%20human%20studies.pdf

## 提交前先自查

- [ ] 研究有明确的健康相关结局（官方不收录纯"运动表现为结局"的综述；如实写明结局，拿不准先问管理团队）
- [ ] 方案已经完整；数据提取还没开始（最好在筛选开始之前）
- [ ] 在 PROSPERO 里搜过，没有重复的综述
- [ ] 团队每个成员的邮箱都准备好了（所有人都要点确认邮件，记录才会公布）

## 草稿

| 栏目 | 中文思路 | 英文（填进表单） |
|---|---|---|
| 1 Review title | （题目：人群 + 干预 + 对照 + 结局 + 设计） | |
| 3–4 Dates | 开始日期 / 预计完成日期 | |
| 5 Stage | 目前阶段（如实勾选） | |
| 6–10 Contact | 联系人、单位 | |
| 11–14 Team | 团队成员及单位、经费、利益冲突 | |
| 15 Review question | （一句话的研究问题） | |
| 16–17 Searches | （检索哪些库、从哪年到哪年；检索式链接） | |
| 18 Condition or domain | | |
| 19 Participants / population | （年龄段和边界、健康状态、情境） | |
| 20 Intervention(s) / exposure(s) | （是什么、剂量、多长时间；联合干预怎么算） | |
| 21 Comparator(s) / control | （安慰剂、常规照护、自身对照……） | |
| 22 Types of study to be included | | |
| 23 Context | | |
| 24 Main outcome(s) | | |
| 25 Additional outcome(s) | | |
| 26 Data extraction (selection and coding) | （两人独立筛选、分歧处理、一致性；用什么工具筛选） | |
| 27 Risk of bias (quality) assessment | | |
| 28 Strategy for data synthesis | | |
| 29 Analysis of subgroups or subsets | | |
| 30–32 Type of review, language, country | | |
| 33–34 Other registration, published protocol | | |
| 35–37 Dissemination plans, keywords, existing reviews | | |
| 38–40 Status, additional information, final report | | |

## 注册之后：把纳入标准搬进复核台

- [ ] 第 19–22 栏 → `topics/guide_example.html`（按顺序自问的判定指引）和 `config.json` 里的排除码 `codes`
- [ ] 第 15、18–25 栏 → `topics/design_example.html`（研究设计页的 P / I / C / O 速览）
- [ ] `config.json` 的 `registry_id` 填注册号
- [ ] 方案有任何修改：在 PROSPERO 里提交修订，并在论文里报告
