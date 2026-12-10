"""Compare two output trees under the contract rule; exit 1 on a format difference.

    python compare_outputs.py <reference_root> <new_root>

Format differences fail; they are the Toolbox contract:

- the set of file names;
- CSV header lines, the column-name line, and the *shape* of each value on a
  date present in both files (digit runs read as ``9``, letter runs as ``a``,
  so ``1989-10-25T12:00:00+00:00`` is ``9-9-9a9:9:9+9:9``);
- shapefile geometry type, and field names, types, widths and decimals;
- ``.prj`` and ``.cpg`` text.

Data differences are reported, never failed: record counts, and values that
changed on a shared date (or a shared ``site_no`` in a shapefile) without
changing shape, as when the source revises a value or an approval status. A
blank cell on one side is data, not format.

Body rows are matched by date (the first 10 characters of the first column,
numbered within a date), not by the whole time value, so a change of time
format on a shared date is caught as format instead of passing as new rows.
"""

from __future__ import annotations

import argparse
import csv
import io
import re
import sys
from collections import Counter
from pathlib import Path

import shapefile

# Compared through the .shp reader (which opens the .dbf and .shx with it).
_SHAPEFILE_PARTS = {".dbf", ".shx"}
_TEXT_SUFFIXES = {".prj", ".cpg"}
_IGNORED_NAMES = {".DS_Store"}


class Report:
    """Collects report lines and counts the format differences among them."""

    def __init__(self):
        self.lines = []
        self.format_differences = 0

    def format(self, message):
        """Record a format difference: the run will exit 1."""
        self.format_differences += 1
        self.lines.append(f"FORMAT {message}")

    def note(self, message):
        """Record information that is not a failure."""
        self.lines.append(f"       {message}")


def shape(text):
    """Return the format of one CSV cell: digit runs → 9, letter runs → a.

    A number's sign is data, not format, so ``-1740.0`` and ``1740.0`` match.
    """
    if text.startswith("["):
        return "[list]"
    if re.fullmatch(r"-[0-9]+(\.[0-9]+)?", text):
        text = text[1:]
    return re.sub(r"[0-9]+", "9", re.sub(r"[A-Za-z]+", "a", text))


def _files(root):
    return {
        path.relative_to(root).as_posix()
        for path in root.rglob("*")
        if path.is_file() and path.name not in _IGNORED_NAMES
    }


def _split_csv(path):
    # Decoded without newline translation and read through csv, so a quoted
    # cell keeps its line break, whatever the break is.
    stream = io.StringIO(path.read_bytes().decode("utf-8"), newline="")
    header = []
    while True:
        start = stream.tell()
        line = stream.readline()
        if not line.startswith("#"):
            stream.seek(start)
            break
        header.append(line.rstrip("\r\n"))
    columns = stream.readline().rstrip("\r\n")
    return header, columns, list(csv.reader(stream))


def _line_endings(path):
    """Return the endings of the ``#`` lines and the column line, then the body's set.

    The exe writes LF after the ``#`` lines and CRLF after the rest; a file
    converted by git or an editor differs in one part or the other.
    """
    lines = path.read_bytes().split(b"\n")[:-1]
    endings = [b"CRLF" if line.endswith(b"\r") else b"LF" for line in lines]
    # The ``#`` lines and the column line after them.
    head = next(
        (n for n, line in enumerate(lines) if not line.startswith(b"#")), len(lines)
    ) + 1
    return tuple(endings[:head]), frozenset(endings[head:])


def _keyed_rows(rows):
    """Return {(date, n): row}: the n-th row on each date, by first column."""
    seen = Counter()
    keyed = {}
    for row in rows:
        date = row[0][:10] if row else ""
        keyed[(date, seen[date])] = row
        seen[date] += 1
    return keyed


def _compare_header(rel, ref_header, new_header, report):
    if len(ref_header) != len(new_header):
        report.format(f"{rel}: header lines: {len(ref_header)} -> {len(new_header)}")
    for number, (ref_line, new_line) in enumerate(
        zip(ref_header, new_header, strict=False), start=1
    ):
        if ref_line != new_line:
            report.format(f"{rel}: header line {number} differs")
            report.note(f"  reference: {ref_line}")
            report.note(f"  new:       {new_line}")


def _compare_row(rel, date, names, rows, report, reported, filled):
    """Compare one shared row; return True if a value changed without its shape.

    ``reported`` holds the positions of columns already reported as format
    differences; ``filled`` gathers ``(side, position)`` for every non-blank
    cell. Positions, not names, so a repeated column name hides nothing.
    """
    ref_row, new_row = rows
    value_changed = False
    for index, name in enumerate(names):
        ref_cell = ref_row[index] if index < len(ref_row) else ""
        new_cell = new_row[index] if index < len(new_row) else ""
        if ref_cell:
            filled.add(("reference", index))
        if new_cell:
            filled.add(("new", index))
        if ref_cell == new_cell:
            continue
        if ref_cell and new_cell and shape(ref_cell) != shape(new_cell):
            if index not in reported:
                reported.add(index)
                report.format(
                    f"{rel}: column {name}: format differs on {date}: "
                    f"'{shape(ref_cell)}' -> '{shape(new_cell)}'"
                )
        else:
            value_changed = True
    return value_changed


_UNIT = {"column": "row", "field": "site"}


def _blank_columns(rel, names, filled, what, report):
    """Fail a column filled in the reference and blank on every shared row."""
    for index, name in enumerate(names):
        if ("reference", index) in filled and ("new", index) not in filled:
            report.format(f"{rel}: {what} {name}: blank on every shared {_UNIT[what]}")


def _check_row_lengths(rel, names, side, rows, report):
    """Fail the first row on one side whose cell count differs from the columns."""
    for number, row in enumerate(rows, start=1):
        if len(row) != len(names):
            where = row[0][:10] if row else "blank"
            report.format(
                f"{rel}: {side} row {number} ({where}) has {len(row)} cells, "
                f"not {len(names)}"
            )
            return


def compare_csv(rel, reference, new, report):
    """Compare one CSV: header and column lines exactly, rows by date."""
    if _line_endings(reference) != _line_endings(new):
        report.format(f"{rel}: line endings differ")
    ref_header, ref_columns, ref_rows = _split_csv(reference)
    new_header, new_columns, new_rows = _split_csv(new)
    _compare_header(rel, ref_header, new_header, report)

    report.note(f"{rel}: records: {len(ref_rows)} -> {len(new_rows)}")
    if ref_columns != new_columns:
        report.format(f"{rel}: column names differ")
        report.note(f"  reference: {ref_columns}")
        report.note(f"  new:       {new_columns}")
        return

    names = next(csv.reader([ref_columns]))
    _check_row_lengths(rel, names, "reference", ref_rows, report)
    _check_row_lengths(rel, names, "new", new_rows, report)
    ref_keyed, new_keyed = _keyed_rows(ref_rows), _keyed_rows(new_rows)
    shared = [key for key in ref_keyed if key in new_keyed]
    if ref_rows and not shared:
        report.format(f"{rel}: no shared dates")
    reported, filled = set(), set()
    rows_with_value_changes = sum(
        _compare_row(
            rel,
            key[0],
            names,
            (ref_keyed[key], new_keyed[key]),
            report,
            reported,
            filled,
        )
        for key in shared
    )
    _blank_columns(rel, names, filled, "column", report)
    report.note(f"{rel}: shared rows: {len(shared)}")
    if rows_with_value_changes:
        report.note(f"{rel}: values differ on {rows_with_value_changes} shared row(s)")


def _field_text(field):
    # pyshp gives the type as a FieldType enum or a one-letter string.
    field_type = getattr(field.field_type, "name", field.field_type)
    return f"{field.name} {field_type} {field.size}"


def compare_shapefile(rel, reference, new, report):
    """Compare one shapefile: geometry type and fields exactly, records by site."""
    ref_reader = shapefile.Reader(str(reference))
    new_reader = shapefile.Reader(str(new))
    with ref_reader, new_reader:
        if ref_reader.shapeType != new_reader.shapeType:
            report.format(
                f"{rel}: geometry type: {ref_reader.shapeTypeName} -> "
                f"{new_reader.shapeTypeName}"
            )
        ref_fields, new_fields = ref_reader.fields[1:], new_reader.fields[1:]
        changed = [
            f"{_field_text(a)} -> {_field_text(b)}"
            for a, b in zip(ref_fields, new_fields, strict=False)
            if (a.name, a.field_type, a.size, a.decimal)
            != (b.name, b.field_type, b.size, b.decimal)
        ]
        if len(ref_fields) != len(new_fields):
            changed.append(f"{len(ref_fields)} fields -> {len(new_fields)} fields")
        if changed:
            report.format(f"{rel}: fields differ: {'; '.join(changed)}")

        ref_records, new_records = ref_reader.records(), new_reader.records()
        report.note(f"{rel}: records: {len(ref_records)} -> {len(new_records)}")
        if changed or "site_no" not in [f.name for f in ref_fields]:
            return
        ref_by_site = {record["site_no"]: list(record) for record in ref_records}
        new_by_site = {record["site_no"]: list(record) for record in new_records}
        shared = [site for site in ref_by_site if site in new_by_site]
        differing = sum(ref_by_site[s] != new_by_site[s] for s in shared)
        names = [f.name for f in ref_fields]
        filled = set()
        for site in shared:
            for index, (ref_value, new_value) in enumerate(
                zip(ref_by_site[site], new_by_site[site], strict=True)
            ):
                if ref_value not in ("", None):
                    filled.add(("reference", index))
                if new_value not in ("", None):
                    filled.add(("new", index))
        _blank_columns(rel, names, filled, "field", report)
        report.note(f"{rel}: shared sites: {len(shared)}")
        if differing:
            report.note(f"{rel}: values differ on {differing} shared site(s)")


def compare_trees(reference_root, new_root, report):
    """Compare every file in the two trees, by suffix."""
    ref_files, new_files = _files(reference_root), _files(new_root)
    for rel in sorted(ref_files - new_files):
        report.format(f"missing in new: {rel}")
    for rel in sorted(new_files - ref_files):
        report.format(f"only in new: {rel}")

    for rel in sorted(ref_files & new_files):
        reference, new = reference_root / rel, new_root / rel
        suffix = reference.suffix.lower()
        if suffix == ".csv":
            compare_csv(rel, reference, new, report)
        elif suffix == ".shp":
            compare_shapefile(rel, reference, new, report)
        elif suffix in _TEXT_SUFFIXES:
            if reference.read_bytes() != new.read_bytes():
                report.format(f"{rel}: text differs")
        elif suffix not in _SHAPEFILE_PARTS:
            report.note(f"{rel}: not compared")


def main(argv=None):
    """Print the report; return 1 on a format difference, 2 on a bad root, else 0."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("reference_root", type=Path)
    parser.add_argument("new_root", type=Path)
    args = parser.parse_args(argv)
    for root in (args.reference_root, args.new_root):
        if not root.is_dir() or not _files(root):
            print(f"not a directory with files: {root}")
            return 2

    report = Report()
    compare_trees(args.reference_root, args.new_root, report)
    for line in report.lines:
        print(line)
    print(f"format differences: {report.format_differences}")
    return 1 if report.format_differences else 0


if __name__ == "__main__":
    sys.exit(main())
