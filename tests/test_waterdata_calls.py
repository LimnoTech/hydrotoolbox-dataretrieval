"""Offline coverage for the one dataretrieval call path: warnings and the v0 guard."""

from __future__ import annotations

import warnings

import pandas as pd
import pytest

from hydrotoolbox_dataretrieval import cli
from hydrotoolbox_dataretrieval.station_discovery import _get_station_discovery_frames
from hydrotoolbox_dataretrieval.waterdata_calls import (
    _V0_MESSAGE,
    WaterDataApiVersionError,
    call_waterdata,
    check_time_series_metadata_shape,
)

UNPARSED_WARNING = (
    "1 value in column 'value' could not be parsed as numbers and were set to "
    "missing. To inspect the raw values, repeat the call with convert_type=False."
)
BBOX = (-82.859, 31.899, -82.013, 32.947)

# Column lists from examples/sandbox/dataretrieval_1_4/probe.out,
# ts_metadata_discharge: v1 under dataretrieval 1.5.0, v0 under 1.3.0.
V1_METADATA_COLUMNS = [
    "time_series_id",
    "geometry",
    "unit_of_measure",
    "parameter_name",
    "parameter_code",
    "statistic_id",
    "last_modified",
    "begin",
    "end",
    "computation_period_identifier",
    "computation_identifier",
    "thresholds",
    "sublocation_identifier",
    "primary",
    "monitoring_location_id",
    "web_description",
    "parameter_description",
    "parent_time_series_id",
    "data_gap_interval",
    "statistics_begin",
]
V0_METADATA = pd.DataFrame(
    {
        "time_series_id": ["447f21c4ac494d2a94d69c5079c557c4"],
        "monitoring_location_id": ["USGS-02225500"],
        "parameter_code": ["00060"],
        "begin_utc": [pd.Timestamp("1903-06-24T05:00:00Z")],
    }
)
DAILY = pd.DataFrame(
    {
        "time_series_id": ["447f21c4ac494d2a94d69c5079c557c4"],
        "monitoring_location_id": ["USGS-02225500"],
        "parameter_code": ["00060"],
        "statistic_id": ["00003"],
        "time": [pd.Timestamp("2024-01-01")],
        "value": [1140.0],
        "approval_status": ["Approved"],
    }
)


def _discharge_xml(save_in):
    return (
        '<function name="GetNWISDailyDischarge"><arguments>'
        f"<SaveIn>{save_in}</SaveIn><stationid>02225500</stationid>"
        "</arguments></function>"
    )


def _station_xml(save_in):
    return (
        '<function name="GetNWISStations"><arguments>'
        f"<SaveIn>{save_in}</SaveIn><DataType>gw_daily</DataType>"
        "<region><northbc>32.947</northbc><southbc>31.899</southbc>"
        "<eastbc>-82.013</eastbc><westbc>-82.859</westbc>"
        "<projection>EPSG:4326</projection></region>"
        "</arguments></function>"
    )


def _warns(message):
    def function(**kwargs):
        warnings.warn(message, UserWarning, stacklevel=2)
        return "ok"

    return function


def test_call_waterdata_routes_unknown_warning_to_debug_logger():
    """With a debug logger, an unknown warning becomes one debug line."""
    logged = []

    result = call_waterdata(_warns(UNPARSED_WARNING), debug_logger=logged.append)

    assert result == "ok"
    assert logged == [f"dataretrieval warning: UserWarning: {UNPARSED_WARNING}"]


def test_call_waterdata_reemits_unknown_warning_without_logger():
    """Without a debug logger, an unknown warning is raised again, not dropped."""
    with pytest.warns(UserWarning, match="could not be parsed as numbers"):
        assert call_waterdata(_warns(UNPARSED_WARNING)) == "ok"


def test_call_waterdata_routes_warnings_when_the_call_raises():
    """Warnings raised before a failing call still reach the debug logger."""
    logged = []

    def function(**kwargs):
        warnings.warn(UNPARSED_WARNING, UserWarning, stacklevel=2)
        raise RuntimeError("service failed")

    with pytest.raises(RuntimeError, match="service failed"):
        call_waterdata(function, debug_logger=logged.append)

    assert logged == [f"dataretrieval warning: UserWarning: {UNPARSED_WARNING}"]


def test_call_waterdata_passes_kwargs_and_returns_the_result():
    """The call gets its kwargs and its result comes back unchanged."""

    def function(**kwargs):
        return kwargs

    assert call_waterdata(function, bbox=BBOX, site_type_code="GW") == {
        "bbox": BBOX,
        "site_type_code": "GW",
    }


def test_check_shape_raises_on_begin_utc():
    """v0 metadata (begin_utc present) raises with the exact message."""
    with pytest.raises(WaterDataApiVersionError) as caught:
        check_time_series_metadata_shape(
            pd.DataFrame({"begin_utc": [], "time_series_id": []})
        )

    assert str(caught.value) == _V0_MESSAGE


def test_check_shape_accepts_v1():
    """v1 metadata, with the probe's columns, passes."""
    check_time_series_metadata_shape(pd.DataFrame(columns=V1_METADATA_COLUMNS))


def test_xml_compat_v0_metadata_returns_single_error_line(
    fake_waterdata, tmp_path, capsys
):
    """Review Focus 2: v0 metadata gives one <error> line on stdout and exit 1."""
    fake_waterdata.frames["get_daily"] = DAILY
    fake_waterdata.frames["get_time_series_metadata"] = V0_METADATA

    status = cli.run_cli(["xml-compat", "--xml", _discharge_xml(tmp_path)])

    assert status == 1
    assert capsys.readouterr().out == f"<error>{_V0_MESSAGE}</error>\n"


def test_add_data_v0_metadata_reports_on_stderr(fake_waterdata, tmp_path, capsys):
    """add-data reports v0 metadata on stderr, writes nothing to stdout, exits 1."""
    fake_waterdata.frames["get_daily"] = DAILY
    fake_waterdata.frames["get_time_series_metadata"] = V0_METADATA

    status = cli.run_cli(["add-data", "discharge", "--output-dir", str(tmp_path)])

    captured = capsys.readouterr()
    assert status == 1
    assert captured.out == ""
    assert captured.err == f"error: {_V0_MESSAGE}\n"


def test_create_new_project_v0_metadata_reports_on_stderr(
    fake_waterdata, tmp_path, capsys
):
    """create-new-project reports v0 metadata on stderr and exits 1."""
    fake_waterdata.frames["get_time_series_metadata"] = V0_METADATA

    status = cli.run_cli(
        [
            "create-new-project",
            "--bbox",
            *map(str, BBOX),
            "--wf",
            "gw_daily",
            "--output-dir",
            str(tmp_path),
        ]
    )

    captured = capsys.readouterr()
    assert status == 1
    assert captured.out == ""
    assert captured.err == f"error: {_V0_MESSAGE}\n"


def test_station_discovery_gw_daily_checks_shape(fake_waterdata):
    """Station discovery reads metadata by bbox, so it checks the shape too."""
    from dataretrieval import waterdata

    fake_waterdata.frames["get_time_series_metadata"] = V0_METADATA

    with pytest.raises(WaterDataApiVersionError):
        _get_station_discovery_frames(BBOX, "gw_daily", waterdata)


def test_xml_compat_debug_log_gets_add_data_warning(fake_waterdata, tmp_path, capsys):
    """Review Focus 4: an unknown warning reaches --debug, never stdout."""
    fake_waterdata.frames["get_daily"] = DAILY
    fake_waterdata.warns["get_daily"] = [UNPARSED_WARNING]
    fake_waterdata.frames["get_time_series_metadata"] = V0_METADATA
    log = tmp_path / "debug.log"

    status = cli.run_cli(
        ["xml-compat", "--debug-log", str(log), "--xml", _discharge_xml(tmp_path)]
    )

    assert status == 1
    assert capsys.readouterr().out == f"<error>{_V0_MESSAGE}</error>\n"
    assert f"dataretrieval warning: UserWarning: {UNPARSED_WARNING}" in log.read_text(
        encoding="utf-8"
    )


def test_xml_compat_debug_log_gets_station_discovery_warning(
    fake_waterdata, tmp_path, capsys
):
    """Station discovery is an xml-compat entry point too (Review Focus 4)."""
    fake_waterdata.warns["get_monitoring_locations"] = [UNPARSED_WARNING]
    fake_waterdata.frames["get_time_series_metadata"] = V0_METADATA
    log = tmp_path / "debug.log"

    status = cli.run_cli(
        ["xml-compat", "--debug-log", str(log), "--xml", _station_xml(tmp_path)]
    )

    assert status == 1
    assert capsys.readouterr().out == f"<error>{_V0_MESSAGE}</error>\n"
    assert f"dataretrieval warning: UserWarning: {UNPARSED_WARNING}" in log.read_text(
        encoding="utf-8"
    )
