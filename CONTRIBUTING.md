# Contributing to literature-screening-workbench

Thank you for considering a contribution. The project is small and maintained in one person's spare time, so this page explains what is welcome and what the ground rules are.

## Ways to contribute

- **Report a problem.** Open an issue with what you did, what you expected, and what happened. If a workbench is involved, attach the configuration file with the password removed. **Never attach real review records, reviewer exports or full texts.**
- **Suggest a stage guide improvement.** The guides in `docs/stages/` are written for people doing their first review. If a step confused you, say which one and what you were looking for.
- **Propose a change.** Open a pull request against `main`. Describe the problem it solves and how you checked it.
- **Add an export format.** If your database exports in a format that `scripts/convert_exports.py` does not map yet, a column map with a few fabricated rows is the most useful thing you can send.

## What a pull request must satisfy

1. **Every test passes on a workbench that your change affects.** Build one from fabricated records outside the repository, then run the suites:

   ```bash
   python3 -I tests/make_test_config.py --config config.json --records records.csv --out test.json
   node tests/smoke_generic.mjs bench.html test.json
   node tests/regression_generic.mjs bench.html test.json
   node tests/e2e_full_generic.mjs bench.html /path/outside/the/repo/e2e test.json
   python3 -I tests/xcheck_generic.py /path/outside/the/repo/e2e/run_<dir> --merge scripts/merge_generic.py
   ```

   Each script exits 0 only when every check passes. Test output and temporary browser profiles must stay outside the repository. On a machine without Chrome at the standard macOS path, set `CHROME` to the browser executable.

2. **When you add a check, show that it fails without your fix.** Run the extended test on the previous build first. A check that cannot fail is not evidence.
3. **No real data.** Records, screenshots, exports and configuration files in the repository must be fabricated. The password of a workbench must never appear in a file that is committed.
4. **No names of real reviewers** in code, tests or documentation. Use placeholders such as `Reviewer A` or invented names.

## Rules about the workbench shell

The workbench is a template (`shell/workbench_shell_v1.19_clean.html`) that was refined through many rounds of real two-reviewer use. It is **not regenerated** by hand or by a model.

- Do not edit the shell to change behaviour for one review.
- Data and topic text are injected by `scripts/build_workbench.py`, and every replacement must match exactly once or the build aborts.
- A change in behaviour is made as a fixed patch in the build script, listed in the table "建台脚本的固定修正" in `docs/topics_to_replace.md`, and covered by the full test suites.
- The two PRISMA 2020 templates in `prisma/` are unmodified copies from the PRISMA website and must stay byte-identical. `scripts/fill_prisma.py` fills them and aborts unless every number reconciles.

## Decisions that stay with people

The software never makes an inclusion decision. An AI pre-check orders the reading queue and nothing else. Contributions that let a model decide, stop screening early, or upload records to a service will not be accepted, because they contradict what the tool promises its users.

## Language

The default README is in Chinese and `README.en.md` is its English mirror with no Chinese text; keep both in step when you change one. Code comments and commit messages are in English or Chinese, whichever the surrounding file uses. Release notes are bilingual, Chinese first.

## Licences

Code is MIT (see `LICENSE`). The PRISMA 2020 templates are CC BY 4.0 (Page MJ et al., BMJ 2021;372:n71). By contributing you agree that your contribution is distributed under the MIT licence.
