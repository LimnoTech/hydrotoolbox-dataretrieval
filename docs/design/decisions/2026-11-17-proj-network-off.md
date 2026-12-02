# PROJ's network is off

Decided 2026-11-17 at the group 1 gate of the dataretrieval 1.4 round, from a
gate-review finding, and accepted by Anthony Aufdenkampe with the merge of
[PR #18](https://github.com/LimnoTech/hydrotoolbox-dataretrieval/pull/18).

## Rule, enforcement and evidence

**PROJ's network is off in every pixi environment.** conda-forge `proj`'s
activation script sets `PROJ_NETWORK=ON` unless `proj-data` is installed, so
`pixi run` used to fetch datum grids from cdn.proj.org, while the frozen exe
has no activation and runs with the network off. A live check on 2026-11-17
(macOS, no committed script) found shapefile coordinates differing by 0.2–0.5
m between the Python path and the exe, with the CSV and `.prj` byte-identical;
with `PROJ_NETWORK=OFF`, the Python path was byte-identical to the exe.
`[tool.pixi.activation.env]` sets it, and `tests/test_proj_network.py` checks
it on all three OSes in CI. Don't "fix" it by turning the network on: the
Toolbox never had it. *Learned here.*

## Cost if wrong

Contributors lose network datum grids in pixi runs, which the Toolbox never
had.
