# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [semantic versioning](https://semver.org/).

## [1.0.1] - 2026-12-27

Installation tested on six agent harnesses with fabricated data — ZCode, MiniMax Code, Antigravity, Codex, Claude Code (on a DeepSeek model) and DSH — each in a fresh session from the skill directory alone. The fixes below come from those tests. Skills directories: `~/.zcode/skills/`, `~/.minimax/skills/`, `~/.gemini/config/skills/`, `~/.codex/skills/`, `~/.claude/skills/`, `~/.dsh/skills/`.

### Fixed
- Keyboard shortcuts for exclusion codes now follow the configured code list in order (`q w e r t y u i o p`). The shell mapped them to hard-coded IDs, so on a workbench with its own codes (for example the full-text stage) the keys did nothing.
- The test scripts no longer assume the reviewers are called 复核人甲 / 复核人乙 or that the codes are E1 / E2 / E3: names and codes are read from the test configuration. On a workbench with real names and custom codes the interaction regression failed on three checks.

### Changed
- `tests/e2e_demo.mjs compare` removes its temporary browser profile when it finishes.
- `e2e_demo.mjs` let Chrome download the exported CSVs into the user's Downloads folder; the download is now intercepted (the file text is still captured).
- `e2e_full_generic.mjs` no longer reports a failure when the two exports of the second reviewer fall in different minutes (the file names carry the time to the minute).
- The smoke test picks the exclusion code by its ID; the independent recomputation uses an invalid code that the bench does not define; `make_test_config.py --removed-ids` lets the removed-ID check run.
- `docs/topics_to_replace.md` lists the fixed patches the build script applies to the template, and SKILL.md describes them accurately.
- `e2e_full_generic.mjs` and the interaction regression wait after a reload until the page is ready and the previous reviewer is restored before continuing; under load their fixed waits made persistence checks fail although no data was lost.
- `e2e_full_generic.mjs` always exited with code 0, even when checks failed; it now exits 1. The test scripts create missing output directories.
- SKILL.md mentions `SHOT_DIR` for regression screenshots and that check counts vary with the record table.
- The interaction regression waits for the page to be ready before unlocking after a reload; under load its fixed 1.6 s wait made five persistence checks fail although no data was lost.
- The header's progress text no longer runs under the right-hand buttons when the bench name, a reviewer name and the progress text are all long; the progress block moves to a second line instead (found in the Codex test at 1440 px).
- `e2e_demo.mjs judge` put its temporary browser profile in the current directory instead of next to the CSV it writes.
- The key hints in the footer and the manual are generated from the configured exclusion codes (they used to show five keys even when fewer codes exist).
- The interaction regression labels and the independent recomputation's negative fixtures use the reviewers and codes of the bench under test; the "duplicate ID" case is now rejected for being a duplicate.
- Documentation: smoke test counts (24, 28 with citation tracking), the output directory placeholder, and a note on what a record table without an `r1` column looks like on the workbench.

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
