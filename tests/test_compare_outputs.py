"""The output comparator: format differences fail, data differences are reported.

``scripts/compare_outputs.py``, imported by path. Its inputs here are copies
of ``dist/outputs`` folders, edited.
"""

from __future__ import annotations

import importlib.util
import re
import shutil
import types
from pathlib import Path

import pytest
import shapefile

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = PROJECT_ROOT / "scripts" / "compare_outputs.py"
OUTPUTS = PROJECT_ROOT / "dist" / "outputs"
DISCHARGE_CSV = "add_data_discharge/discharge_02225500.csv"
PERIODIC_CSV = "add_data_periodic/gw_periodic_410947071344803.csv"


def _load_main():
    spec = importlib.util.spec_from_file_location("compare_outputs", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.main


@pytest.fixture
def trees(tmp_path):
    """Return (reference root, new root), each a copy of the named folders."""

    def copy(*folders):
        roots = tmp_path / "reference", tmp_path / "new"
        for root in roots:
            for folder in folders:
                shutil.copytree(OUTPUTS / folder, root / folder)
        return roots

    return copy


def _compare(reference, new, capsys):
    status = _load_main()([str(reference), str(new)])
    return status, capsys.readouterr().out


def _edit_lines(path, edit):
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    path.write_text("".join(edit(lines)), encoding="utf-8")


def _body_rows(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    return len(lines) - 3  # two header lines and the column line


def test_identical_trees_pass(trees, capsys):
    """Two copies of the same outputs have no differences."""
    reference, new = trees("add_data_discharge", "create_new_project_periodic_bbox")

    status, report = _compare(reference, new, capsys)

    assert status == 0
    assert "format differences: 0" in report


def test_header_change_fails(trees, capsys):
    """Header line 2 is contract: any change to it fails."""
    reference, new = trees("add_data_discharge")

    def edit(lines):
        lines[1] = lines[1].replace("32.0771388888889", "32.077139")
        return lines

    _edit_lines(new / DISCHARGE_CSV, edit)

    status, report = _compare(reference, new, capsys)

    assert status == 1
    assert f"{DISCHARGE_CSV}: header line 2 differs" in report


def test_column_line_change_fails(trees, capsys):
    """The column-name line is contract."""
    reference, new = trees("add_data_discharge")

    def edit(lines):
        lines[2] = "Time,Daily values,Approval status\n"
        return lines

    _edit_lines(new / DISCHARGE_CSV, edit)

    status, report = _compare(reference, new, capsys)

    assert status == 1
    assert f"{DISCHARGE_CSV}: column names differ" in report


def test_extra_dates_reported_not_failed(trees, capsys):
    """Newer dates are data: counted, not failed."""
    reference, new = trees("add_data_discharge")
    n = _body_rows(reference / DISCHARGE_CSV)
    _edit_lines(
        new / DISCHARGE_CSV, lambda lines: [*lines, "2026-04-29,50.0,Provisional,\n"]
    )

    status, report = _compare(reference, new, capsys)

    assert status == 0
    assert f"{DISCHARGE_CSV}: records: {n} -> {n + 1}" in report


def test_value_change_on_a_shared_date_reported_not_failed(trees, capsys):
    """Data revised at the source (here an approval status) is not a format change."""
    reference, new = trees("add_data_discharge")

    def edit(lines):
        lines[-1] = lines[-1].replace("Provisional", "Approved")
        return lines

    _edit_lines(new / DISCHARGE_CSV, edit)

    status, report = _compare(reference, new, capsys)

    assert status == 0
    assert f"{DISCHARGE_CSV}: values differ on 1 shared row(s)" in report


def test_time_format_change_on_a_shared_date_fails(trees, capsys):
    """A date-only time where a timestamp was is caught, not read as a new row."""
    reference, new = trees("add_data_periodic")

    def edit(lines):
        lines[3] = lines[3].replace("1989-10-25T12:00:00+00:00", "1989-10-25", 1)
        return lines

    _edit_lines(new / PERIODIC_CSV, edit)

    status, report = _compare(reference, new, capsys)

    assert status == 1
    assert (
        f"{PERIODIC_CSV}: column time: format differs on 1989-10-25: "
        "'9-9-9a9:9:9+9:9' -> '9-9-9'"
    ) in report


def test_missing_file_fails(trees, capsys):
    """A file the reference has must exist in the new tree."""
    reference, new = trees("create_new_project_periodic_bbox")
    (new / "create_new_project_periodic_bbox" / "periodic.cpg").unlink()

    status, report = _compare(reference, new, capsys)

    assert status == 1
    assert "missing in new: create_new_project_periodic_bbox/periodic.cpg" in report


def test_prj_change_fails(trees, capsys):
    """The .prj text is contract, byte for byte."""
    reference, new = trees("create_new_project_periodic_bbox")
    prj = new / "create_new_project_periodic_bbox" / "periodic.prj"
    prj.write_text(prj.read_text(encoding="utf-8") + " ", encoding="utf-8")

    status, report = _compare(reference, new, capsys)

    assert status == 1
    assert "create_new_project_periodic_bbox/periodic.prj: text differs" in report


def _write_point_shapefile(path, width, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = shapefile.Writer(str(path), shapeType=shapefile.POINT)
    writer.field("site_no", "C", size=15)
    writer.field("constructi", "C", size=width)
    writer.point(-82.0, 32.0)
    writer.record("315500082063501", value)
    writer.close()


def test_shapefile_field_width_change_fails(tmp_path, capsys):
    """A field width is contract (constructi C 10 -> C 8)."""
    reference, new = tmp_path / "reference", tmp_path / "new"
    _write_point_shapefile(reference / "p" / "periodic.shp", 10, "1966-04-12")
    _write_point_shapefile(new / "p" / "periodic.shp", 8, "19660412")

    status, report = _compare(reference, new, capsys)

    assert status == 1
    assert (
        "p/periodic.shp: fields differ: constructi C 10 -> constructi C 8"
    ) in report


def test_shapefile_value_change_reported_not_failed(tmp_path, capsys):
    """A record value is data: reported, not failed."""
    reference, new = tmp_path / "reference", tmp_path / "new"
    _write_point_shapefile(reference / "p" / "periodic.shp", 10, "1966-04-12")
    _write_point_shapefile(new / "p" / "periodic.shp", 10, "1966-04-13")

    status, report = _compare(reference, new, capsys)

    assert status == 0
    assert "p/periodic.shp: records: 1 -> 1" in report
    assert "p/periodic.shp: values differ on 1 shared site(s)" in report


@pytest.mark.parametrize("which", ["reference", "new"])
def test_a_missing_root_is_an_error_not_a_pass(trees, capsys, which):
    """A mistyped or empty root must not read as 'no differences'."""
    reference, new = trees("add_data_discharge")
    roots = {"reference": reference, "new": new}
    roots[which] = roots[which].parent / "typo"

    status, report = _compare(roots["reference"], roots["new"], capsys)

    assert status == 2
    assert f"not a directory with files: {roots[which]}" in report


def test_no_shared_dates_fails(trees, capsys):
    """A date format change in the first column matches no row; that is format."""
    reference, new = trees("add_data_discharge")

    def edit(lines):
        return [
            *lines[:3],
            *(f"{line[5:7]}/{line[8:10]}/{line[:4]}{line[10:]}" for line in lines[3:]),
        ]

    _edit_lines(new / DISCHARGE_CSV, edit)

    status, report = _compare(reference, new, capsys)

    assert status == 1
    assert f"{DISCHARGE_CSV}: no shared dates" in report


def test_a_column_gone_blank_fails(trees, capsys):
    """Blank on one side is data for a cell, but a whole column emptied is format."""
    reference, new = trees("add_data_discharge")

    def edit(lines):
        return [
            *lines[:3],
            *(re.sub(r",(Approved|Provisional),", ",,", line) for line in lines[3:]),
        ]

    _edit_lines(new / DISCHARGE_CSV, edit)

    status, report = _compare(reference, new, capsys)

    assert status == 1
    assert f"{DISCHARGE_CSV}: column Approval status: blank on every shared" in report


def test_a_short_row_fails(trees, capsys):
    """A row with a cell missing is format, not a value change."""
    reference, new = trees("add_data_discharge")

    def edit(lines):
        lines[3] = lines[3].rsplit(",", 1)[0] + "\n"
        return lines

    _edit_lines(new / DISCHARGE_CSV, edit)

    status, report = _compare(reference, new, capsys)

    assert status == 1
    assert f"{DISCHARGE_CSV}: new row 1 (1903-06-24) has 3 cells, not 4" in report


def _write_exe_endings(path):
    """Rewrite as the exe writes: LF after the ``#`` lines, CRLF after the rest."""
    lines = path.read_bytes().split(b"\n")[:-1]
    path.write_bytes(
        b"".join(
            line + (b"\n" if line.startswith(b"#") else b"\r\n") for line in lines
        )
    )


def test_lf_only_output_fails_against_the_exe_endings(trees, capsys):
    """Output converted to LF only is format: the exe writes CRLF after the columns."""
    reference, new = trees("add_data_discharge")
    _write_exe_endings(reference / DISCHARGE_CSV)

    status, report = _compare(reference, new, capsys)

    assert status == 1
    assert f"{DISCHARGE_CSV}: line endings differ" in report


def test_crlf_header_lines_fail_against_the_exe_endings(trees, capsys):
    """CRLF after the ``#`` lines too is format, though both files hold CRLF."""
    reference, new = trees("add_data_discharge")
    _write_exe_endings(reference / DISCHARGE_CSV)
    path = new / DISCHARGE_CSV
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))

    status, report = _compare(reference, new, capsys)

    assert status == 1
    assert f"{DISCHARGE_CSV}: line endings differ" in report


def test_one_stray_crlf_fails_against_the_exe_endings(trees, capsys):
    """An LF file with a single CRLF line does not match the exe's endings."""
    reference, new = trees("add_data_discharge")
    _write_exe_endings(reference / DISCHARGE_CSV)
    path = new / DISCHARGE_CSV
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n", 3))

    status, report = _compare(reference, new, capsys)

    assert status == 1
    assert f"{DISCHARGE_CSV}: line endings differ" in report


def test_the_exe_endings_on_both_sides_pass(trees, capsys):
    """The same mixed endings on both sides are no difference."""
    reference, new = trees("add_data_discharge")
    _write_exe_endings(reference / DISCHARGE_CSV)
    _write_exe_endings(new / DISCHARGE_CSV)

    status, report = _compare(reference, new, capsys)

    assert status == 0
    assert "line endings" not in report


def test_a_quoted_line_break_stays_in_its_cell(trees, capsys):
    """A line break inside a quoted cell does not split the row."""
    reference, new = trees("add_data_periodic")
    for root in (reference, new):
        path = root / PERIODIC_CSV
        text = path.read_text(encoding="utf-8")
        path.write_text(
            text.replace('"GW level, steel tape"', '"GW level,\nsteel tape"'),
            encoding="utf-8",
        )

    status, report = _compare(reference, new, capsys)

    assert status == 0
    assert "cells, not" not in report


def test_a_blank_column_is_found_beside_one_of_the_same_name(trees, capsys):
    """Columns are tracked by position, so a repeated name cannot hide a blank one."""
    reference, new = trees("add_data_discharge")

    def rename(lines):
        lines[2] = "Time,Daily values,Approval status,Approval status\n"
        return lines

    def blank_third(lines):
        return [
            *rename(lines)[:3],
            *(re.sub(r",(Approved|Provisional),", ",,", line) for line in lines[3:]),
        ]

    _edit_lines(reference / DISCHARGE_CSV, rename)
    _edit_lines(new / DISCHARGE_CSV, blank_third)

    status, report = _compare(reference, new, capsys)

    assert status == 1
    assert f"{DISCHARGE_CSV}: column Approval status: blank on every shared" in report


def test_a_bad_reference_row_fails(trees, capsys):
    """Row lengths are checked on both sides, and a blank row is named by number."""
    reference, new = trees("add_data_discharge")

    def blank_row(lines):
        lines.insert(4, "\n")
        return lines

    _edit_lines(reference / DISCHARGE_CSV, blank_row)

    status, report = _compare(reference, new, capsys)

    assert status == 1
    assert f"{DISCHARGE_CSV}: reference row 2 (blank) has 0 cells, not 4" in report


def test_a_sign_change_is_data(trees, capsys):
    """A value crossing zero keeps its format."""
    reference, new = trees("add_data_discharge")

    def edit(lines):
        lines[3] = lines[3].replace(",1740.0,", ",-1740.0,")
        return lines

    _edit_lines(new / DISCHARGE_CSV, edit)

    status, report = _compare(reference, new, capsys)

    assert status == 0
    assert f"{DISCHARGE_CSV}: values differ on 1 shared row(s)" in report


def test_a_shapefile_field_gone_blank_fails(tmp_path, capsys):
    """A field filled in the reference and emptied in the new output is format."""
    reference, new = tmp_path / "reference", tmp_path / "new"
    _write_point_shapefile(reference / "p" / "periodic.shp", 10, "1966-04-12")
    _write_point_shapefile(new / "p" / "periodic.shp", 10, "")

    status, report = _compare(reference, new, capsys)

    assert status == 1
    assert "p/periodic.shp: field constructi: blank on every shared site" in report


def _load_regenerate():
    path = PROJECT_ROOT / "scripts" / "regenerate_outputs.py"
    spec = importlib.util.spec_from_file_location("regenerate_outputs", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_regenerate_clears_each_folder_first(tmp_path, monkeypatch, capsys):
    """A file left by an earlier run must not survive into the comparison."""
    module = _load_regenerate()
    stale = tmp_path / "add_data_discharge" / "stale.cpg"
    stale.parent.mkdir()
    stale.write_text("UTF-8\n", encoding="utf-8")
    commands = []

    def run(command, check):
        commands.append(command)
        return types.SimpleNamespace(returncode=0)

    monkeypatch.setattr(module.subprocess, "run", run)

    assert module.main([str(tmp_path)]) == 0
    assert not stale.exists()
    assert len(commands) == 6
    assert "EXIT add_data_discharge=0" in capsys.readouterr().out


def test_regenerate_stops_when_a_folder_cannot_be_cleared(tmp_path, monkeypatch):
    """A locked file must stop the run, not survive into the comparison."""
    module = _load_regenerate()
    for folder, _ in module.ROWS:
        (tmp_path / folder).mkdir()

    def locked(path, ignore_errors=False):
        if not ignore_errors:  # as shutil.rmtree does
            raise PermissionError(f"locked: {path}")

    monkeypatch.setattr(module.shutil, "rmtree", locked)
    def run(command, check):
        pytest.fail("a command ran after its folder could not be cleared")

    monkeypatch.setattr(module.subprocess, "run", run)

    with pytest.raises(PermissionError):
        module.main([str(tmp_path)])
