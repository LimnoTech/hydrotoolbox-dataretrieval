# Gotchas

Traps this repo has hit, by area. [AGENTS.md](../../AGENTS.md) says when to
read each section: before touching that area.

Each carries its provenance: *learned here*, or
*learned in a sibling repo, not yet verified here*.

## Packaging and pixi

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
  *Learned here.* [Why](decisions/2026-11-17-proj-network-off.md)
- **After a dependency change, check nothing comes from PyPI.**
  `grep '^\s*- pypi:' pixi.lock | sort -u` prints nothing, because the repo
  installs itself as a conda source package and declares no PyPI-only package.
  In PowerShell:
  `Select-String '^\s*- pypi:' pixi.lock | Sort-Object Line -Unique`.
  *Learned here.*
- **After removing a cap or raising a floor, run `pixi update <package>`**, not
  `pixi lock`, which keeps a locked version that still satisfies the edited
  manifest. *Learned in a sibling repo, not yet verified here.*

## The exe and PyInstaller

- **The bundle is held at 250 MB zipped.** CI fails the build above it, and
  `test_the_win_64_build_is_lean` checks that win-64 locks OpenBLAS, not MKL.
  *Learned here.* [Why](decisions/2026-11-16-bundle-size.md)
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

## CI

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
- **The `live` tests never run in CI**, so CI does not depend on USGS uptime.
  Run them by hand with `pixi run test-live`. *Learned here.*

## PowerShell

- **`--%` for inline XML.** PowerShell can mis-pass raw inline XML to a native
  `.exe`; put `--%` before the arguments (README, "HydrologicToolbox XML").
  *Learned here.*
- **A pwsh step ends with `exit $LASTEXITCODE`.** The runner appends it, so a
  step whose last native call fails on purpose (the malformed `xml-compat` smoke
  check) fails the job unless it ends with `exit 0`. *Learned here.*

## dataretrieval 1.4

Filled by the 1.4 round's group 3, which also adds this section's row to the
table in AGENTS.md.
