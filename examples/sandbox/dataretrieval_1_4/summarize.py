"""Summarize probe.out: what changed between dataretrieval 1.3 and 1.4.

Offline: reads the captured ``probe.out`` and the committed reference
shapefile, and makes no requests. Runs in the repo's pixi environment (pyshp).

    python summarize.py [probe.out] > summary.out
"""

from __future__ import annotations

import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

PAIR = re.compile(r"^  construction_date pair: (\S+) '(.*)'$")
WARNING = re.compile(r"^  (\w+Warning): (.*)$")
REPO = Path(__file__).resolve().parents[3]


def _sections(text):
    """Return {label: section text} for the per-call sections of one run."""
    sections = {}
    for chunk in text.split("\n### ")[1:]:
        label = chunk.split(":", 1)[0]
        sections.setdefault(label, chunk)
    return sections


def _columns(section):
    match = re.search(r"columns and dtypes:\n((?:  .*\n)+)", section)
    if not match:
        return {}
    pairs = (line.strip().rsplit(": ", 1) for line in match.group(1).splitlines())
    return dict(pairs)


def _pairs(section):
    return dict(
        match.groups() for line in section.splitlines() if (match := PAIR.match(line))
    )


def _warnings(section):
    return [
        match.groups()
        for line in section.splitlines()
        if (match := WARNING.match(line))
    ]


def _print_column_diff(old, new):
    for label, section in old.items():
        if label.startswith("v0 request"):
            continue
        before, after = _columns(section), _columns(new.get(label, ""))
        order_kept = [c for c in before if c in after] == [
            c for c in after if c in before
        ]
        print(
            f"{label}: {len(before)} -> {len(after)} columns, "
            f"shared order kept: {order_kept}"
        )
        for column, dtype in before.items():
            if column not in after:
                print(f"  - {column} ({dtype})")
            elif after[column] != dtype:
                print(f"  ~ {column}: {dtype} -> {after[column]}")
        for column, dtype in after.items():
            if column not in before:
                print(f"  + {column} ({dtype})")


def _print_warnings(old, new):
    for version, sections in (("1.3", old), ("1.4", new)):
        counts = Counter(
            (label, category, message[:60])
            for label, section in sections.items()
            for category, message in _warnings(section)
        )
        print(f"{version}: {sum(counts.values())} warnings")
        for (label, category, message), count in sorted(counts.items()):
            print(f"  {label}: {count} x {category}: {message}...")


def _classify(raw, under_13):
    """Name what 1.3 made of one raw construction_date string."""
    if under_13 is None:
        return "missing (NaT)"
    digits = under_13[:10].replace("-", "")
    if digits == raw:
        return "the same date"
    # 1969 -> 19690101, 197411 -> 19741101
    if len(raw) in (4, 6) and digits == raw + "0101"[len(raw) - 4 :]:
        return "padded to the first of the year or month"
    return "a different date"


def _print_construction_dates(old, new):
    for label, section in new.items():
        raw = _pairs(section)
        if not raw:
            continue
        parsed = _pairs(old.get(label, ""))
        outcomes = defaultdict(Counter)
        examples = {}
        for site, value in raw.items():
            under_13 = parsed.get(site)
            shape = _classify(value, under_13)
            outcomes[len(value)][shape] += 1
            examples.setdefault((len(value), shape), (site, value, under_13))
        print(f"{label}: {len(raw)} non-null under 1.4, {len(parsed)} under 1.3")
        for length in sorted(outcomes):
            for shape, count in sorted(outcomes[length].items()):
                site, value, under_13 = examples[(length, shape)]
                print(
                    f"  {length}-digit -> 1.3 {shape}: {count}"
                    f" (e.g. {site} {value!r} -> {under_13!r})"
                )


def _print_reference_shapefile(old, new):
    """Compare dist/outputs' periodic.shp constructi with 1.3's and 1.4's values."""
    import shapefile  # pyshp, from the repo's pixi environment

    path = REPO / "dist/outputs/create_new_project_periodic_bbox/periodic.shp"
    reader = shapefile.Reader(str(path))
    names = [field[0] for field in reader.fields[1:]]
    spec = next(field for field in reader.fields[1:] if field[0] == "constructi")
    site, value = names.index("site_no"), names.index("constructi")
    reference = {f"USGS-{rec[site]}": rec[value] for rec in reader.records()}
    parsed = _pairs(old["bbox_locations_gw"])
    raw = _pairs(new["bbox_locations_gw"])
    print(f"{path.relative_to(REPO)}: {len(reference)} records, constructi {spec}")
    outcomes = Counter()
    for site_id, written in sorted(reference.items()):
        under_13 = (parsed.get(site_id) or "")[:10]
        key = (len(raw.get(site_id, "")), written == under_13)
        outcomes[key] += 1
        if written != under_13:
            print(f"  differs: {site_id} reference {written!r}, 1.3 {under_13!r}")
    for (length, same), count in sorted(outcomes.items()):
        agree = "equals" if same else "differs from"
        print(f"  raw length {length}: reference {agree} 1.3's date: {count}")


def main(argv=None):
    """Print the summary of the probe.out named in argv (default: beside me)."""
    argv = sys.argv[1:] if argv is None else argv
    path = Path(argv[0]) if argv else Path(__file__).with_name("probe.out")
    run_13, run_14 = path.read_text(encoding="utf-8").split("## dataretrieval 1.4", 1)
    old, new = _sections(run_13), _sections(run_14)
    print(f"# Summary of {path.name}\n")
    print("## Columns and dtypes, 1.3 -> 1.4\n")
    _print_column_diff(old, new)
    print("\n## Warnings caught\n")
    _print_warnings(old, new)
    print("\n## construction_date: 1.4's raw string vs what 1.3 parsed\n")
    _print_construction_dates(old, new)
    print("\n## construction_date in the committed reference shapefile\n")
    _print_reference_shapefile(old, new)
    return 0


if __name__ == "__main__":
    sys.exit(main())
