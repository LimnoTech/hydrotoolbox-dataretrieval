# The Windows bundle is held at 250 MB

Decided 2026-11-16 by Anthony Aufdenkampe at the group 1 gate of the
dataretrieval 1.4 round (spec amendment, item 11, in
[the round's spec](../specs/2026-11-03-dataretrieval-1-4-examples-agents-design.md)).

## Rule, enforcement and evidence

- **The bundle is held at 250 MB zipped.** v0.1.0's zip was 243 MB. With the
  full `geopandas` stack and Intel MKL as the win-64 BLAS, group 1's first build
  was 296.5 MB (CI run 43934501943). `libblas` is pinned to its OpenBLAS build
  on win-64 (`[tool.pixi.target.win-64.dependencies]`), and
  `test_the_win_64_build_is_lean` checks the lock. The lean zip was 59.4 MB (CI
  run 44193301965's artifact, re-zipped with `shutil.make_archive`). CI fails
  the build above 250 MB via `scripts/measure_bundle.py --max-mb 250`.
  *Learned here.*

## Cost if wrong

250 MB is loose against today's 59.4 MB zip, so a large regression passes the
limit; `test_the_win_64_build_is_lean` catches the known one (MKL) in the lock.
An over-limit build fails before the artifact upload, so diagnosing one needs
a local or re-run build (ruling C25).
