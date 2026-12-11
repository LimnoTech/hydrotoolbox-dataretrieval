# dataretrieval 1.3 vs 1.4 against the CLI's calls

Why: the CLI moves from dataretrieval 1.3 (Water Data API v0) to 1.4 (API v1).
The Toolbox contract fixes the CSV and shapefile layouts, so every column the
CLI writes has to be checked before code changes. This probe runs every
dataretrieval call the CLI makes, with the CLI's own kwargs, under both
versions, and records what differs and which output it reaches. The checklist
is the spec's
(`docs/design/specs/2026-11-03-dataretrieval-1-4-examples-agents-design.md`,
Part B, "What water-data-engine found").

## 2026-12-02

The 2026-12-07 run below replaced `probe.out` and `summary.out`. The figures in
this section come from the files as committed in `bc85a05`
(`git show bc85a05:examples/sandbox/dataretrieval_1_4/probe.out`).

Run from the repo root, in zsh, with no API key in effect (`API_USGS_PAT`
unset, no `~/.dataretrieval/config.toml`). Both versions run in throwaway
environments pinned to the lock's python, pandas and geopandas-base, so only
dataretrieval varies. pyproj is added because the CLI's environment has it.
An earlier run without it, not kept, carried a pyproj CRS warning on every
call.

```sh
{ for v in 1.3 1.4; do pixi exec --spec "dataretrieval==${v}.*" \
    --spec "python=3.12" --spec "pandas==3.1.1" \
    --spec "geopandas-base==1.2.0" --spec pyproj \
    -- python examples/sandbox/dataretrieval_1_4/probe.py
  echo "EXIT ${v}=$?"; done; } \
  > examples/sandbox/dataretrieval_1_4/probe.out 2>&1
cd examples/sandbox/dataretrieval_1_4
pixi run python -I summarize.py probe.out > summary.out
```

The 1.3 run makes 13 calls. The 1.4 run makes the same 13, plus three asking
for v0 explicitly. Every call fits in one page (`limit=50000`; the largest
returns 12,611 rows). Both runs exited 0: dataretrieval 1.3.0 and 1.4.0,
pandas 3.1.1, python 3.12.16. `summary.out` holds the column-by-column diff
and the construction-date comparisons. Section names below are `probe.out`'s.

### The spec's checklist

- **`construction_date`: confirmed, and it reaches two outputs.** 1.4 returns
  the string the service sends. In `bbox_locations_gw` it has 214 non-null
  values: 109 at day precision (`19660412`), 41 at month (`197411`), 64 at year
  (`1969`). 1.3 listed it among its time columns
  (`dataretrieval/waterdata/utils.py:88` at `v1.3.0`) and parsed those with
  `pd.to_datetime(column, errors="coerce")`
  (`dataretrieval/ogc/shaping.py:296`). That call infers one format per column,
  so what it kept depended on the other values in the frame. 1.4 drops it from
  the time columns on purpose (`dataretrieval/waterdata/utils.py:82` at
  `v1.4.0`). Compared site by site (`summary.out`), 1.3 under pandas 3.1.1 made
  of the 1.4 strings:

  | Raw value | What 1.3 made of it | Count |
  | --- | --- | --- |
  | 8 digits | the same date | 109 |
  | 4 digits | the first of January | 64 |
  | 6 digits | missing (NaT) | 40 |
  | 6 digits | a wrong date: `200506` → `2006-05-20` (USGS-322206082363201) | 1 |

  On its own, which is how the per-station header call sees it, pandas 3.1.1
  parses `191904` to NaT and `1850` to `1850-01-01`. Checked with
  `pd.to_datetime(pd.Series([v]), errors="coerce")`.

  The committed reference
  `dist/outputs/create_new_project_periodic_bbox/periodic.shp` holds 168
  records. Its `constructi` field is `C` width 10. Every record equals 1.3's
  parse of today's raw value: 75 day, 45 year, 26 month (all blank) and 22 null.
  So, for the sites the reference holds, the 1.3 run reproduces what v0.1.0
  wrote. The wrong-date site is not among them. `constructi` is the CLI's
  `construction_dt` (`exports.py`, `_STATION_SHAPEFILE_CROSSWALK`) cut to the
  DBF limit of 10 characters. Under 1.4 the CLI would write:
  - in the periodic CSV header, `construction_date`: `19890921` where the
    reference has `1989-09-21` (`locations_gw_periodic`);
  - in the station shapefile, `constructi`: the raw strings, in a `C` field
    sized to the longest value, so width 8, not 10. The spec expected a
    254-wide field, but `_infer_shapefile_field_spec` sizes text fields to
    their longest value. Width 8 is predicted from that code; Task 3.6
    measures it. `discharge.shp` is unaffected: none of the 134 stream sites
    has a construction date under either version (`C` width 1).

- **Time-series metadata: confirmed; reaches no output.** `begin` and `end`
  are UTC (`1903-06-24 05:00:00+00:00`, where 1.3 gave
  `1903-06-24 00:00:00.000001`). `begin_utc`, `end_utc`,
  `hydrologic_unit_code` and `state_name` are gone. `statistics_begin` is new:
  null for the probe stations, filled for some bbox series
  (`bbox_ts_metadata_00060`). The remaining columns keep their order. The CSV
  header reads six metadata columns: `time_series_id`, `parameter_code`,
  `statistic_id`, `parent_time_series_id`, `parameter_description` and
  `monitoring_location_id`. 1.4 still sends all six (`ts_metadata_discharge`).
  The HUC comes from monitoring locations, and no path in `src/` reads
  `begin`, `end` or `state_name`.

- **Numeric `value` is `float64`: confirmed in the frames; the CSV text is
  Task 3.6's to confirm.** Daily discharge `value` was `int64` under 1.3
  (`1140`) and is `float64` under 1.4 (`1140.0`) (`daily_discharge`). It
  reaches the daily CSV's `Daily values` column. The reference
  `dist/outputs/add_data_discharge/discharge_02225500.csv` writes `1740.0`,
  which matches 1.4's type. Not measured here: what today's CLI on 1.3 writes
  to that file. Task 3.6's regeneration compares the CSV text. Groundwater
  daily values were already `float64`.

- **The unparseable-value warning: none raised; its text is confirmed from
  source.** None of these calls raised it. Its text in
  `dataretrieval/ogc/shaping.py:327-331` at `v1.4.0` is exactly the string
  Task 3.3's test uses. Time columns raise the same warning with `datetimes`
  in place of `numbers`. It reaches no output file: Task 3.3 routes it to the
  `--debug` stream in `xml-compat` and to stderr in the other commands.

- **The "Could not infer format" warning: gone under 1.4.** 1.3 raised it once,
  on `bbox_locations_gw`, where it parsed `construction_date`. 1.4 raised no
  warning in any of its 16 calls. It reaches no output file. Task 3.3 deletes
  the filter. If pandas raises it again from a time column, Task 3.3's routing
  sends it to the `--debug` stream or stderr, like any other warning. It is not
  dropped.

- **v0 still answers under 1.4.** With
  `dataretrieval.configure(waterdata.WaterdataConfiguration(api_version="v0"))`,
  `get_time_series_metadata` returns 3 rows with `begin_utc` present (the first
  `v0 request` section). The v0-shape guard has a real shape to refuse. It
  reaches only the response: one `<error>` line from `xml-compat`, or an
  `error:` line on stderr from the other commands.

### Found here, not on the spec's list

- **Field-measurement `time` is a date in v1. The time of day moved to
  `time_of_day`. This reaches the periodic CSV.** Raw JSON from the
  `field-measurements` collection for USGS-410947071344803, three items per
  API version, fetched with `curl` and kept as `field_measurements_v0.json`
  and `field_measurements_v1.json`. v0 sent `1999-04-19T12:00:00+00:00` with
  `time_of_day` null; v1 sends `1999-04-19`. 1.4 parses it to a naive midnight
  (`datetime64[us]`, was `datetime64[us, UTC]`). Under 1.4, the second and
  third `v0 request` sections fetch v0 field measurements and test one rule
  against v1. The rule: v0's `time` equals v1's date plus `time_of_day`, or
  plus 12:00 UTC when `time_of_day` is null. It holds for 245 of 245 rows at
  the periodic station and for 12,611 of 12,611 in the bbox. Every
  `time_of_day` present ends `+00:00`; 170 of 245 are null at the station. The
  CSV prints a midnight timestamp as a date (`exports.py`, `_csv_safe_value`),
  so the reference's `1989-10-25T12:00:00+00:00` would become `1989-10-25`.
  The noon for an unknown time of day is v0's convention, not the
  measurement's.
- **The periodic CSV body has gained columns at the source, under 1.3 as
  well.** The CLI writes seven preferred columns first, then every other
  column the API sends, apart from five it excludes (`exports.py`,
  `_prepare_periodic_timeseries_csv_frame`). The reference (2026-05-27) has 16
  body columns. Today v0 also sends `reading_type`, `year`, `month`, `day` and
  `time_of_day`, and v1 adds `sublocation_identifier`
  (`field_measurements_periodic`, both runs). So v0.1.0, run today, would
  already write 21 columns, and 1.4 would write 22. Dropping those six leaves
  exactly the reference's 16, in its order: the seven preferred columns, then
  the rest in the order the API sends them.
- **Everything else is unchanged.** Daily values: the same 12 columns, in
  order. Monitoring locations: the same 44 columns, in order; only
  `construction_date` changes type. Field-measurement `last_modified` keeps
  its UTC offset.

### What Task 3.4 takes from this

- `construction_date`: 8 digits become `YYYY-MM-DD` and 4 digits
  `YYYY-01-01`, as v0.1.0 wrote them. 6 digits become blank. All 26
  month-precision values in the reference shapefile are blank, and 1.3 under
  pandas 3.1.1 leaves 40 of the 41 in the bbox blank. The 41st became a wrong
  date, which is not worth reproducing. This is a decision taken in this round
  and open to correction. Question for Paul: write month precision as
  `YYYY-MM-01` instead? That would fill the 26 blank month-precision fields in
  `periodic.shp` with dates: a value change, not a layout change. The
  shapefile field stays `C` width 10 either way.
- Periodic `time`: rebuild it from v1's date and `time_of_day`, with 12:00 UTC
  when the time of day is null. The rule held on every row. This needs a test
  that Task 3.4's list does not name.
- Periodic body columns: write a fixed list, the reference's 16 in order,
  rather than every column the API sends. This also needs a test Task 3.4
  does not name. *Superseded on 2026-12-09 (ruling C63): keep v0.1.0's
  passthrough and leave out only `sublocation_identifier`, giving v0.1.0's
  21 columns; see "which baseline" below.*

## 2026-12-07

dataretrieval 1.5.0 was released on 2026-12-02 and reached conda-forge on
2026-12-03 (`pixi search dataretrieval`). Task 3.2's `pixi update` resolves
it, so the probe was run again with 1.5 added. Same command, with
`for v in 1.3 1.4 1.5`, then `summarize.py`, which now compares each version
with the next. All three runs exited 0, with pandas 3.1.1 and python 3.12.16,
and no API key in effect. This makes 13 + 16 + 16 calls.

- **1.4 → 1.5: no schema change.** All 13 calls return the same columns, in
  the same order, with the same types. The three monitoring-location calls
  return the same `construction_date` strings. No warning was raised under
  1.5. The v0 guard's shape still holds: with `api_version="v0"`, 1.5 still
  gets `begin_utc`. The field-measurement time rule holds under 1.5 too: 245
  of 245 rows at the station and 12,608 of 12,608 in the bbox. (The bbox held
  12,611 on 2026-12-02. That is a change at the source, and both versions see
  it.)
- **1.4 → 1.5: date-range bounds no longer depend on the machine's time zone.
  This reaches the periodic workflow's record window.** Only one request URL
  changes (`summary.out`, "Request URLs, 1.4.0 -> 1.5.0"): the periodic
  station's `get_field_measurements`. 1.4 sent
  `time=1880-01-01T05:50:36Z/2100-01-01T06:00:00Z`: the CLI's naive dates read
  as local midnight on this machine, whose zone is America/Chicago (local mean
  time in 1880, CST in 2100). 1.5 sends
  `1880-01-01T00:00:00Z/2100-01-01T00:00:00Z` (release notes: "A naive date or
  time is now read as UTC, not the machine's local time"). So, under 1.4, a
  measurement within a few hours of a user's `--start-date` or `--end-date`
  could fall in or out of the CSV depending on the time zone of the computer
  running the CLI. Daily values are unaffected: the `daily` service takes dates
  only, and their URL did not change.
- **1.5's other changes do not reach the CLI.** It removes `dataretrieval.nwis`,
  which nothing in `src/` or `tests/` imports. List filters, `".."` range ends,
  time-zone codes and `wqp` values are not used by the CLI's calls. The CLI's
  one list, `time=[start, end]`, is a range, and 1.5 still sends it as one
  (`start/end` in the URL). The fix for a column's type varying with paging
  changed no column type here.
- **The 1.3 and 1.4 runs repeat 2026-12-02's results**, apart from the bbox
  row count above: the same column diff, warnings, construction-date outcomes
  (214 values) and agreement with the reference shapefile (168 of 168).

## 2026-12-09: which baseline, and why the reference differs

Task 3.3 found that `dist/outputs/` (commit 2b11fba, 2026-05-27) does not
match what v0.1.0 (tag 11dbb4a, 2026-09-23) writes. Anthony chose v0.1.0's
behaviour as the baseline for Tasks 3.4 and 3.6, not `dist/outputs/`. Task 3.6
compares three sets: `dist/outputs/`, v0.1.0 run today, and this branch run
today.

The reasons for each difference, from the specs, the closed issues
(#2, #3, #9 and #11) and the Toolbox team's email thread of June 2026:

- **Header quoting: intentional, and asked for by the Toolbox team.** v0.1.0
  force-quotes `site_no`, `Description`, `Site number`, `Station name` and
  `HUC code` in the discharge and daily headers, and the ID and code fields in
  the periodic header. The reference predates this. The Toolbox failed to
  import the discharge CSV for station 04193500 until the station name was
  quoted. Sources: spec `2026-06-17-csv-import-retry-robustness-design.md`,
  commit 986246e, and email from 2026-06-10 to 06-17.
- **Categorical dtypes: intentional, with no intended output change.** It is a
  memory optimisation. Its spec,
  `2026-06-17-categorical-dtype-optimization-design.md`, says quoting and the
  output schema stay as they are. 2ba58bc fixed the crash it caused in the
  Toolbox's first test.
- **Several `<function>` blocks in one `--xml`: intentional.** The Toolbox
  sends two per call. Commit ad683b5 handles them. This changes request
  handling, not output files.
- **Writing the CSV to a temporary file and then replacing it: intentional.**
  It stops a leftover CSV from a failed attempt from breaking a retry. The
  file content does not change. Source: the retry-robustness spec.
- **Latitude `32.0771388888889` became `32.077139`: a change at the source,
  not ours.** No source commit between 2b11fba and 11dbb4a touches `Latitude`
  (`git log -S"Latitude"`), and 1.3 and 1.5 both return
  `POINT (-82.1765 32.077139)` today.
- **Extra periodic body columns: allowed by the design, but never approved
  individually.** The periodic body code is the same in 2b11fba and 11dbb4a.
  It writes the preferred columns first, then every other column the API
  returns, except an excluded set. Spec
  `2026-04-29-periodic-csv-rdb-inspired-design.md` allows "other useful
  periodic measurement fields … if they are true API fields". So when the
  service added `reading_type`, `year`, `month`, `day`
  and `time_of_day`, v0.1.0 passed them through. Issue #9 ("wait for Paul
  Duda's guidance") was closed without recorded guidance.

v0.1.0 is, apart from renames, the build the Toolbox team tested end to end
on 2026-06-30: HUCs 03130010 and 04100009, all three data types, with no
issues reported. Every source commit after ad683b5 (2026-06-29) and up to the
tag is a rename or a cleanup (ca1e104, 55a7d98, 8571408).

What this changes from the 2026-12-02 section:

- **Periodic body columns become a question for Paul,** not a settled
  decision. Writing "the reference's 16 in order" (above) would now drop
  columns that v0.1.0 writes today. Measure what v0.1.0 actually writes
  first. The question for Paul: does the Toolbox read the periodic body by
  column name or by position? If by name, passthrough is harmless. If by
  position, a fixed list is needed, and the service can add columns at any
  time. *Answered 2026-12-10, below: by name.*
- Field-measurement `time` and `construction_date` are new with v1. Nothing
  in the specs, issues or email covers their format, so the 2026-12-02
  decisions stand.

## 2026-12-09: v0.1.0 run today, against the reference and this branch

The six README Commands-table invocations were run twice, into a scratch
folder outside the repo: once with v0.1.0 (tag `11dbb4a`, a temporary
detached worktree, removed afterwards) on dataretrieval 1.3, and once with
this branch (`62fb8e2`) on 1.5 from the lock. No API key was in effect.

v0.1.0 has no lock file, so its environment was pinned to this branch's lock
for everything except dataretrieval:

```sh
pixi exec --spec "dataretrieval==1.3.*" --spec "python=3.12" \
  --spec "pandas==3.1.1" --spec "geopandas-base==1.2.0" --spec pyproj \
  --spec "pyshp==3.1.6" \
  -- env PYTHONNOUSERSITE=1 PYTHONPATH=<worktree>/src python -c \
  'import sys; from hydrologic_toolbox_data_retrieval_cli.app import main; sys.exit(main())' ...
```

That resolved dataretrieval 1.3.0, pandas 3.1.1, geopandas 1.2.0, pyshp
3.1.6, pyproj 3.8.0 and shapely 2.2.0 (printed from the environment).
`run_six.sh <outdir> <launcher...>` runs the six commands. The branch's
launcher was `pixi run -e default hydrotoolbox-dataretrieval`. All twelve
commands exited 0. The branch wrote nothing to stderr beyond its progress
lines. `compare_outputs.py` (renamed `describe_differences.py` on 2026-12-09,
when Task 3.6's comparator took the name) compares two sets, run with
`pixi run -e default python -I compare_outputs.py <a> <b> <label-a> <label-b>`;
its outputs are `compare_ref_vs_v010.out` and `compare_v010_vs_branch.out`.

Not reproduced: the exe committed at the tag bundles dataretrieval **1.1.2**
on Python 3.14 (`git ls-tree -r --name-only 11dbb4a`, the `.dist-info`
folders and `python314.dll` under
`dist/hydrologic_toolbox_data_retrieval_cli/`).
So "what the Toolbox runs" is v0.1.0's code on 1.1.2. This run used 1.3, as
planned.

### Reference (`dist/outputs/`) against v0.1.0 today

The same 23 files in both. `.cpg`, `.prj` and `.shx` files are identical.

- **Shapefiles: no schema change.** All four keep the same 30 fields, types
  and widths, and the same record counts (58, 58, 4, 168). Values differ only
  in the latitude at 02225500 (`32.07713889` → `32.077139`, in `dec_lat_va`
  and the point), as the section above found. Every `.dbf` differs from the
  reference in two bytes: the header's last-update date (bytes 1–3,
  `7e0504`/`7e041d` in the reference, `7e0c09` today).
- **Discharge and daily CSVs.** Line 2 differs by the header quoting and the
  latitude, as expected. Column names are the same. Body rows: 34,357 against
  34,133 (discharge) and 15,426 against 15,202 (daily); today's files run to
  2026-12-08. Some recent rows changed approval status or value at the
  source, for example 2026-01-12 at the daily site, `Provisional` →
  `Approved`.
- **Periodic CSV.** Line 2 differs by the quoting only. 245 rows in both. The
  body has 21 columns, not 16: `reading_type` after
  `field_measurements_series_id`, then `year`, `month`, `day` and
  `time_of_day` before `field_measurement_id`. Every row differs, because the
  service has reissued `field_measurements_series_id`, `field_measurement_id`
  and `last_modified` since 2026-05-27. `time` is unchanged
  (`1989-10-25T12:00:00+00:00`).

### v0.1.0 today against this branch today

Discharge and daily CSVs, and both discharge shapefiles, are **byte-identical**.
Three files differ, all in ways Task 3.4 is planned to handle:

- **Periodic CSV, line 2:** `construction_date` is `19890921`; v0.1.0 writes
  `1989-09-21`.
- **Periodic CSV, body:** `time` is a date (`1989-10-25`) where v0.1.0 writes
  `1989-10-25T12:00:00+00:00` (C49's rebuild). The branch writes 22 columns:
  v0.1.0's 21 plus `sublocation_identifier`, before `field_measurement_id`,
  null in all 245 rows. Non-null counts in both: `reading_type`, `year`,
  `month`, `day` 245; `time_of_day` 75.
- **`daily.shp` and `periodic.shp`:** `constructi` is `C` width 8 holding raw
  strings (`19550101`, `197411`) where v0.1.0 writes width 10
  (`1955-01-01`, blank for month precision). 4 of 4 and 146 of 168 records
  differ. No other field or geometry differs.

So, under C61, the contract baseline for the periodic body is v0.1.0's 21
columns, and Task 3.4's open question is only `sublocation_identifier`.

### v0.1.0 on dataretrieval 1.1.2, the version its exe bundles

Rerun the same day with the same launcher, `dataretrieval==1.1.2` in place of
`1.3.*`, all other pins unchanged (python 3.12.16, not the exe's 3.14). The
conda build of 1.1.2 reports `__version__` and its package metadata as
`0.0.0`; the environment's `conda-meta` record is
`dataretrieval-1.1.2-pyhd8ed1ab_0.json`. All six commands exited 0.

All 23 files are **byte-identical** to the 1.3 run (`cmp`, file by file). So
the 1.3 run stands as the v0.1.0 baseline, and the comparison with this
branch above holds for the version the Toolbox runs.

## 2026-12-09: what the periodic CSV's newer columns mean

A desk check, asked while wording the question to Paul (issue #22). Markers
as in the `research` skill: `[V]` checked against an opened source or a
probe run here, `[I]` inferred, `[U]` not checked.

Definitions, from the service's own schema: the `field-measurements`
queryables, fetched raw today from

```text
https://api.waterdata.usgs.gov/ogcapi/{v0,v1}/collections/field-measurements/queryables?f=json
```

v1 has 63 fields and v0 has 62; `sublocation_identifier` is the one v1 adds
`[V]`.

| Field | USGS description (v1 queryables, verbatim) |
| --- | --- |
| `sublocation_identifier` | "An optional human-readable identifier used to specify where measurements are recorded at a monitoring location." |
| `reading_type` | "Distinguishes field-measurement readings from measurements. Readings have a value of ReferencePrimary; measurements are Discharge or MeanGageHeight." |
| `year` | "The calendar year the field measurement was taken." |
| `month` | "The calendar month the field measurement was taken. If null, the month is unknown." |
| `day` | "The day of the month the field measurement was taken. If null, the day is unknown." |
| `time_of_day` | "The time of day the field measurement was taken. If null, the time of day is unknown." |

dataretrieval's docstrings repeat these
(`dataretrieval/waterdata/measurements.py` at `v1.5.0` and at `origin/main`
`39ae38f3`, unchanged between them), and so does the published reference page,
`https://doi-usgs.github.io/dataretrieval-python/reference/waterdata.html`
`[V]`. Its `sublocation_identifier` text instead gives the examples
`"Primary"`, `"Backup"` and `"HWM"`; those examples appear in no USGS source
read here `[U]`.

Why they exist:

- **`year`, `month`, `day`, `time_of_day`:** USGS's v1 release post
  ("Announcing V1 of the WDFN APIs", waterdata.usgs.gov/blog/api-v1-release,
  posted 2026-09-04, updated 2026-10-17; read through a web-fetch subagent,
  quotes checked by it, not by `curl`) says field-measurement times are not
  always known to the second (old hand-written sheets), so, as for peak flows,
  the date parts go in separate fields, null when unknown, and v1's `time`
  becomes a UTC date `[V]`. The post says v0 already had these four fields
  `[V]`. They are absent from the 2026-05-27 reference CSV, so the service
  added them to v0 between then and v0.1.0's run today `[I]`.
- **`reading_type`:** no rationale found in the release post, the migration
  guide or dataretrieval's NEWS and release notes. It separates readings
  (`ReferencePrimary`, which every row at 410947071344803 carries) from
  discharge and gage-height measurements `[V]`.
- **`sublocation_identifier`:** no rationale published. dataretrieval PR #436
  (merged 2026-10-07) records only that its live tests found the field on
  `field-measurements-metadata` by 2026-09-30 and on `field-measurements` by
  2026-10-03 `[V]`. The release notes for 1.4.0 and 1.5.0
  (`gh api repos/DOI-USGS/dataretrieval-python/releases`) list the parameter
  additions only `[V]`.

What `sublocation_identifier` holds in practice: two v1 queries with the
filter `sublocation_identifier IS NOT NULL` (cql-text, `limit=500`, properties
only):

- **All parameters:** 500 rows from 244 sites, all `ReferencePrimary`
  readings of gage height (`00065`). Most common values: `UPSTREAM` 30,
  `DOWNSTREAM` 21, `Primary` 15, `Discontinued` 14, `Downstream` 12,
  `PRIMARY` 10, `HEADWATER` 10, `PUBLISHED DOWNSTREAM` 10 `[V]`. Free text,
  in no fixed case or vocabulary.
- **`parameter_code = '72019'`:** 57 rows from 6 sites: `Piezometer 2` 22,
  `Piezometer 3` 16, `Water Well` 14, and four others `[V]`.

So it names which gage or which well/piezometer at a site took the reading
`[I]`. For groundwater it is rare: 57 rows across the whole service against
the probe's 12,608 rows in one bbox `[I]`. It is null in all 245 rows at
410947071344803 `[V]`.

## 2026-12-09: Task 3.4 fixtures

Captured with the locked dataretrieval 1.5.0 (ruling C53), pandas 3.1.1,
Python 3.12.16, no API key in effect:

```sh
pixi run -e default python examples/sandbox/dataretrieval_1_4/probe.py --save-fixtures
```

It made the probe's usual calls (13 v1, 3 v0), twice: the first run saved
each frame's first 20 rows, and those rows do not join. In the bbox, the
first 20 field-measurement rows are all at the surface site 02225500, so the
`gw_periodic` station frame came out empty. The probe now picks the
station-discovery fixtures so that they join (`_fixture_frames`):

- **Candidate frames** (`bbox_locations_gw`, `bbox_locations_st`): rows whose
  site is in the qualifying frame, sorted by site, at most 5 per
  `construction_date` precision (8, 6 and 4 digits, and missing). The GW
  fixture has 5 of each.
- **Qualifying frames** (`bbox_field_measurements`,
  `bbox_ts_metadata_00060`): one row per selected site, plus one row for a
  site that is not a candidate. That row cannot show the join filtering
  anything, because the join keeps candidates: the test that it drops an
  unmeasured candidate adds one in the test itself (found by the Task 3.4
  review).

It also writes `dtypes.json`, each frame's dtypes as captured. The test
loader restores them from there, and a test checks that it does. Typing
them by hand in the test would have to track 13 frames, where the same
column is `str` in one frame and `object` (all null) in another.

Committed: the 10 CSVs `tests/test_v1_outputs.py` reads, and `dtypes.json`
whole. `bbox_locations_st`, `bbox_ts_metadata_00060` and
`bbox_ts_metadata_all` are not read by any test and were not committed; a
rerun writes them again, and `dtypes.json` keeps their entries. A rerun is
not reproducible: the service reissues ids and adds rows, so the selected
sites and values drift, and the tests' expected literals would need
rechecking against a new v0.1.0 run.

The expected `construction_date` values in the shapefile test come from
`dist/outputs/create_new_project_periodic_bbox/periodic.shp`. Its record
values are identical to v0.1.0's today (above): `19660412` → `1966-04-12`,
`1969` → `1969-01-01`, `197411` → blank, missing → blank.

## 2026-12-09 regeneration

Task 3.6. Two scripts, in `scripts/` because a test imports the comparator
and both serve every later regeneration (first written in this folder, moved
the same day):

- `regenerate_outputs.py [out_root]` runs the six README Commands-table rows
  through `python -m hydrotoolbox_dataretrieval`, into the git-ignored
  `examples/outputs/regenerated/` by default. This run wrote to this folder's
  `regenerated/`, since deleted.
- `compare_outputs.py <reference_root> <new_root>` applies the contract rule
  and exits 1 on a format difference. Its docstring gives the rule. Body rows
  are matched by date, and a value whose shape changes on a shared date
  (digit runs as `9`, letter runs as `a`) counts as format. So a change like
  the periodic `time` one Task 3.4 fixed (`9-9-9a9:9:9+9:9` → `9-9-9`) fails
  instead of passing as 245 new rows. `tests/test_compare_outputs.py` covers
  it. The earlier free-form script is now `describe_differences.py`.

Three sets were compared, as ruling C61 planned. All runs were made between
02:16 and 02:18 UTC on 2026-12-10, with no API key in effect:

- **This branch** (`9cf25e2`, dataretrieval 1.5.0 from the lock):
  `regenerate_outputs.py`. All six rows exited 0.
- **v0.1.0 today**: a temporary detached worktree at `11dbb4a` (since
  removed), `run_six.sh` with the `pixi exec` launcher above
  (dataretrieval 1.3). All six rows exited 0.
- **`dist/outputs/`**, the 2026-05-27 reference.

Results:

| Reference → new | Format differences | Exit |
| --- | --- | --- |
| v0.1.0 today → branch | 0 | 0 |
| `dist/outputs` → branch | 4 | 1 |
| `dist/outputs` → v0.1.0 today | 4 | 1 |

**v0.1.0 today against this branch:** all 23 files are byte-identical
(`cmp`, file by file), so the four differences found on 2026-12-09 are gone.
The comparator reports no value differences either. Records: 34,357
(discharge), 15,427 (daily), 245 (periodic); 58, 58, 4 and 168 shapefile
records.

**`dist/outputs` against this branch:** the report is line for line the
same as `dist/outputs` against v0.1.0 today. So every difference from the
reference is v0.1.0's own behaviour or a change at the source, as the
2026-12-09 sections above found. None is new in this round:

- **Format, v0.1.0's behaviour:** header line 2 of all three CSVs, because of
  the header quoting from 986246e. The discharge line also carries the source
  latitude change below. The periodic CSV has 21 body columns where the
  reference has 16: the service added `reading_type`, `year`, `month`, `day`
  and `time_of_day`, and v0.1.0 passes them through.
- **Data, changed at source:**
  - More records, because today's series run to 2026-12-08:
    discharge 34,133 → 34,357, daily 15,202 → 15,427.
  - The daily CSV has 107 shared dates, 2026-01-12 to 2026-04-28, where only
    the approval status changed (`Provisional` → `Approved`).
  - The discharge CSV has 8 shared dates, 2026-02-05 to 2026-04-28, with a
    revised value, one of which also has a revised qualifier.
  - In both discharge shapefiles, one site (02225500) has `dec_lat_va`
    `32.07713889` → `32.077139`, the latitude change at the source.

The reports are `regeneration_v010_vs_branch.out` and
`regeneration_ref_vs_branch.out`; each ends with its exit code. They were
written before the comparator's `shared dates` line was renamed
`shared rows`, the same count.

`pixi run test-live` (11 tests, against v1, no key): 11 passed, exit 0. No
live test needed a change.

So no format difference sends work back to Task 3.4, and the CHANGELOG's
Breaking section gets nothing from the outputs. The `dist/outputs` refresh
waits for Paul Duda's sign-off (spec B.2).

## 2026-12-09: checklist capture and line endings

**Checklist capture.** Every response in `docs/toolbox-test-checklist.md` came
from `checklist_capture.py`, run once through this branch's CLI
(`pixi run -e default cli`) between 02:26 and 02:28 UTC on 2026-12-10, with
no API key in effect: nine requests and the `--debug` key-state check, about
20 API requests. All exit codes were as expected: 0 for the seven valid
requests, and 1 for the two invalid ones and for the key-state check, whose
request is deliberately broken. The capture's key state is `none`, as it
should be for a run with no key; the checklist expects `embedded` from the
exe under test, which is built with the key. `checklist_capture.json` holds each
request's XML, exit code, stdout and stderr, and the record count and first
and last rows of each written file, with the save folder replaced by
`<SaveIn root>`. In the README's projected example region: 258 discharge,
48 `gw_daily` and 365 `gw_periodic` stations. The add-data CSVs had 34,357,
15,427 and 245 rows; the `gw_daily` series had gained a 2026-12-09 value
since the regeneration ten minutes earlier.

**Line endings.** The group-3 review led to a line-ending check in
`scripts/compare_outputs.py`, which then reported a difference between
`dist/outputs` and both v0.1.0 today and this branch. The CLI writes the two
`#` header lines with LF and the column line and body with CRLF
(`csv.writer`'s default line terminator, the file opened with
`newline=""`), in v0.1.0 and on this branch alike: in `v0.1.0 today`'s
`discharge_02225500.csv`, 34,358 of 34,360 lines end in CRLF. The committed
`dist/outputs` CSVs have LF only, because `.gitattributes` sets
`* text=auto`, which normalized them on commit (`git ls-files --eol` shows
`i/lf`). So the repo's reference could not hold the exe's bytes.
`.gitattributes` now sets `dist/outputs/** -text`, which changes no file
today and keeps the CRLFs when the outputs are refreshed. Until then,
`compare_outputs.py dist/outputs <new>` also reports `line endings differ`
for each of the three CSVs: seven format differences where the
regeneration above reported four. The comparison with v0.1.0 today is
unchanged (0).

## 2026-12-10: Paul Duda on how the Toolbox reads the periodic CSV

Paul answered on issue #22 (comment 7590675271, 2026-12-10 15:14 UTC): the
Toolbox identifies its critical fields by name, `time`, `value`,
`parameter_code` and `unit_of_measure`, and stores any other columns with the
data. So passing new columns through would be harmless, and a fixed column
list is not needed.

Ruling C63, which leaves out the all-null `sublocation_identifier` to keep
v0.1.0's 21 columns, stays: it keeps this branch's files byte-identical to
v0.1.0's, which is simpler to check and to explain, and the column was empty
in all 245 rows. If the service starts filling it, letting it through is a
one-line change in `exports.py`.

His answer names only periodic fields. The discharge and daily CSVs use
`Time`, `Daily values`, `Approval status` and `Qualifier`, unchanged since
v0.1.0 and byte-identical on this branch, so how the Toolbox reads them is
left as an open question in the checklist, not a risk to this round.
