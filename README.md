# literature-screening-workbench

**Version 1.0.0** · [Online demo](https://chemistrybus.github.io/literature-screening-workbench/) · [README in Chinese](README.zh.md)

**An offline, single-file workbench for dual-reviewer literature screening in systematic reviews and meta-analyses — with the whole PRISMA 2020 workflow around it.**

After you have searched the databases, two people must screen every record independently, agree on a kappa, resolve disagreements, read full texts, and draw the PRISMA 2020 flow diagram. This skill gives you a polished workbench for that step and the scripts for everything around it: registration guidance, search strings, deduplication, citation tracking, merging and agreement, full-text screening, and the official flow diagram filled from one numbers file.

**Every judgement is made by a person.** The workbench is a tool. If an AI pre-check is used, it only orders the reading queue and never decides.

![End-to-end workflow](images/workflow-en.png)

**Try it without installing anything:** the [online demo](https://chemistrybus.github.io/literature-screening-workbench/) is a workbench built from 120 fabricated records. Open it in Chrome or Edge, enter the password `demo`, and pick either reviewer. Open it again in a second browser profile to play the other reviewer, then compare the two on the built-in consistency page.

## Why

- PRISMA 2020 asks for **two independent reviewers** and a reported measure of agreement. Doing this by e-mail and spreadsheets loses judgements, mixes up versions, and makes kappa a chore.
- Most established tools are subscription services that run in the browser and hold your records on a server. This workbench is **one HTML file, fully offline**: nothing is uploaded, and each reviewer's judgements live in their own browser until they export a CSV.
- The whole pipeline is driven by a `SKILL.md`, so any AI agent that can read a skill file (ZCode, Claude Code, and similar) can run it end to end — while all decisions stay with the reviewers.

## What it looks like

![Workbench layout](images/workbench-ui-en.png)

*The interface text is currently in Chinese; an English interface is on the roadmap.*

![Dual review and agreement](images/dual-review-en.png)

![PRISMA 2020 flow diagram filled from a numbers file](images/prisma-example.png)

## What is in the box

| Piece | Path | What it does |
|---|---|---|
| Shell template | `shell/workbench_shell_v1.19_clean.html` | The mature single-file workbench with records stripped and topic slots tokenized |
| Build script | `scripts/build_workbench.py` | `config.json` + `records.csv` → your workbench HTML; every replacement must match or it aborts |
| Tests | `tests/` | `smoke_generic.mjs` (20 checks, 24 with citation tracking), `regression_generic.mjs` (interaction regression), `e2e_full_generic.mjs` (two reviewers end to end, 38 checks), `xcheck_generic.py` (independent recomputation, 57 checks); `make_test_config.py` derives every test parameter from your config and records |
| PubMed search | `scripts/search_pubmed.py` | Runs a search string on PubMed and writes the standard record table plus a search log |
| Export conversion | `scripts/convert_exports.py` | Maps each database's export onto the standard record table (`examples/colmap_example.json`) |
| RIS import | `scripts/convert_ris.py` | Reads RIS exports (Web of Science, EndNote, Zotero and many library systems) into the standard record table |
| Deduplication | `scripts/dedup_records.py` | Four layers (DOI, PMID, compact title, title similarity) with a per-removal audit CSV |
| Record audit | `scripts/audit_records.py` | Compares every record with Crossref and lists suspicious titles, years and DOIs |
| Citation tracking | `scripts/fetch_citations.py` | Backward references (Crossref, OpenAlex) and forward citations (Europe PMC, Semantic Scholar, OpenAlex); fills in missing abstracts; archives every raw response |
| Merge and agreement | `scripts/merge_generic.py` | Validates both CSVs, computes Cohen's kappa with a bootstrap CI, writes the merged table and the disagreement list |
| PRISMA filler | `scripts/fill_prisma.py` | Fills the **official PRISMA 2020 Word template** (v1 and v2); every number must reconcile or it aborts |
| Stage guides | `docs/stages/` | Nine short guides, one per stage, written for first-time reviewers |
| Diagrams | `scripts/gen_diagrams.py` | Regenerates every diagram in this README from code |

## Quick start

1. Read `SKILL.md` (the roadmap and the rules), then the stage guide for where you are.
2. Prepare your record table (see `docs/record_format.md` and `examples/records_example.csv`): `title`, `year`, `db` are required; `doi`, `pmid`, `abstract`, `authors`, `journal` are recommended. `scripts/search_pubmed.py` produces it directly for PubMed.
3. Copy `configs/config_example_db.json`, fill in your names, record-ID prefix, storage prefix, password and exclusion codes, and write your topic's guide, design and hint pages (examples in `topics/`).
4. Build and test:

```bash
python3 -I scripts/build_workbench.py --config config.json --records records.csv --out bench.html
python3 -I tests/make_test_config.py --config config.json --records records.csv --out test.json
node tests/smoke_generic.mjs bench.html test.json        # must pass every check
```

5. Send `bench.html` to the two reviewers. Each opens it in Chrome or Edge, enters the password, picks their name, judges every record, and exports a CSV.
6. Merge and adjudicate:

```bash
python3 -I scripts/merge_generic.py A.csv B.csv --out out/ --prefix EXA --codes E1,E2,E3,E4,E6
```

7. For the full-text stage, build a second workbench with full-text exclusion codes (see `docs/stages/08_fulltext.md`) and repeat.
8. Put every count into one `numbers.json` (examples in `examples/prisma_numbers_*.json`) and render the flow diagram:

## How to cite

See `CITATION.cff`. If you use the workbench in a systematic review, state in the methods that all judgements were made by the two human reviewers and that the software only supported the process.

## Disclaimer

This software is provided "as is", without warranty of any kind. It supports the screening workflow; it does not make inclusion decisions and it is not a substitute for methodological judgement. The authors accept no responsibility or liability for any use of the software or for decisions made with it.

## How it is designed

- **Template, not regeneration.** The shell went through many rounds of fixes found in real two-reviewer testing (keyboard handling, focus, live saving, export formats). It is never regenerated by a model; the build script only injects data and topic text, and fails loudly on any mismatch.
- **Record IDs are never renumbered or reused.** Judgements are keyed by ID in the browser, so a rebuilt workbench keeps every existing judgement in place.
- **One storage prefix per workbench.** Browsers treat all `file://` pages as one origin; a colliding prefix would mix reviewers' data.
- **The merge script is the source of truth for kappa.** The number shown inside the workbench is only a cross-check.
- **Every number reconciles.** The PRISMA filler checks each column (identified minus duplicates minus other equals screened, and so on) before it writes anything.

## How it relates to existing tools

Having a visual screening interface is not unique to this project — several open-source tools and the commercial platforms have one. The differences are in how it is delivered and what it guarantees:

- **Covidence, Rayyan, DistillerSR, EPPI-Reviewer** are established subscription or freemium web services with broad feature sets. Records are held on their servers. This project is offline and free, and narrower: it covers screening, agreement, and the flow diagram, not data extraction or risk-of-bias assessment.
- **Open-source web platforms** (`prismatica`, `prisma-review-tool`) offer a dashboard with PRISMA counts and reviewer queues, but you run a server or install the tool. Here the workbench is **one HTML file** with nothing to install or deploy: send it to two reviewers and each opens it in a browser.
- **Desktop apps** (`screening-workbench`) also work locally from a CSV, but must be installed. Nothing here is installed, and each reviewer's judgements stay in their own browser until they export a CSV.
- **ASReview** focuses on active-learning prioritisation for one screener. This project focuses on the two-human protocol and does not use a model to stop screening early.
- **Agent skills and plugins** (`systematic-review-skill`, `prisma-systematic-review`) automate search and AI screening from the command line. This project keeps the polished offline workbench as the place where people decide, and uses the agent only to prepare records, build, test, merge and draw.

A detailed comparison with sources is in `docs/landscape.md` (Chinese).

## Requirements

Chrome or Edge (Safari may not persist local storage for `file://` pages), Node 18 or later for the tests, Python 3 with `lxml` for the PRISMA filler. The test scripts look for Google Chrome at its standard macOS path; on other systems set the `CHROME` environment variable to the browser executable. Citation tracking needs internet access to Crossref, Europe PMC, Semantic Scholar and OpenAlex; any API key stays in a local config file and never in this repository.

## Validation

- Three example workbenches (database records, full-text, citation tracking) pass the smoke test; a 120-record fabricated pool passes the interaction regression, the two-reviewer end-to-end test and the independent recomputation.
- Two finished, real screening workbenches (621 records from database searches and 753 from citation tracking, with gaps in the numbering) were rebuilt in an isolated directory outside this repository: they matched the originals field by field, every suite passed on both, and re-merging the reviewers' real exports reproduced the reported kappa values.
- The live chain was run end to end against real APIs: two PubMed searches (155 records) → deduplication (145) → workbench → all suites; a real citation-tracking run (203 records) → workbench → all suites.
- The PRISMA filler was run on the official v1 and v2 templates, rendered to one page each, and opened in Microsoft Word; four kinds of bad input are rejected without producing a file.

The acceptance procedure is in `docs/acceptance_checklist.md`.

## Status and license

Version 1.0.0 (first public release). Released under the [MIT License](LICENSE).

The repository contains no real review data; all example records are fabricated. Changes between versions are listed in `CHANGELOG.md`.

The PRISMA 2020 flow-diagram template is from Page MJ et al., *BMJ* 2021;372:n71 (CC BY 4.0). The copy in `prisma/` is redistributed unmodified.
