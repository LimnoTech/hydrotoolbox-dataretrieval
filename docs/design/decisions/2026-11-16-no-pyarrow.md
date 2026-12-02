# No pyarrow

Decided 2026-11-16 by Anthony Aufdenkampe at the group 1 gate of the
dataretrieval 1.4 round (spec amendment, item 4, in
[the round's spec](../specs/2026-11-03-dataretrieval-1-4-examples-agents-design.md)).

## Rule, enforcement and evidence

- **No pyarrow.** This repo is exempt from LimnoTech's rule that pandas implies
  pyarrow, and `test_pyarrow_is_not_locked` in `tests/test_package_section.py`
  enforces it. A future need for pyarrow must delete that test deliberately.
  LimnoTech's packaging audit FAILs its two pyarrow checks here; that is known
  and accepted. The evidence:
  - Windows runner, CI run 43934501943, `build-exe` job, rows written by
    `scripts/measure_bundle.py` to the job summary: the zipped bundle grew 296.5
    → 320.4 MB (+23.9 MB) and `--help` 0.47 → 0.51 s (+0.04 s). Both builds
    predate the lean bundle (see
    [the bundle-size decision](2026-11-16-bundle-size.md)); the difference is
    what pyarrow costs.
  - macOS, pandas 3.1.1: a one-off local measurement on 2026-11-16, with no
    committed script. A CSV of 34k rows: memory 11.5 → 4.1 MB, `read_csv` 10.9 →
    3.2 ms, `to_csv` 32 → 33 ms. The OGC JSON path, on 34k synthetic features:
    `json.loads` unchanged, `GeoDataFrame.from_features` 107 → 115 ms,
    `json_normalize` 52 → 57 ms, memory 16.2 → 6.5 MB.
  - pandas 3 keeps the C engine for `read_csv`; only string storage changes.
    dataretrieval 1.3 and 1.4 never use pyarrow, and the CLI calls only their
    OGC JSON functions. So pyarrow would make the CLI's table building slower
    and its bundle bigger, to save a few MB of memory.

## Cost if wrong

If a later dataretrieval or pandas release makes pyarrow pay for itself here,
the CLI misses that gain until someone re-measures. Adding pyarrow back means
deleting `test_pyarrow_is_not_locked` on purpose and repeating the bundle and
timing measurements above.
