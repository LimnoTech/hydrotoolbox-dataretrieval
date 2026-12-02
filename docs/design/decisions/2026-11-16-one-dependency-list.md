# One runtime dependency list

Decided 2026-11-16 by Anthony Aufdenkampe at the group 1 gate of the
dataretrieval 1.4 round (spec amendment, item 3, in
[the round's spec](../specs/2026-11-03-dataretrieval-1-4-examples-agents-design.md)).

## Rule and enforcement

- **One runtime dependency list.** `[project.dependencies]` in `pyproject.toml`,
  in PyPI names, holds what `src/hydrotoolbox_dataretrieval` imports; there is
  no second list. The repo is a pixi-build source package that installs itself
  (`[tool.pixi.dependencies]`), and pixi-build-python maps the list to conda
  names for the package's record. `tests/test_package_section.py` checks every
  requirement reached that record in `pixi.lock`. Tool and notebook packages go
  in pixi features, in conda names. After a manifest change, or a pull that
  changes it, an existing environment can keep the old install; run
  `pixi reinstall -e <env> hydrotoolbox-dataretrieval` (see Gotchas).

- After a dependency change: `grep '^\s*- pypi:' pixi.lock | sort -u` prints
  nothing, because the repo installs itself as a conda source package and
  declares no PyPI-only package. In PowerShell:
  `Select-String '^\s*- pypi:' pixi.lock | Sort-Object Line -Unique`.

`pixi.lock` is generated; never edit it by hand. What CI runs, and when, is
under Gotchas.

## Cost if wrong

A dependency declared anywhere else is missing from the package's record, so
the exe build or a consumer's install lacks it; `tests/test_package_section.py`
fails first.
