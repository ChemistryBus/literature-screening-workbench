<p align="right"><a href="README.md"><img src="https://img.shields.io/badge/Chinese-README-2f81f7?style=flat-square" alt="Chinese README"></a></p>

<h1 align="center">literature-screening-workbench</h1>

<p align="center"><strong>An offline workbench for dual-reviewer literature screening in systematic reviews</strong></p>
<p align="center">Two reviewers screen the same records on their own computers, blind to each other; a script then measures their agreement and lists the disagreements.</p>
<p align="center"><strong>v1.0.1 — Offline Dual-Reviewer Screening Workbench with the PRISMA 2020 Workflow</strong></p>

<p align="center">
  <a href="https://github.com/ChemistryBus/literature-screening-workbench/releases/tag/v1.0.1"><img src="https://img.shields.io/github/v/release/ChemistryBus/literature-screening-workbench?color=blue&cacheSeconds=300" alt="release"></a>
  <a href="https://doi.org/10.5281/zenodo.25679250"><img src="https://zenodo.org/badge/1512557887.svg" alt="DOI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="MIT"></a>
  <img src="https://img.shields.io/badge/python-3.11-blue" alt="Python 3.11">
  <a href="https://chemistrybus.github.io/literature-screening-workbench/en/"><img src="https://img.shields.io/badge/Live-demo-1f3a5f?style=flat-square" alt="Live demo"></a>
</p>

![Overview of the dual-reviewer screening workbench](images/hero-en.png)

## The problem it solves

PRISMA 2020 asks for **two independent reviewers** on every record and for a reported measure of their agreement. In practice that is where things go wrong:

- Passing judgements around by e-mail and spreadsheet loses decisions, mixes up versions, and leaves you to code the kappa yourself at the end.
- The established tools (Covidence, Rayyan and similar) are web services: **your records sit on somebody else's server**, and they charge for it.
- For a first review, nobody tells you who does which step, from the topic to the flow diagram, or what each step should produce.

`literature-screening-workbench` packages the workflow as two things:

1. An **offline, single-file workbench**. It is one HTML file. Send it to two reviewers; each opens it, judges every record, exports a CSV, and a script merges the two.
2. An **agent skill**. It writes the whole workflow, from the topic to the flow diagram, as nine stage guides that your AI assistant (ZCode, Claude Code, Codex and others) can read and walk you through: registration guidance, search strings, deduplication, citation tracking, dual screening, agreement and the official PRISMA 2020 diagram.

## Who it is for

- **Postgraduate students and researchers doing their first systematic review or meta-analysis**, especially in fields where dual screening is expected, such as sport science, medicine and nutrition.
- **Teams with no budget for tools.** It is free, needs no installed software and no server.
- **Reviews whose records cannot leave the building.** Judgements and records stay on each reviewer's own computer; the workbench uploads nothing.
- **People who use an AI assistant for the mechanics of a review.** The skill runs the scripts, looks things up and checks numbers; the inclusion decisions stay with the reviewers.

It is not for you if you want AI to decide which studies to include, or if you are screening alone. The tool assumes two reviewers judging independently.

## Three things it never does

- **It never makes an inclusion decision for you.** An AI pre-check only orders the reading queue; every record is read and judged by a person.
- **It never uploads anything.** The workbench is a local file, and judgements are stored in each reviewer's browser.
- **It never draws the flow diagram by hand.** It only fills the official PRISMA 2020 Word template, and it aborts unless the numbers reconcile.

## Start in 30 seconds

### Try it first

The [live demo](https://chemistrybus.github.io/literature-screening-workbench/en/) is a workbench built from 120 fabricated records. Open it in Chrome or Edge, enter the password `demo` and pick either reviewer. Open it again in a second browser profile to play the other reviewer, then compare the two on the built-in consistency page.

### Option 1: let your agent install it

Paste this to Claude Code, ZCode, MiniMax or Codex:

```text
First ask me which harness I use and where its skills directory is; only after I answer:
git clone https://github.com/ChemistryBus/literature-screening-workbench.git <skills-directory>/literature-screening-workbench
Do not touch any of my other skills. When done, read the SKILL.md inside and tell me what it can do for me.
```

Then, in your own research project, say "use literature-screening-workbench to build my screening workbench". To start from the topic and go through the whole workflow, say "use literature-screening-workbench to walk me through a systematic review".

### Option 2: install it yourself

```bash
# ZCode
git clone https://github.com/ChemistryBus/literature-screening-workbench.git ~/.zcode/skills/literature-screening-workbench
# Claude Code
git clone https://github.com/ChemistryBus/literature-screening-workbench.git ~/.claude/skills/literature-screening-workbench
```

If you only want the scripts and not the skill: clone the repository anywhere and run the commands below.

### Build a workbench

```bash
python3 -I scripts/build_workbench.py --config config.json --records records.csv --out bench.html
python3 -I tests/make_test_config.py --config config.json --records records.csv --out test.json
node tests/smoke_generic.mjs bench.html test.json        # must pass every check
python3 -I scripts/merge_generic.py A.csv B.csv --out out/ --prefix EXA --codes E1,E2,E3,E4,E6
python3 -I scripts/fill_prisma.py --numbers numbers.json --template prisma/PRISMA_2020_flow_diagram_new_SRs_v2.docx --out flow.docx
```

The record table format is described in [`docs/record_format.md`](docs/record_format.md); examples are in `examples/`.

## The workflow: nine stages, and who does what

| Stage | You do | The skill gives you |
|---|---|---|
| 1 Topic | Choose the direction, judge feasibility | A novelty check, and your idea written as one PICO question |
| 2 Register | Submit on PROSPERO | Registration guidance and a worksheet of what to have ready |
| 3 Search | Run the search in each database under your own account and export | Search strings in each database's syntax, built from your PICO. PubMed is a free API, so a script can search it and keep a log. Subscription databases (Web of Science, Embase, CENTRAL, CNKI and others) are never searched for you: you run and export them under your account, and the skill takes the export files |
| 4 Deduplicate | Check the result | Every export mapped onto one standard record table; four deduplication layers, each removal audited; every record checked against Crossref |
| 5 Citation tracking (optional) | Name a few seed papers | Backward references and forward citations, abstracts filled in, every raw response archived |
| 6 Build the workbench | Prepare the record table and three short topic texts | One offline workbench, smoke-tested before it reaches you |
| 7 Dual screening | Both reviewers judge every record and export a CSV | A merge script that computes Cohen's kappa and lists the disagreements for adjudication |
| 8 Full-text screening | Read the full texts, judge, export a CSV | A workbench for the full-text stage, with links for finding the papers; merged and measured the same way |
| 9 Flow diagram | Put every count into one file | The counts filled into the official PRISMA 2020 Word template; each column reconciles or the script aborts |

Each stage has its own short guide, written for people doing a review for the first time, in [`docs/stages/`](docs/stages/).

## How the workbench works

1. **Each reviewer judges.** Left: the reading queue. Middle: title, sources and abstract. Right: the decision panel. An exclusion needs a reason code. Every judgement is saved in the reviewer's own browser at once and survives a reload or a shutdown.
2. **Each exports a CSV.** The file name carries the reviewer, the date and the time.
3. **A merge script** validates both files, computes Cohen's kappa, Po, Pe, PABAK and a 95% interval, and writes the record-by-record merge and the disagreement list. The original exports are never edited.
4. **The flow diagram.** Every count goes into one `numbers.json`; the script fills the official Word template. Each column must reconcile or the script aborts, and every number is read back after filling.

This is what the diagram looks like: a set of fabricated counts filled into the official v2 template (the one with a citation-tracking column). The numbers are made up; the template is the unmodified original from the PRISMA website.

![Example: the official PRISMA 2020 template filled with fabricated counts](images/prisma-example.png)

## What is in the box

| Piece | Path | What it does |
|---|---|---|
| Skill entry | `SKILL.md` | Roadmap, ground rules and command reference for an AI assistant |
| Shell template | `shell/workbench_shell_v1.19_clean.html` | The mature single-file workbench with records stripped and topic slots tokenized |
| Build script | `scripts/build_workbench.py` | config + records → your workbench; every replacement must match or the build aborts |
| PubMed search (the only database searched directly) | `scripts/search_pubmed.py` | PubMed is a free API, so a script can run the search string and write the standard record table plus a search log |
| Export conversion | `scripts/convert_exports.py`, `scripts/convert_ris.py` | Maps the export files of subscription databases (Web of Science, Embase, CENTRAL, CNKI, Wanfang, VIP and others) onto the standard record table: RIS has a ready converter, other formats use a column map |
| Deduplication | `scripts/dedup_records.py` | Four layers (DOI, PMID, compact title, title similarity) with a per-removal audit |
| Record audit | `scripts/audit_records.py` | Compares every record with Crossref and lists suspicious titles, years and DOIs |
| Citation tracking | `scripts/fetch_citations.py` | Backward references and forward citations; fills in missing abstracts; archives every raw response |
| Merge and agreement | `scripts/merge_generic.py` | Validates both CSVs, computes Cohen's kappa, writes the merged table and the disagreement list |
| PRISMA filler | `scripts/fill_prisma.py` | Fills the **official PRISMA 2020 Word templates** (v1 and v2); aborts unless every number reconciles |
| Tests | `tests/` | Smoke (25 checks, 29 with citation tracking), interaction regression, two-reviewer end-to-end (38), independent recomputation (57) |
| Stage guides | `docs/stages/` | Nine short guides, one per stage, written for first-time reviewers |

## Design rules

- **Template, not regeneration.** The shell was refined over many rounds of real two-reviewer testing (keyboard handling, focus, live saving, notes that never get lost). No model rewrites it; the build script only injects data and topic text and aborts on any mismatch.
- **Record IDs are never renumbered or reused.** Judgements are keyed by ID in the browser, so a rebuilt workbench keeps every existing judgement in place.
- **One storage prefix per workbench.** Browsers treat all local files as one origin; a colliding prefix would mix the reviewers' data.
- **The merge script is the source of truth for kappa.** The number shown inside the workbench is only a cross-check.
- **Every number reconciles.** The PRISMA filler checks each column before it writes anything.

## How it relates to existing tools

Having a visual screening interface is not unique to this project: the open-source Prismatica, PRISMA Review Tool and Screening Workbench all have one, and the commercial platforms are web applications. The differences are in how it is delivered and what it guarantees:

- **Covidence, Rayyan, DistillerSR**: subscription web services; records are held on their servers.
- **Open-source web platforms** (`prismatica`, `prisma-review-tool`): a dashboard, but you run a server yourself.
- **Desktop apps** (`screening-workbench`): local, but must be installed. Here the workbench is **one HTML file** with nothing to install, and each reviewer's judgements stay in their own browser.
- **ASReview**: machine-learning prioritisation for one screener, with early stopping. This project is about the two-human protocol and never stops screening early.
- **Agent skills and plugins** (`systematic-review-skill`, `prisma-systematic-review`): automated search and AI screening. This project keeps the decisions with people.

A detailed comparison with sources is in [`docs/landscape.md`](docs/landscape.md) (Chinese).

## Supported harnesses

<table width="960">
  <colgroup><col width="260"><col width="700"></colgroup>
  <thead><tr><th width="260" align="left">Harness</th><th width="700" align="left">Status</th></tr></thead>
  <tbody>
    <tr><td width="260" align="left">ZCode</td><td width="700" align="left">Tested: in a fresh session, a workbench was built from nothing but the skill directory and one record table, and every suite passed</td></tr>
    <tr><td width="260" align="left">MiniMax Code</td><td width="700" align="left">Tested (skills directory <code>~/.minimax/skills/</code>): a fresh session installed the skill, built a workbench and passed every suite</td></tr>
    <tr><td width="260" align="left">Antigravity</td><td width="700" align="left">Tested (skills directory <code>~/.gemini/config/skills/</code>): a fresh session installed the skill, built a workbench with custom reviewer names and exclusion codes, and passed every suite</td></tr>
    <tr><td width="260" align="left">Codex</td><td width="700" align="left">Tested (skills directory <code>~/.codex/skills/</code>): a fresh session installed the skill, built a workbench with custom reviewer names and exclusion codes, and passed every suite</td></tr>
    <tr><td width="260" align="left">Claude Code</td><td width="700" align="left">Tested (skills directory <code>~/.claude/skills/</code>, running on a DeepSeek model): a fresh session installed the skill, built a workbench with custom reviewer names, exclusion codes and a long title, and passed every suite</td></tr>
    <tr><td width="260" align="left">DSH (DeepSeek Harness)</td><td width="700" align="left">Tested (skills directory <code>~/.dsh/skills/</code>; cloned from a local copy because github.com was unreachable at the time): a fresh session built a workbench with custom reviewer names and exclusion codes and passed every suite</td></tr>
  </tbody>
</table>

In every harness the test was the same: a fresh session, given only the skill directory and one 40-record fabricated table, from installation to a built workbench with every suite run.

## Requirements

- Chrome or Edge (Safari may not persist local storage for local files). The test scripts look for Chrome at its standard macOS path; on other systems set the `CHROME` environment variable to the browser executable.
- Python 3.11 (the version tested) with `lxml` for the PRISMA filler; Node 18 or later for the tests; Microsoft Word for the diagram (its layout is the reference); LibreOffice is optional and only for checking the numbers.
- The online parts (PubMed, Crossref, Europe PMC, Semantic Scholar, OpenAlex) need no API key. For OpenAlex, put your e-mail in `~/.config/openalex/mailto` on your own machine.
- The workbench interface is currently in Chinese.

## Validation

- Three example workbenches (database records, full-text, citation tracking) pass the smoke test; a 120-record fabricated pool passes the interaction regression, the two-reviewer end-to-end test and the independent recomputation.
- Installation was tested on six agent harnesses (ZCode, MiniMax Code, Antigravity, Codex, Claude Code on a DeepSeek model, DSH): in each, a fresh session installed the skill and built a workbench from one fabricated record table.
- Two finished, real screening workbenches (621 records from database searches and 753 from citation tracking, with gaps in the numbering) were rebuilt outside this repository: they matched the originals field by field (re-compared after the build-script fixes: zero differences), every suite passed on both, and re-merging the reviewers' real exports reproduced the reported kappa values.
- The live chain was run against real APIs: two PubMed searches (155 records) → deduplication (145) → workbench → all suites; a real citation-tracking run (203 records) → workbench → all suites.
- The PRISMA filler was run on the official v1 and v2 templates, rendered to one page each and opened in Microsoft Word; four kinds of bad input are rejected without producing a file.

The acceptance procedure is in [`docs/acceptance_checklist.md`](docs/acceptance_checklist.md).

## How to cite

See [`CITATION.cff`](CITATION.cff). When you use the workbench in a systematic review, state in the methods that all inclusion decisions were made by the two human reviewers and that the software only supported the process.

## Disclaimer

This software is provided "as is", without warranty of any kind. It supports the screening workflow; it does not make inclusion decisions and it is not a substitute for methodological judgement. The authors accept no responsibility or liability for any use of the software or for decisions made with it.

## License

[MIT](LICENSE). Changes between versions are listed in [`CHANGELOG.md`](CHANGELOG.md). The two flow-diagram templates in `prisma/` are unmodified copies from the PRISMA website (Page MJ et al., BMJ 2021;372:n71, CC BY 4.0). The repository contains no real review data; all example records are fabricated.
