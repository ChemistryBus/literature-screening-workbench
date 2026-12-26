# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [semantic versioning](https://semver.org/).

## [1.0.0] - 2026-12-26

First public release.

### Added
- **Screening workbench**: an offline, single-file HTML workbench for two independent reviewers (title/abstract and full-text stages), with live saving in each reviewer's own browser, exclusion reason codes, reference translations and an optional Chinese reference translation.
- **Build script** (`scripts/build_workbench.py`) that injects records and topic text into the shell template; every replacement must match or the build aborts.
- **Agreement**: `scripts/merge_generic.py` validates both reviewers' CSV exports and computes Cohen's kappa, Po, Pe, PABAK and a bootstrap interval, and writes the disagreement list for adjudication.
- **Search and records**: PubMed search (`scripts/search_pubmed.py`), RIS import (`scripts/convert_ris.py`), column mapping for other exports (`scripts/convert_exports.py`), four-layer deduplication with an audit trail (`scripts/dedup_records.py`), record audit against Crossref (`scripts/audit_records.py`).
- **Citation tracking**: `scripts/fetch_citations.py` collects backward references and forward citations from Crossref, OpenAlex, Europe PMC and Semantic Scholar, fills in missing abstracts and archives every raw response.
- **PRISMA 2020 flow diagram**: `scripts/fill_prisma.py` fills the official Word templates (v1 and v2, unmodified copies are included); every number is reconciled before and read back after filling.
- **Tests**: smoke test, interaction regression, two-reviewer end-to-end test and an independent recomputation; `tests/make_test_config.py` derives all test parameters from the configuration and the record table.
- **Guides**: nine stage guides (topic, PROSPERO registration, search strings, deduplication, citation tracking, building the workbench, dual screening, full-text screening, PRISMA diagram), a registration worksheet, record format, lessons learned, a comparison with existing tools, and the acceptance and pre-publish checklists.
- From-scratch installation test: a fresh agent session, given only the skill directory and a 40-record table without AI pre-check, wrote the topic texts, built the workbench and passed every suite. Three shell problems it reported were fixed before release: a manual key cap that was white on white; a manual sentence saying the AI suggestion was collapsed by default when it is always shown; and, on a workbench without an AI pre-check, each record showing "AI pre-check: pending (suspect)", an R1 tag in the queue, and manual sentences about AI-excluded records and reference translations.
- Chinese README (default), English README and a Chinese README alias, a code-generated overview image, and a bilingual online demo site (`gh-pages` branch).
