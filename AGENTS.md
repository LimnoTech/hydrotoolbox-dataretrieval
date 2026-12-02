# AGENTS.md

Guidance for AI coding agents, and for human contributors, working in this repo.
For *what the project is* (the data-retrieval CLI and Windows exe the USGS
Hydrologic Toolbox calls), how to build it and how to run it, see
[README.md](README.md). This file says how to work here.

This repository is public, so its rules are written out here and in
`docs/design/`, not linked. Most of the process rules come from LimnoTech's
internal agent-workflow guide (private); this repo is complete without it, and
nothing here asks a reader to open it.

Read this file in full before any work. It links to longer documents only for
evidence and for multi-step work, and says when to read each.

## Must not break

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
- **Multi-step work follows
  [docs/design/agent-workflow.md](docs/design/agent-workflow.md).** Read it
  before a spec, a plan, or any work longer than one commit. It pauses at each
  task-group gate for the maintainer's review, and every review finding, Minor
  included, is fixed before the hand-back.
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
  and accepted. [Why](docs/design/decisions/no-pyarrow.md)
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

## Commands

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

## Layout

| Path | Holds |
| --- | --- |
| `src/hydrotoolbox_dataretrieval/` | The CLI package |
| `tests/` | The offline suite; tests marked `live` call USGS services |
| `scripts/` | Build helpers, such as `measure_bundle.py` |
| `hydrotoolbox_dataretrieval.spec` | The PyInstaller build |
| `dist/outputs/` | Committed reference outputs (see Must not break) |
| `docs/design/specs/`, `docs/design/plans/` | Dated specs and plans, one per round or change |
| `docs/design/decisions/` | Standing decisions with their evidence |
| `docs/design/agent-workflow.md` | How multi-step work runs |
| `examples/` | Notebooks and `sandbox/` probes (from the 1.4 round's group 4) |
| `.agent-workspace/` | Git-ignored: the round ledger and scratch files |

New specs and plans go in `docs/design/specs/` and `docs/design/plans/`, named
`YYYY-MM-DD-<topic>-design.md` and `YYYY-MM-DD-<topic>.md`, even when a skill
suggests another folder (superpowers' skills default to `docs/superpowers/`).

## Rules for every task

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
- **PROJ's network is off in every pixi environment**
  (`[tool.pixi.activation.env]`), so pixi runs match the exe, which never
  fetches datum grids; `tests/test_proj_network.py` checks it. Don't turn it on.
  *Learned here.* [Why](docs/design/decisions/proj-network-off.md)

### The exe and PyInstaller

- **The bundle is held at 250 MB zipped.** CI fails the build above it, and
  `test_the_win_64_build_is_lean` checks that win-64 locks OpenBLAS, not MKL.
  *Learned here.* [Why](docs/design/decisions/bundle-size.md)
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

- **Which runs get what.** A branch push runs only the Ubuntu tests, lint,
  format check and typecheck. The three-OS tests need a PR into `main` or a
  manual run, and a `v*` tag push is a push plus the exe build. Markdown- and
  `.gitignore`-only changes trigger no branch or PR run. Until
  `.github/workflows/ci.yaml` is on `main`, verifying a round branch on Windows
  takes a measurement-only PR into `main` that is closed, never merged. The
  header comment of `ci.yaml` has the full matrix. *Learned here.*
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
