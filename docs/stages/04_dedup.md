# 阶段 4：合并去重，整理成标准记录表

## 谁做什么
脚本去重；AI 助手核对题名、生成审计；研究者抽查。

## 做什么
1. **转成标准记录表**（字段说明见 `docs/record_format.md`）：PubMed 用 `scripts/search_pubmed.py` 直接生成；其他库用 `scripts/convert_exports.py`。
2. **合并去重**：
   ```bash
   python3 -I scripts/dedup_records.py --in pubmed.csv wos.csv central.csv … --out-dir dedup --priority "PubMed,WoS,CENTRAL,CINAHL,SPORTDiscus,CNKI,万方,维普,Embase"
   ```
   四层规则依次执行：DOI 归一化相同 → PMID 相同 → 标题紧凑化后相同（含跨语言）→ 英文题名相似度 ≥ 0.92。保留优先级按 `--priority` 给的库顺序，后补的库一律让位。输出 `deduplicated_records.csv`（去重后）和 `dedup_audit.csv`（每移除一条留一行）。
3. **核对题名**：
   ```bash
   python3 -I scripts/audit_records.py --records dedup/deduplicated_records.csv --out-dir audit
   ```
   逐条和 Crossref 的登记信息比对，列出题名不一致、年份不一致、查不到的 DOI，并给没有 DOI 的记录列出候选。**"有 DOI"不等于"记录是对的"**，这一步不能省；疑点处理完再建台。
4. **去重后再查一遍**：`dedup_audit.csv` 的行数 = 各库合计 − 去重后条数。可以再用一个更宽的独立规则（比如只按题名）复查一次，确认没有残留重复。
5. **编号**：建台脚本按行序分配编号；此后编号不重排、不回收。重建时带上 `no` 列。

## 产出
- `records.csv`（标准记录表）
- `dedup_audit.csv`（逐条审计）
- `audit_report.md`（题录核对疑点）

## 检查点
- [ ] 去重后条数 = 各库合计 − 审计行数
- [ ] 题录核对的疑点都已处理
- [ ] 抽 10 条对回原始导出
