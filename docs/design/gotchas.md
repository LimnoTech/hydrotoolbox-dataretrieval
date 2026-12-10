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

- **The CSVs mix line endings, and git would hide it.** The two `#` header
  lines end in LF and the rest in CRLF (`csv.writer`'s default), as in v0.1.0.
  `* text=auto` stored the committed `dist/outputs` CSVs with LF only, so
  `.gitattributes` exempts `dist/outputs/**`. *Learned here, 2026-12-09.*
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
- **An unkeyed build logs an `ERROR` and succeeds.** With no
  `WATERDATA_APP_KEY`, the `write-app-key` task removes `_app_key.py`, and
  PyInstaller logs `ERROR: Hidden import 'hydrotoolbox_dataretrieval._app_key'
  not found` but exits 0. The exe then reports `Water Data app key: none`
  under `xml-compat --debug`, and CI fails a `v*` tag build that says `none`.
  A keyed local build leaves `_app_key.py` in `src/`, where the editable
  install and `pixi run cli` then use it; `pixi run -e build write-app-key`
  with the variable unset removes it. *Learned here, 2026-12-09.*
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

Measured with `examples/sandbox/dataretrieval_1_4/probe.py` against 1.3, 1.4
and 1.5, and recorded in that folder's `log.md` (2026-12-02 to 2026-12-09).
1.4 and later read the Water Data API v1; 1.3 read v0.

- **v1 changes values, so the CLI restores v0.1.0's output.** Three changes
  reach the files the Toolbox reads, and the code undoes each one. Tests in
  `tests/test_v1_outputs.py` pin them against v0.1.0's output.
  - `construction_date` arrives as the raw `YYYYMMDD`, `YYYYMM` or `YYYY`
    string; 1.3 parsed it to a date. `frame_types.format_construction_date`
    writes `YYYY-MM-DD`, `YYYY-01-01` or blank (month precision), in the
    periodic CSV header and the shapefile `constructi` field, as v0.1.0 did.
    *Learned here, 2026-12-02.*
  - Field-measurement `time` is a date only, with the clock in `time_of_day`.
    The periodic CSV rebuilds v0's value: the date plus `time_of_day`, or
    12:00 UTC when it is null. The rule held on every row probed.
    *Learned here, 2026-12-02.*
  - v1 adds `sublocation_identifier` to field measurements. The periodic body
    writes every column the service sends except an excluded set, and this
    column is in it. The service adds columns without notice: five more
    reached the body between 2026-05-27 and 2026-12-09.
    *Learned here, 2026-12-09.*
- **Daily `value` is `float64` in 1.4; it was `int64` for discharge in 1.3.**
  It reaches no output: v0.1.0 on 1.3 and this branch on 1.5 wrote
  byte-identical CSVs on 2026-12-09, with `1740.0`-style values.
  *Learned here, 2026-12-02.*
- **Time-series metadata: `begin` and `end` are UTC, and four columns are
  gone.** `begin_utc`, `end_utc`, `hydrologic_unit_code` and `state_name` are
  dropped and `statistics_begin` is new. This reaches no output: the CSV
  header reads six other metadata columns, and the HUC comes from monitoring
  locations. *Learned here, 2026-12-02.*
- **v0-shaped time-series metadata is refused.** v1 drops `begin_utc`, and a
  caller can still ask for v0 with
  `dataretrieval.configure(waterdata.WaterdataConfiguration(api_version="v0"))`.
  `waterdata_calls.check_time_series_metadata_shape` raises on `begin_utc`,
  which `xml-compat` turns into one `<error>` line. *Learned here,
  2026-12-02.*
- **Warnings go through `waterdata_calls.call_waterdata`.** 1.3's "Could not
  infer format" warning is gone in 1.4. Any other warning, such as "could not
  be parsed as numbers", goes to the `--debug` stream in `xml-compat` and to
  stderr in the other commands, never to stdout. *Learned here, 2026-12-02.*
- **1.5 reads a naive date as UTC; 1.4 read it as the machine's local time.**
  1.4 sent the periodic window as `1880-01-01T05:50:36Z` on a computer in
  America/Chicago. *Learned here, 2026-12-07.*
- **The app key is a `configure` block, not an environment variable.**
  `dataretrieval.configure` sets a ContextVar: it applies to the current
  thread and the asyncio tasks dataretrieval fans out to, and outranks
  `API_USGS_PAT` and `~/.dataretrieval/config.toml`. dataretrieval reads the
  key when it builds each request's headers (`transport/http.py` at
  `v1.5.0`), so `app.main` opens the block around the whole command.
  *Learned here, 2026-12-09.*
- **The fixtures drift.** `tests/fixtures/waterdata_v1/` is what 1.5 returned
  on 2026-12-09. Re-capturing them (`probe.py --save-fixtures`) picks
  different sites and values, so the expected lines in
  `tests/test_v1_outputs.py` must be re-checked against a fresh v0.1.0 run.
  *Learned here, 2026-12-09.*
- **The conda build of dataretrieval 1.1.2 reports version `0.0.0`.** That is
  the version v0.1.0's exe bundles; its `conda-meta` record names 1.1.2.
  *Learned here, 2026-12-09.*
