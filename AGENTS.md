# AGENTS.md

How to work in this repo, for AI coding agents and human contributors. What the
project is, and how to build and run it, is in [README.md](README.md): a
data-retrieval CLI and Windows exe that the USGS Hydrologic Toolbox calls.

Read this whole file before any work. The repo is public: never depend on or
link to anything private. Naming a private source of a rule is fine.

## Must not break

- **Ask before starting multi-step work** (a spec, a plan, or more than one
  commit), then follow
  [docs/design/agent-workflow.md](docs/design/agent-workflow.md).
- **Git.** Commit on a branch, off local `main` unless you were given another
  branch to work from. Never push, merge, tag, release or work on `main`; those
  are the maintainer's. Commit messages say *why*, wrap at 72 characters and
  carry no AI co-author trailer: a trailer claims authorship (a PR description
  may credit the assistant).
- **A new branch never tracks `main`.** Branch from a local branch, or pass
  `--no-track` from a remote ref. Before handing work back to the maintainer,
  `git branch -vv` shows no upstream or the branch's own name. Otherwise a GUI
  push lands on `main`.
- **The Toolbox contract changes only with Paul Duda's sign-off.** He builds the
  Hydrologic Toolbox and tests each exe inside it. The contract is the XML
  request shapes and `<success>`/`<error>` response strings of the `xml-compat`
  subcommand; each workflow's CSV layout (header lines, column names and order,
  value and date formatting); and the shapefile file names, field names, types
  and widths, and `.prj`. Any change is **breaking**, a bug fix included: stop
  and ask before making it, list it in the PR and `CHANGELOG.md`, and do not
  release before he signs off.
- **`dist/outputs/` is the committed reference output for that contract**
  (generated 2026-05-27), not scratch space. The README's commands write into
  it, so give any live run an `--output-dir` outside the repo or under the
  git-ignored `examples/outputs/`. Commit changes there only in a deliberate
  regeneration, after Paul Duda signs off.
- **No secrets.** No credential appears in the repo, a log, CI output or a file
  the CLI writes, and users are never asked for a token.
- **The Water Data app key.** The api.waterdata team told us to embed it in the
  exe so users need no key of their own (asked 2026-11-03, answer recorded
  2026-12-09). The key is used for nothing else, and USGS can raise its
  capacity on request. It lives only in the GitHub Actions secret
  `WATERDATA_APP_KEY`, which the exe build writes into the git-ignored
  `_app_key.py`; `--debug` reports only `embedded` or `none`. Tests use a fake
  key. Rotation: none planned (decided 2026-12-09). If USGS revokes the key or
  it leaks, ask USGS for a new one, set the `WATERDATA_APP_KEY` secret again
  with the new value and rebuild.
- **Dependencies.** Runtime dependencies go only in `[project.dependencies]`, in
  PyPI names; tool and notebook packages go in pixi features, in conda names
  ([why](docs/design/decisions/2026-11-16-one-dependency-list.md)). No pyarrow
  ([why](docs/design/decisions/2026-11-16-no-pyarrow.md)). No private package.
  Never run `pixi upgrade` (only `--dry-run`, when finishing a round), and never
  edit `pixi.lock` by hand.
- **Live requests stay small.** They hit public USGS services unkeyed. Reuse the
  targets the tests use: `02225500` (discharge), `324209082430201` (gw_daily),
  `410947071344803` (gw_periodic) and the bounding box
  `-82.859 31.899 -82.013 32.947`.

## Read before you touch

| Before | Read |
| --- | --- |
| A spec, a plan, or work longer than one commit | [agent-workflow.md](docs/design/agent-workflow.md) |
| `pyproject.toml`, `pixi.lock` or a dependency | [gotchas.md, Packaging and pixi](docs/design/gotchas.md#packaging-and-pixi) |
| The exe build or `hydrotoolbox_dataretrieval.spec` | [gotchas.md, The exe and PyInstaller](docs/design/gotchas.md#the-exe-and-pyinstaller) |
| `.github/workflows/ci.yaml`, or reading a CI result | [gotchas.md, CI](docs/design/gotchas.md#ci) and the header comment of `ci.yaml` |
| Writing a command for PowerShell | [gotchas.md, PowerShell](docs/design/gotchas.md#powershell) |
| A dataretrieval call, or the code that writes CSVs and shapefiles | [gotchas.md, dataretrieval 1.4](docs/design/gotchas.md#dataretrieval-14) |

## Rules for every task

- Tests assert exact output strings (file names, header lines, XML responses),
  never just shape.
- Never judge success through a pipe: `cmd | tail` reports `tail`'s exit code.
  Redirect to a file, append `echo "EXIT=$?"`, and read the file.
- A green CI run that collected no tests is a failure: read the log for the
  collected count. Guard a test by the resource it needs, not by whether it
  fails on your machine.
- Stage each verified step: reverting an experiment with `git restore` also
  discards verified work that is unstaged.
- Every number written into a document states the command or run that produced
  it. Re-measure a claim; don't copy it.
- A reformat lands alone, in a commit with nothing else, after checking open
  branches for conflicts.
- Write commands for the shell they run in. In zsh, brace a variable before a
  colon: `${ROOT}:tests`. In PowerShell, a native command's exit code is
  `$LASTEXITCODE`, not `$?`.
- Report a failure plainly, with the command and its output.
- When something is ambiguous, decide, and record what you decided, why, and
  what it costs if wrong. Stop and ask only before an irreversible or
  security-sensitive action, publishing, a change to the Toolbox contract or to
  an approved design, or when a plan is too broken to follow.

## Before handing back

Everything runs through pixi; `pixi task list` describes the tasks.

- These pass: `pixi run test`, `pixi run -e ci test`, `pixi run lint` and
  `pixi run typecheck`. The `ci` run matters: CI's environment has no Jupyter
  stack, so `default` can pass a test that imports something only Jupyter
  brings.
- A markdown-only push triggers no CI run, so `pixi run lint` is the only check
  a docs change gets. Markdown wraps at 80 columns (dated specs and plans are
  exempt); `pixi run format` rewraps it.
- After changing `pyproject.toml`, or pulling a change to it, run
  `pixi reinstall -e <env> hydrotoolbox-dataretrieval` for each environment you
  use (`default`, `ci`, `build`). Until then the old install stays, and imports
  can fail.
- New specs and plans go in `docs/design/specs/` and `docs/design/plans/`, even
  when a skill suggests another folder. Read the existing ones before working in
  an area they cover.

## Notebooks and the sandbox

These apply once `examples/` exists.

- Edit a notebook's jupytext `.py` (percent format), never the `.ipynb`, then
  run `pixi run jupytext --sync examples/<name>.py`. First ask whether the
  notebook is open with unsaved changes: the next save of either file overwrites
  the other.
- Before committing a notebook, execute it so its outputs match its code:
  `pixi run jupyter nbconvert --to notebook --execute --inplace examples/<name>.ipynb`,
  then sync again.
- Write notebooks for water data scientists fluent in pandas and geopandas: no
  Python primer, and markdown that says what each table and figure shows.
- `examples/sandbox/<topic>/` holds probes kept as evidence for a decision: the
  script, its captured output and a dated `log.md`. Nothing in `src/` or
  `tests/` imports them, and ruff does not check `examples/`.
