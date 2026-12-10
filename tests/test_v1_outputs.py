"""v1 frames in, v0.1.0's output layout out: pinned with captured fixtures.

The fixtures under ``fixtures/waterdata_v1/`` are what dataretrieval 1.5
returned on 2026-12-09 for the CLI's own calls (``probe.py --save-fixtures``
in ``examples/sandbox/dataretrieval_1_4``). ``dtypes.json`` holds each frame's
dtypes as captured, and the loader restores them.

The contract baseline is v0.1.0 (tag 11dbb4a) run today, not ``dist/outputs``
(decided 2026-12-09; see the sandbox log.md). The expected lines below are
v0.1.0's, copied from ``compare_ref_vs_v010.out`` and
``compare_v010_vs_branch.out`` in the same sandbox.
"""

from __future__ import annotations

import ast
import csv
import json
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pytest
import shapefile

from hydrotoolbox_dataretrieval import cli
from hydrotoolbox_dataretrieval.station_discovery import run_create_new_project_section
from hydrotoolbox_dataretrieval.timeseries import get_usgs_timeseries

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "waterdata_v1"
DTYPES = json.loads((FIXTURES / "dtypes.json").read_text(encoding="utf-8"))
REFERENCE_PERIODIC_SHP = (
    PROJECT_ROOT
    / "dist"
    / "outputs"
    / "create_new_project_periodic_bbox"
    / "periodic.shp"
)
BBOX = (-82.859, 31.899, -82.013, 32.947)
UNPARSED_WARNING = (
    "1 value in column 'value' could not be parsed as numbers and were set to "
    "missing. To inspect the raw values, repeat the call with convert_type=False."
)


def _object_value(text):
    """Restore an object-column cell: missing → None, list/dict repr → value."""
    if pd.isna(text):
        return None
    if text.startswith(("[", "{")):
        return ast.literal_eval(text)
    return text


def _restore(column, dtype):
    """Convert one all-string column back to the dtype the probe recorded."""
    if dtype == "geometry":
        return gpd.GeoSeries.from_wkt(column, crs="EPSG:4326")
    if dtype == "str":
        return column.astype("str")
    if dtype == "object":
        return column.map(_object_value).astype(object)
    if dtype == "datetime64[us]":
        return pd.to_datetime(column).astype(dtype)
    if dtype == "datetime64[us, UTC]":
        return pd.to_datetime(column, utc=True).astype(dtype)
    if dtype in {"float64", "int64"}:
        return column.astype(dtype)
    raise ValueError(f"no loader rule for dtype {dtype!r}")


def load_fixture(label):
    """Return one captured frame with the dtypes dataretrieval 1.5 gave it."""
    raw = pd.read_csv(FIXTURES / f"{label}.csv", dtype=str)
    frame = pd.DataFrame(
        {
            column: _restore(raw[column], dtype)
            for column, dtype in DTYPES[label].items()
        }
    )
    if "geometry" in frame.columns:
        return gpd.GeoDataFrame(frame, geometry="geometry", crs="EPSG:4326")
    return frame


def _use(fake_waterdata, **labels):
    """Make each named waterdata function return the named fixture frame."""
    for function_name, label in labels.items():
        fake_waterdata.frames[function_name] = load_fixture(label)


def _lines(path):
    return Path(path).read_text(encoding="utf-8").splitlines()


def _periodic_header(path):
    """Return the periodic CSV header as {key: value}, values as written."""
    keys_line, values_line = _lines(path)[:2]
    keys = next(csv.reader([keys_line.removeprefix("# ")]))
    values = next(csv.reader([values_line.removeprefix("# ")]))
    return dict(zip(keys, values, strict=True))


@pytest.mark.parametrize("label", sorted(p.stem for p in FIXTURES.glob("*.csv")))
def test_fixture_loader_restores_the_captured_dtypes(label):
    """The fakes hand the CLI the dtypes 1.5 returned, not read_csv's guesses."""
    frame = load_fixture(label)

    assert {column: str(dtype) for column, dtype in frame.dtypes.items()} == DTYPES[
        label
    ]


def test_discharge_csv_matches_v010(fake_waterdata, tmp_path):
    """Already byte-identical to v0.1.0 on this branch; pinned here."""
    _use(
        fake_waterdata,
        get_daily="daily_discharge",
        get_time_series_metadata="ts_metadata_discharge",
        get_monitoring_locations="locations_discharge",
    )

    payload = get_usgs_timeseries("02225500", "discharge", tmp_path)

    assert payload["files"]["csv"] == tmp_path / "discharge_02225500.csv"
    assert _lines(payload["files"]["csv"])[:4] == [
        "# site_no,Description,Parameter,Statistic,TS_ID,IV_TS_ID,Site number,"
        "Station name,Latitude,Longitude,HUC code,Drainage area",
        # Latitude is 32.077139 at the source today, not the reference's
        # 32.0771388888889 (log.md, 2026-12-09).
        '# "USGS-02225500","Discharge, cubic feet per second","00060","00003",'
        "447f21c4ac494d2a94d69c5079c557c4,5759fde33ad545e8881d4fffdcda371f,"
        '"02225500","OHOOPEE RIVER NEAR REIDSVILLE, GA",32.077139,-82.1765,'
        '"03070107",1110.0',
        "Time,Daily values,Approval status,Qualifier",
        "2024-01-01,1140.0,Approved,",
    ]


def test_gw_daily_csv_matches_v010(fake_waterdata, tmp_path):
    """Already byte-identical to v0.1.0 on this branch; pinned here."""
    _use(
        fake_waterdata,
        get_daily="daily_gw",
        get_time_series_metadata="ts_metadata_gw",
        get_monitoring_locations="locations_gw_daily",
    )

    payload = get_usgs_timeseries(
        "324209082430201", "gw_daily", tmp_path, parameter_code="72019"
    )

    assert payload["files"]["csv"] == tmp_path / "gw_daily_324209082430201.csv"
    assert _lines(payload["files"]["csv"])[:4] == [
        "# site_no,Description,Parameter,Statistic,TS_ID,IV_TS_ID,Site number,"
        "Station name,Latitude,Longitude,HUC code,Drainage area",
        '# "USGS-324209082430201","Depth to water level, feet below land surface",'
        '"72019","00003",14b8deb344a04cca9509fe7e92f0127b,'
        '6b6101139f024fe1a46ddc647672a693,"324209082430201","24V001",'
        '32.7026618530113,-82.7170812559612,"030701070104",',
        "Time,Daily values,Approval status,Qualifier",
        "2024-01-01,153.74,Approved,",
    ]


def _write_periodic(fake_waterdata, tmp_path):
    _use(
        fake_waterdata,
        get_field_measurements="field_measurements_periodic",
        get_monitoring_locations="locations_gw_periodic",
    )
    payload = get_usgs_timeseries(
        "410947071344803", "gw_periodic", tmp_path, parameter_code="72019"
    )
    assert payload["files"]["csv"] == tmp_path / "gw_periodic_410947071344803.csv"
    return payload["files"]["csv"]


def test_periodic_csv_header_matches_v010(fake_waterdata, tmp_path):
    """Review Focus 1: construction_date is written 1989-09-21, as v0.1.0 did."""
    path = _write_periodic(fake_waterdata, tmp_path)

    assert _lines(path)[:2] == [
        "# monitoring_location_id,monitoring_location_number,"
        "monitoring_location_name,site_type_code,geometry,hydrologic_unit_code,"
        "altitude,altitude_method_code,altitude_accuracy,vertical_datum,"
        "district_code,state_code,county_code,country_code,time_zone_abbreviation,"
        "uses_daylight_savings,construction_date,national_aquifer_code,"
        "aquifer_code,well_constructed_depth,hole_constructed_depth,"
        "depth_source_code",
        '# "USGS-410947071344803","410947071344803",'
        '"RI-NHW  258 NEW SHOREHAM (BLOCK ISLAND)","GW",'
        '"(-71.5795003162947, 41.1631590296398)","010900050404",121.79,L,0.01,'
        '"NGVD29","25","44","009","US","EST",Y,1989-09-21,"N9999OTHER",'
        '"112TILL",19.0,19.5,"S"',
    ]


def test_periodic_csv_body_columns_match_v010(fake_waterdata, tmp_path):
    """v0.1.0's 21 columns: v1's new sublocation_identifier is left out."""
    path = _write_periodic(fake_waterdata, tmp_path)

    assert _lines(path)[2] == (
        "time,value,vertical_datum,approval_status,qualifier,measuring_agency,"
        "parameter_code,field_measurements_series_id,reading_type,field_visit_id,"
        "observing_procedure_code,observing_procedure,unit_of_measure,"
        "last_modified,control_condition,measurement_rated,year,month,day,"
        "time_of_day,field_measurement_id"
    )


def test_periodic_csv_body_drops_sublocation_identifier_with_values(
    fake_waterdata, tmp_path
):
    """The column is dropped by name, not because the fixture's is all null."""
    path = _write_periodic(fake_waterdata, tmp_path)
    measurements = load_fixture("field_measurements_periodic")
    measurements["sublocation_identifier"] = "Piezometer 2"
    fake_waterdata.frames["get_field_measurements"] = measurements

    get_usgs_timeseries(
        "410947071344803", "gw_periodic", tmp_path, parameter_code="72019"
    )

    assert "Piezometer 2" not in path.read_text(encoding="utf-8")


def test_periodic_csv_first_row_matches_v010(fake_waterdata, tmp_path):
    """v1's date and a null time_of_day give 12:00 UTC, as v0 did."""
    path = _write_periodic(fake_waterdata, tmp_path)

    assert _lines(path)[3] == (
        "1989-10-25T12:00:00+00:00,11.52,Local Assumed Datum,Approved,['Static'],"
        "USGS,72019,b9f3d3c2-d9d8-44fd-b49c-6f98e2f6fbdb,ReferencePrimary,"
        'd551dca7-ba61-4902-9042-b8d7c5d510f0,S,"GW level, steel tape",ft,'
        "2026-10-18T03:12:33.545947+00:00,,,1989,10,25,,"
        "3425a9ca-e94e-4ea8-b267-3dafb97e3a95"
    )


def test_periodic_csv_time_uses_time_of_day(fake_waterdata, tmp_path):
    """A known time of day replaces 12:00 (fixture row 2: 1990-08-27, 20:43)."""
    path = _write_periodic(fake_waterdata, tmp_path)

    second_row = next(csv.reader([_lines(path)[4]]))

    assert second_row[0] == "1990-08-27T20:43:00+00:00"


@pytest.mark.parametrize(
    ("raw", "written"),
    [
        ("19890921", "1989-09-21"),
        ("1969", "1969-01-01"),
        # Month precision is left blank: 2026-12-02 decision, open for Paul.
        ("197411", None),
    ],
    ids=["day", "year", "month"],
)
def test_periodic_header_construction_date_precisions(
    fake_waterdata, tmp_path, raw, written
):
    """v0.1.0 wrote a date; a value it could not parse left the key out."""
    path = _write_periodic(fake_waterdata, tmp_path)
    locations = load_fixture("locations_gw_periodic")
    locations["construction_date"] = pd.Series([raw], dtype="str")
    fake_waterdata.frames["get_monitoring_locations"] = locations

    get_usgs_timeseries(
        "410947071344803", "gw_periodic", tmp_path, parameter_code="72019"
    )

    assert _periodic_header(path).get("construction_date") == written


def _write_periodic_shapefile(fake_waterdata, tmp_path):
    _use(
        fake_waterdata,
        get_monitoring_locations="bbox_locations_gw",
        get_field_measurements="bbox_field_measurements",
    )
    run_create_new_project_section(BBOX, ["gw_periodic"], tmp_path)
    return shapefile.Reader(str(tmp_path / "periodic.shp"))


def test_station_shapefile_fields_match_reference(fake_waterdata, tmp_path):
    """Names and types as in the reference (same as v0.1.0); constructi is C 10.

    Other widths are data-driven and a 20-row fixture cannot match them;
    Task 3.6 compares them on full data.
    """
    reference = shapefile.Reader(str(REFERENCE_PERIODIC_SHP))

    written = _write_periodic_shapefile(fake_waterdata, tmp_path)

    assert [(f.name, f.field_type) for f in written.fields[1:]] == [
        (f.name, f.field_type) for f in reference.fields[1:]
    ]
    constructi = next(f for f in written.fields if f.name == "constructi")
    assert (constructi.field_type, constructi.size) == ("C", 10)


def test_station_shapefile_construction_dates_match_reference(fake_waterdata, tmp_path):
    """One site per precision; the values are the reference shapefile's."""
    written = _write_periodic_shapefile(fake_waterdata, tmp_path)

    names = [f.name for f in written.fields[1:]]
    constructi = {
        record[names.index("site_no")]: record[names.index("constructi")]
        for record in written.records()
    }
    assert {
        site: constructi[site]
        for site in (
            "315500082063501",  # 19660412
            "315545082203201",  # 1969
            "315433082253401",  # 197411
            "315425082481601",  # missing
        )
    } == {
        "315500082063501": "1966-04-12",
        "315545082203201": "1969-01-01",
        "315433082253401": "",
        "315425082481601": "",
    }


def test_station_shapefile_keeps_only_qualifying_sites(fake_waterdata, tmp_path):
    """A GW candidate with no field measurements is left out of the shapefile."""
    _use(fake_waterdata, get_field_measurements="bbox_field_measurements")
    candidates = load_fixture("bbox_locations_gw")
    unmeasured = candidates.head(1).copy()
    unmeasured["monitoring_location_id"] = "USGS-999999999999999"
    unmeasured["monitoring_location_number"] = "999999999999999"
    fake_waterdata.frames["get_monitoring_locations"] = pd.concat(
        [candidates, unmeasured], ignore_index=True
    )

    run_create_new_project_section(BBOX, ["gw_periodic"], tmp_path)

    written = shapefile.Reader(str(tmp_path / "periodic.shp"))
    site_no = [f.name for f in written.fields[1:]].index("site_no")
    sites = [record[site_no] for record in written.records()]
    assert len(sites) == 20
    assert "999999999999999" not in sites


def test_xml_compat_debug_log_gets_warning_on_success(fake_waterdata, tmp_path, capsys):
    """A warning reaches --debug-log on success, not only on the v0 error path."""
    _use(
        fake_waterdata,
        get_daily="daily_discharge",
        get_time_series_metadata="ts_metadata_discharge",
        get_monitoring_locations="locations_discharge",
    )
    fake_waterdata.warns["get_daily"] = [UNPARSED_WARNING]
    log = tmp_path / "debug.log"
    xml = (
        '<function name="GetNWISDailyDischarge"><arguments>'
        f"<SaveIn>{tmp_path}</SaveIn><stationid>02225500</stationid>"
        "</arguments></function>"
    )

    status = cli.run_cli(["xml-compat", "--debug-log", str(log), "--xml", xml])

    assert status == 0
    assert capsys.readouterr().out == (
        '<success><add_data type="CSV" subtype="discharge" stationid="02225500">'
        f"{tmp_path / 'discharge_02225500.csv'}</add_data></success>\n"
    )
    assert f"dataretrieval warning: UserWarning: {UNPARSED_WARNING}" in log.read_text(
        encoding="utf-8"
    )
