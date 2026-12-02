# AGENTS.md

Guidance for AI coding agents, and for human contributors, working in this repo.
For *what the project is* (the data-retrieval CLI and Windows exe the USGS
Hydrologic Toolbox calls), how to build it and how to run it, see
[README.md](README.md). This file says how to work here.

This repository is public, so its rules are written out here, not linked. Most
of the process rules below come from LimnoTech's internal agent-workflow guide
(private); this file is complete without it, and nothing here asks a reader to
open it.

## Critical guardrails

- **Agents commit on a branch.** Never push, merge, tag, publish a release or
  work on `main`; those are the maintainer's. Commit messages say *why*, wrap at
  72 characters and carry **no** AI co-author trailer (a trailer claims
  authorship; a PR description may credit the assistant).
- **A new branch never tracks `main`.** Branch from a local branch, or add
  `--no-track` when starting from a remote ref, and check `git branch -vv`
  before every hand-back: no upstream, or the branch's own name. VS Code's
  Push/Sync and GitHub Desktop push to the upstream, so a branch tracking
  `origin/main` lands on `main` with no PR.
- **The Toolbox contract** changes only with Paul Duda's sign-off. The contract
  is: the XML request shapes and the `<success>`/`<error>` response strings of
  `xml-compat`; each workflow's CSV layout (header lines, column names, column
  order, value formatting, date formatting); the shapefile file names, field
  names, field types and widths, and `.prj`. Any change to any of these is
  **breaking**: list it in the PR and `CHANGELOG.md`, and do not release until
  Paul Duda signs off. Paul builds the Hydrologic Toolbox and tests each exe
  inside it.
- **No secrets, no tokens.** Users are never asked for a token. A credential, if
  the build ever carries one, never appears in the repo, a log, CI output or a
  file the CLI writes.
- **Multi-step work pauses at each task-group gate** for the maintainer's
  review. Every review finding, Minor included, is fixed before the hand-back.
- **One runtime dependency list.** `[project.dependencies]` in `pyproject.toml`,
  in PyPI names, holds what `src/hydrotoolbox_dataretrieval` imports; there is
  no second list. The repo is a pixi-build source package that installs itself
  (`[tool.pixi.dependencies]`), and pixi-build-python maps the list to conda
  names for the package's record. `tests/test_package_section.py` checks every
  requirement reached that record in `pixi.lock`. Tool and notebook packages go
  in pixi features, in conda names. After a manifest change, or a pull that
  changes it, an existing environment can keep the old install; run
  `pixi reinstall -e <env> hydrotoolbox-dataretrieval` (see Gotchas).
- **No pyarrow.** This repo is exempt from LimnoTech's rule that pandas implies
  pyarrow, and `test_pyarrow_is_not_locked` in `tests/test_package_section.py`
  enforces it. A future need for pyarrow must delete that test deliberately.
  LimnoTech's packaging audit FAILs its two pyarrow checks here; that is known
  and accepted. The evidence:
  - Windows runner, CI run 43934501943, `build-exe` job, rows written by
    `scripts/measure_bundle.py` to the job summary: the zipped bundle grew 296.5
    → 320.4 MB (+23.9 MB) and `--help` 0.47 → 0.51 s (+0.04 s). Both builds
    predate the lean bundle (see Gotchas); the difference is what pyarrow costs.
  - macOS, pandas 3.1.1: a one-off local measurement on 2026-11-16, with no
    committed script. A CSV of 34k rows: memory 11.5 → 4.1 MB, `read_csv` 10.9 →
    3.2 ms, `to_csv` 32 → 33 ms. The OGC JSON path, on 34k synthetic features:
    `json.loads` unchanged, `GeoDataFrame.from_features` 107 → 115 ms,
    `json_normalize` 52 → 57 ms, memory 16.2 → 6.5 MB.
  - pandas 3 keeps the C engine for `read_csv`; only string storage changes.
    dataretrieval 1.3 and 1.4 never use pyarrow, and the CLI calls only their
    OGC JSON functions. So pyarrow would make the CLI's table building slower
    and its bundle bigger, to save a few MB of memory.
- **Nothing private is linked or required.** Never depend on a private LimnoTech
  package, in the manifest, the lock or CI. Naming one as where a rule came from
  is fine.
- **Live requests stay small.** Live tests and probes hit public USGS services
  unkeyed. Reuse the targets the README and tests use: `02225500` (discharge),
  `324209082430201` (gw_daily), `410947071344803` (gw_periodic) and the bounding
  box `-82.859 31.899 -82.013 32.947`.
- **`dist/outputs/` is the committed reference output, not scratch space.** Its
  files (generated 2026-05-27) are what the Toolbox contract is checked against.
  The README's Commands table writes into them, so for any live run, pass an
  `--output-dir` outside the repo or under the git-ignored `examples/outputs/`.
  Commit changes there only in a deliberate regeneration, after Paul Duda signs
  off.

## How a round runs

Substantial work runs as a round:
**brainstorm → spec → plan → execute → review → hand back**. The first three
produce documents the maintainer approves before any code is written. Specs and
plans live in `docs/design/specs/` and `docs/design/plans/`; read the
existing ones before starting work in an area they cover. An agent proposes a
round and asks before starting one.

- **Task-groups and gates.** A plan is split into task-groups, each a review
  someone can read in one sitting. Within a group the agent works autonomously;
  at the end it stops, and the maintainer reviews and merges before the next
  group starts. A group is handed back with nothing open, except a finding in a
  file a later group owns by an explicit ruling (name the group) or one that
  needs the maintainer's decision (ask it as a question, with options).
- **Branches.** A multi-group round gets a local integration branch off `main`;
  each group branches off it and merges back, and the round merges to `main`
  once. A single-group round works directly off `main`.
- **Worktrees.** Close every worktree before a hand-back, after moving what a
  person still needs to the primary checkout: `git worktree remove` deletes
  git-ignored files (the ledger, `dist/`, the generated `_version.py`) without
  asking. Say which worktrees were made and that each is closed.
- **Subagents.** One dispatch per unit of judgment, not per file; the brief goes
  in a file, not pasted text. Name the model tier every time: mid tier for
  implementers and per-task reviews, the most capable for the final whole-branch
  review. Subagents never dispatch subagents or their own reviewer. Only the
  controller locks or installs (`pixi lock`, `pixi install`, `pixi update`), one
  at a time; implementers run tasks as `pixi run --as-is <task>`.
- **Review.** Every task is reviewed on two axes, *meets the spec* and
  *is good code*, from a diff file, the brief and the implementer's report. Do
  not pre-judge findings in the reviewer's prompt.
- **The fix loop.** Critical and Important findings get a fix round and a scoped
  re-review of the fix diff only, capped at five rounds. Minor findings are
  queued and fixed in one wave at the group's end. A trivial fix (a rewrap, a
  one-line change) is reviewed by the controller; one that adds or changes a
  claim, number or behaviour gets a re-review.
- **The ledger.** `.agent-workspace/progress.md` (git-ignored, in the primary
  checkout), first line naming the plan. It holds the preflight scan, every
  ruling, every completed task with its commit range, and every queued Minor.
  Conversation memory does not survive compaction.
- **Rule, don't stall.** Decide ambiguities and plan defects yourself, recording
  what you decided, why, and what it costs if wrong. Stop only for an
  irreversible operation, a security-sensitive action, publishing, a plan so
  broken every path forward is a guess, or a change to the approved design.
- **Report failure plainly**, with the command and its output.
- **Hand-back.** Give a PR title and description ready to paste, written for
  GitHub reviewers with **no hard wraps** (GitHub renders a newline in a PR body
  as a line break). List every ruling with its cost if wrong. End by
  recommending the maintainer clear the session, with a short continuation
  prompt naming the repo, the plan, the ledger and what comes next.

## Rules the work itself taught

Each of these cost a real round somewhere.

- **Assert exact output strings, never shape.** A test asserting
  `glob("*.parquet")` let a file named `results.gpkg.parquet` ship. Here that
  means exact file names, header lines and XML responses.
- **When a defect class recurs, fix the contract that permits it.** A second
  guard for the same failure means the guard belongs in the function that
  produced the bad value.
- **Never judge success through a pipe.** `cmd | tail` reports `tail`'s exit
  code. Redirect to a file, append `echo "EXIT=$?"` to it, then read the file.
- **Test what CI has, not what your machine has.** Guard a test by the resource
  it needs, not by whether it fails locally.
- **Green by silently skipping is worse than red.** Read the CI log for the
  collected test count; a green run that collected nothing is a failure.
- **Bisect a CI-only failure mechanically** before guessing: one process per
  test file, with `PYTHONFAULTHANDLER=1`, in one run. Each CI experiment costs
  the maintainer a push.
- **Stage after each verified step.** `git restore --worktree` restores from the
  index, so reverting an experiment also loses anything verified but unstaged.
- **Doc claims are re-measured, not diff-matched**, and every number written
  into a document states the command or run that produced it.
- **Prefer claims that cannot rot.** Cite a commit or a date, or say nothing
  about when.
- **Land a reformat alone**, in a commit with nothing else, after checking
  outstanding branches with
  `git merge-tree --write-tree --name-only <ours> <theirs>`.
- **Write commands for the shell they run in.** In zsh, a colon after `$VAR` can
  start a modifier even in double quotes: `"$ROOT:tests"` is `$ROOT`'s last path
  component plus `ests` (`:t` is the tail modifier). Brace it as
  `${ROOT}:tests`. In PowerShell, `$?` is a true/false flag; a native command's
  exit code is `$LASTEXITCODE`. Inline XML needs `--%` (see Gotchas).
- **Draft upstream issues in the repo**, one file each under `docs/upstream/`
  (create it with the first), named `YYYY-MM-DD-<project>-<topic>-issue.md`, one
  source line per paragraph. A human files them.

## Finishing a round

Before the final review, update dependencies on the round's last branch:

1. `pixi update`, committed **alone** (only `pixi.lock`), so it can be reverted
   by itself.
2. `pixi upgrade --dry-run`: list what the pins hold back in the PR description,
   each marked as a deliberate cap (keep, with its reason) or a stale one
   (remove). It unpins the manifest while it runs and leaves it unpinned if
   killed (*learned in a sibling repo, not yet verified here*), so run nothing
   else meanwhile, then check `git diff --exit-code pyproject.toml`.
3. Full verification (below), including `pixi install --locked --all`, the PyPI
   `grep` and a build. Compare the package lines of `git diff pixi.lock` for
   major jumps, downgrades and removed packages.
4. A final whole-branch review on the most capable model, over the full
   merge-base diff: it is the only reviewer that sees all groups together. One
   fix wave, one scoped re-review.
5. The hand-back lists every ruling of the round with its cost if wrong.

| pixi | What it changes | Closest conda habit |
| --- | --- | --- |
| `pixi lock` | The lock only, and only as much as the manifest forces; every version already locked is kept | `conda install --freeze-installed` |
| `pixi update [<package>]` | The lock: re-solves to the newest versions the manifest's pins allow; the manifest is untouched | `conda update --all` |
| `pixi upgrade` | The **manifest**: rewrites the pins to admit the newest releases, then locks | none; like deleting the pins in `environment.yml` and writing new versions back |

Never `pixi upgrade` here: this repo's pins are deliberate, and in a sibling
repo's probe (not yet verified here) it removed a cap and pinned every entry to
`>=newest,<next major`. After removing a cap or raising a floor, run
`pixi update <package>`, not `pixi lock`, which keeps a locked version that
still satisfies the edited manifest.

## Verification

Every task runs through pixi, the same in PowerShell, cmd, zsh and bash:

- `pixi run test`: the offline suite in `default` (tests marked `live` are
  deselected).
- `pixi run -e ci test`: the same in `ci`, the environment CI tests in (no
  Jupyter stack). Run it before handing back: `default` can pass a test that
  imports something only Jupyter brings.
- `pixi run lint` runs `ruff check` and `rumdl check .`; `pixi run format` runs
  `ruff format` and `rumdl fmt .` (CI runs `ruff format --check`, and `lint`).
  `pixi run typecheck`.
- Markdown wraps at 80 columns; tables, code blocks and headings are exempt.
  `rumdl fmt` rewraps without changing words. Dated records
  (`docs/design/specs/`, `docs/design/plans/`, the old issue draft) and
  `License.md` are excluded in `[tool.rumdl]` and keep their wrap; a later round
  may rewrap them. A markdown-only branch push triggers no CI run, so run
  `pixi run lint` before handing back a docs change.
- `pixi run test-live`: only the `live` tests, against the live Water Data
  endpoints. Never in CI.
- `pixi run -e build build-exe`: the PyInstaller bundle for the OS it runs on,
  written to `dist/`; on Windows,
  `dist\hydrotoolbox_dataretrieval\hydrotoolbox_dataretrieval.exe`.
- `pixi run cli -- ...`: the CLI from source, e.g. `pixi run cli -- --help`.
- A notebook, headlessly:
  `pixi run jupyter nbconvert --to notebook --execute --inplace examples/<name>.ipynb`,
  then `pixi run jupytext --sync examples/<name>.py`.
- After a dependency change: `grep '^\s*- pypi:' pixi.lock | sort -u` prints
  nothing, because the repo installs itself as a conda source package and
  declares no PyPI-only package. In PowerShell:
  `Select-String '^\s*- pypi:' pixi.lock | Sort-Object Line -Unique`.

`pixi.lock` is generated; never edit it by hand. What CI runs, and when, is
under Gotchas.

## Notebooks

- An agent edits the jupytext `.py` (percent format, set in `[tool.jupytext]`),
  never the `.ipynb`, then syncs with
  `pixi run jupytext --sync examples/<name>.py`. Before editing, ask whether the
  notebook is open with unsaved changes: the next save of either file overwrites
  the other.
- Execute a notebook headlessly (Verification) before committing it, so its
  outputs match its code.
- Write for water data scientists fluent in pandas and geopandas: no Python
  primer, and markdown that says what each table and figure shows.

## Sandbox convention

`examples/sandbox/<topic>/` holds probes and one-off investigations: the script,
its captured output and a dated `log.md`. They are committed as evidence for a
decision, and nothing in `src/` or `tests/` imports them. Ruff does not check
`examples/` (`extend-exclude`).

## Gotchas

Each carries its provenance: *learned here*, or
*learned in a sibling repo, not yet verified here*.

### Packaging and pixi

- **pixi version and lock format move together.** pixi 0.84 records per-platform
  virtual packages in the lock that pixi 0.76 rejects as out of date: on
  2026-11-16 every CI job failed at "Setup pixi" with "lock file not
  up-to-date". `requires-pixi` in `pyproject.toml` and `PIXI_VERSION` in
  `.github/workflows/ci.yaml` name the pixi that last wrote the lock; move both,
  and the README's minimum, whenever a newer pixi rewrites it. *Learned here.*
- **A stale install after a manifest change or rename.** An existing environment
  keeps the old package and its `.pth`, so `hydrotoolbox_dataretrieval` will not
  import until `pixi reinstall -e <env> hydrotoolbox-dataretrieval`.
  *Learned here.*
- **Renaming the source package re-resolves its build host.** The rename commit
  (`baff0d3`) moved `uv` 0.13.8 → 0.13.9 in the package's build host in
  `pixi.lock`, with no runtime package change. Expect that churn; it is not a
  solve gone wrong. *Learned here.*
- **`geopandas` maps to conda's `geopandas-base`**, without scipy, scikit-learn,
  mapclassify, pyogrio, matplotlib or GDAL. The CLI uses none of them:
  shapefiles are written with `pyshp`. Don't import one of them in `src/`
  without declaring it. *Learned here.*
- **PROJ's network is off in every pixi environment.** conda-forge `proj`'s
  activation script sets `PROJ_NETWORK=ON` unless `proj-data` is installed, so
  `pixi run` used to fetch datum grids from cdn.proj.org, while the frozen exe
  has no activation and runs with the network off. A live check on 2026-11-17
  (macOS, no committed script) found shapefile coordinates differing by 0.2–0.5
  m between the Python path and the exe, with the CSV and `.prj` byte-identical;
  with `PROJ_NETWORK=OFF`, the Python path was byte-identical to the exe.
  `[tool.pixi.activation.env]` sets it, and `tests/test_proj_network.py` checks
  it on all three OSes in CI. Don't "fix" it by turning the network on: the
  Toolbox never had it. *Learned here.*

### The exe and PyInstaller

- **The bundle is held at 250 MB zipped.** v0.1.0's zip was 243 MB. With the
  full `geopandas` stack and Intel MKL as the win-64 BLAS, group 1's first build
  was 296.5 MB (CI run 43934501943). `libblas` is pinned to its OpenBLAS build
  on win-64 (`[tool.pixi.target.win-64.dependencies]`), and
  `test_the_win_64_build_is_lean` checks the lock. The lean zip was 59.4 MB (CI
  run 44193301965's artifact, re-zipped with `shutil.make_archive`). CI fails
  the build above 250 MB via `scripts/measure_bundle.py --max-mb 250`.
  *Learned here.*
- **A local build can embed a stale version.** pixi rebuilds the source package,
  and with it the git-ignored `_version.py`, only when the manifest changes, not
  when HEAD moves. `build-exe` therefore depends on `refresh-version`, which
  reinstalls the package first. *Learned here.*
- **Two zip layouts.** The workflow artifact holds
  `hydrotoolbox_dataretrieval.exe` and `_internal/` at its root (upload-artifact
  zips the folder's contents); the zip `scripts/measure_bundle.py` writes, which
  a `v*` tag attaches to the draft release, has a `hydrotoolbox_dataretrieval/`
  top folder. *Learned here.*
- **On a PR run, the artifact's SHA is GitHub's merge commit**, not the branch
  head, and so is the `+g<sha>` in the exe's version. *Learned here.*

### CI

- **Which runs get what.** A push to any branch runs only the Ubuntu tests,
  lint, format check and typecheck. The three-OS tests run only on a PR into
  `main` or a manual run, and the Windows exe build on those and on a `v*` tag;
  a PR into any other branch gets no PR run. GitHub offers `workflow_dispatch`
  only for a workflow on the default branch, so until
  `.github/workflows/ci.yaml` is on `main`, verifying a round branch on Windows
  takes a measurement-only PR into `main` that is closed, never merged.
  Markdown- and `.gitignore`-only changes trigger no branch or PR run. A `v*`
  tag push runs as a push (Ubuntu tests, lint, format check, typecheck) plus the
  exe build, even if the tagged commit touched only markdown. *Learned here.*
- **The size row is only in the job summary**, not the log: the row
  `scripts/measure_bundle.py` prints goes to `$GITHUB_STEP_SUMMARY`.
  *Learned here.*
- **A cached environment lacks `_version.py`.** On a cache hit, setup-pixi
  restores the environment without building the source package. So the step
  after each setup-pixi step runs
  `pixi reinstall --locked -e <env> hydrotoolbox-dataretrieval`, the exe build
  through `refresh-version`, and `test_ci_rebuilds_the_source_package` checks
  all three jobs do. *Learned here.*
- **setup-pixi's input is `environments`, plural.** The singular is ignored with
  a warning and the `default` environment is installed instead.
  *Learned in a sibling repo, not yet verified here.*

### PowerShell

- **`--%` for inline XML.** PowerShell can mis-pass raw inline XML to a native
  `.exe`; put `--%` before the arguments (README, "HydrologicToolbox XML").
  *Learned here.*
- **A pwsh step ends with `exit $LASTEXITCODE`.** The runner appends it, so a
  step whose last native call fails on purpose (the malformed `xml-compat` smoke
  check) fails the job unless it ends with `exit 0`. *Learned here.*

### dataretrieval 1.4

Filled by the 1.4 round's group 3.
