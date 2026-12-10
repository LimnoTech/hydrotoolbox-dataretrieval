"""The output comparator: format differences fail, data differences are reported.

The script lives in ``examples/sandbox/dataretrieval_1_4/`` and is imported by
path. Its inputs here are copies of ``dist/outputs`` folders, edited.
"""

from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

import pytest
import shapefile

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (
    PROJECT_ROOT / "examples" / "sandbox" / "dataretrieval_1_4" / "compare_outputs.py"
)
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
