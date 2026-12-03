"""Probe what dataretrieval returns for every call the CLI makes.

Standalone: imports dataretrieval and pandas only, never this package, so it
runs in a throwaway ``pixi exec`` environment for any dataretrieval version.
The kwargs mirror ``timeseries.py`` and ``station_discovery.py`` exactly; only
the daily date range is narrowed to keep requests small. See ``log.md``.

    python probe.py                   # print the report
    python probe.py --save-fixtures   # also write tests/fixtures/waterdata_v1/
"""

from __future__ import annotations

import argparse
import sys
import warnings
from collections import Counter
from pathlib import Path

import dataretrieval
import pandas as pd
from dataretrieval import waterdata

BBOX = (-82.859, 31.899, -82.013, 32.947)
DISCHARGE = "USGS-02225500"
GW_DAILY = "USGS-324209082430201"
GW_PERIODIC = "USGS-410947071344803"
DAILY_RANGE = ["2024-01-01", "2024-01-10"]
FULL_RANGE = ["1880-01-01", "2100-01-01"]
FIXTURE_DIR = (
    Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "waterdata_v1"
)
FIXTURE_ROWS = 20

# (label, function name, kwargs). Labels name the fixture files.
CALLS = [
    # timeseries.get_usgs_timeseries
    (
        "daily_discharge",
        "get_daily",
        {
            "monitoring_location_id": DISCHARGE,
            "parameter_code": "00060",
            "time": DAILY_RANGE,
        },
    ),
    (
        "daily_gw",
        "get_daily",
        {
            "monitoring_location_id": GW_DAILY,
            "parameter_code": "72019",
            "time": DAILY_RANGE,
        },
    ),
    (
        "field_measurements_periodic",
        "get_field_measurements",
        {
            "monitoring_location_id": GW_PERIODIC,
            "parameter_code": "72019",
            "time": FULL_RANGE,
        },
    ),
    (
        "ts_metadata_discharge",
        "get_time_series_metadata",
        {"monitoring_location_id": DISCHARGE, "parameter_code": "00060"},
    ),
    (
        "ts_metadata_gw",
        "get_time_series_metadata",
        {"monitoring_location_id": GW_DAILY, "parameter_code": "72019"},
    ),
    (
        "locations_discharge",
        "get_monitoring_locations",
        {"monitoring_location_id": DISCHARGE},
    ),
    (
        "locations_gw_daily",
        "get_monitoring_locations",
        {"monitoring_location_id": GW_DAILY},
    ),
    (
        "locations_gw_periodic",
        "get_monitoring_locations",
        {"monitoring_location_id": GW_PERIODIC},
    ),
    # station_discovery._get_station_discovery_frames
    (
        "bbox_locations_st",
        "get_monitoring_locations",
        {"bbox": BBOX, "site_type_code": "ST"},
    ),
    (
        "bbox_ts_metadata_00060",
        "get_time_series_metadata",
        {"bbox": BBOX, "parameter_code": "00060"},
    ),
    (
        "bbox_locations_gw",
        "get_monitoring_locations",
        {"bbox": BBOX, "site_type_code": "GW"},
    ),
    ("bbox_ts_metadata_all", "get_time_series_metadata", {"bbox": BBOX}),
    ("bbox_field_measurements", "get_field_measurements", {"bbox": BBOX}),
]


def _call(function, **kwargs):
    """Call ``function`` and return (result, warnings), or (exception, warnings)."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            result = function(**kwargs)
        except Exception as exc:  # noqa: BLE001 - the probe reports every failure
            result = exc
    return result, caught


def _print_warnings(caught):
    print(f"warnings: {len(caught)}")
    for item in caught:
        print(f"  {item.category.__name__}: {item.message}")


def _print_frame(frame):
    print(f"rows: {len(frame)}")
    print(f"type: {type(frame).__module__}.{type(frame).__name__}")
    print("columns and dtypes:")
    for column, dtype in frame.dtypes.items():
        print(f"  {column}: {dtype}")
    print("first two rows:")
    with pd.option_context(
        "display.max_columns", None, "display.width", 10_000, "display.max_colwidth", 80
    ):
        print(frame.head(2).T.to_string())


def _print_construction_dates(frame):
    if "construction_date" not in frame.columns:
        print("construction_date: column absent")
        return
    values = frame["construction_date"]
    print(f"construction_date dtype: {values.dtype}")
    present = values.dropna()
    print(f"construction_date values ({len(present)} non-null of {len(values)}):")
    for value in present.head(10):
        print(f"  {value!r}")
    lengths = Counter(len(str(value)) for value in present)
    print(f"construction_date str len histogram: {dict(sorted(lengths.items()))}")
    # Every pair, so summarize.py can match 1.3 and 1.4 site by site.
    pairs = frame.loc[values.notna(), ["monitoring_location_id", "construction_date"]]
    for site, value in sorted(pairs.itertuples(index=False, name=None)):
        print(f"  construction_date pair: {site} {str(value)!r}")


def _save_fixture(label, frame):
    frame = pd.DataFrame(frame).head(FIXTURE_ROWS).copy()
    if "geometry" in frame.columns and hasattr(frame["geometry"], "to_wkt"):
        frame["geometry"] = frame["geometry"].to_wkt()
    path = FIXTURE_DIR / f"{label}.csv"
    frame.to_csv(path, index=False)
    print(f"fixture: {path.relative_to(FIXTURE_DIR.parents[2])}")


def _call_v0(name, **kwargs):
    """Call ``waterdata.<name>`` with dataretrieval configured for API v0."""
    configuration = waterdata.WaterdataConfiguration(api_version="v0")
    with dataretrieval.configure(configuration):
        result, caught = _call(getattr(waterdata, name), **kwargs)
    _print_warnings(caught)
    if isinstance(result, Exception):
        print(f"exception: {type(result).__name__}: {result}")
        return None
    frame, metadata = result
    print(f"url: {getattr(metadata, 'url', None)}")
    print(f"rows: {len(frame)}")
    return frame


def _compare_field_measurement_times(v0_frame, v1_frame):
    """Test: v0 ``time`` == v1 date + v1 ``time_of_day``, or 12:00 UTC without one."""
    v0 = v0_frame.set_index("field_measurement_id")["time"]
    v1 = v1_frame.set_index("field_measurement_id")
    shared = v0.index.intersection(v1.index)
    print(f"field_measurement_id: v0 {len(v0)}, v1 {len(v1)}, shared {len(shared)}")
    time_of_day = v1.loc[shared, "time_of_day"]
    print(f"v1 time dtype: {v1['time'].dtype}; v0 time dtype: {v0.dtype}")
    v1_time = v1.loc[shared, "time"]
    v1_has_clock = (v1_time.dt.normalize() != v1_time).sum()
    print(f"v1 time values with a non-midnight clock: {v1_has_clock}")
    print(f"v1 time_of_day null: {int(time_of_day.isna().sum())} of {len(shared)}")
    suffixes = Counter(str(v)[8:] for v in time_of_day.dropna())
    print(f"v1 time_of_day offsets: {dict(suffixes)}")
    date = v1.loc[shared, "time"].dt.strftime("%Y-%m-%d")
    rebuilt = pd.to_datetime(
        date + "T" + time_of_day.fillna("12:00:00+00:00"), format="ISO8601", utc=True
    )
    mismatch = rebuilt != v0.loc[shared]
    print(f"rule mismatches: {int(mismatch.sum())} of {len(shared)}")
    for fid in list(shared[mismatch])[:5]:
        print(
            f"  {fid}: v0 {v0[fid]}, v1 date {date[fid]}, "
            f"time_of_day {time_of_day[fid]!r}"
        )


def _probe_v0(v1_frames):
    """Under 1.4, ask for v0 explicitly: does it answer, and how do times differ?"""
    print("\n### v0 request: get_time_series_metadata(USGS-02225500), api_version=v0")
    frame = _call_v0(
        "get_time_series_metadata",
        monitoring_location_id=DISCHARGE,
        parameter_code="00060",
    )
    if frame is not None:
        print(f"begin_utc present: {'begin_utc' in frame.columns}")
        print(f"columns: {list(frame.columns)}")

    for label in ("field_measurements_periodic", "bbox_field_measurements"):
        kwargs = next(k for name, _, k in CALLS if name == label)
        print(f"\n### v0 request: {label}, api_version=v0, compared with v1")
        frame = _call_v0("get_field_measurements", **kwargs)
        if frame is not None and label in v1_frames:
            _compare_field_measurement_times(frame, v1_frames[label])


def main(argv=None):
    """Run every call, print the report, and optionally save fixtures."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--save-fixtures", action="store_true")
    args = parser.parse_args(argv)

    version = dataretrieval.__version__
    major, minor = (int(part) for part in version.split(".")[:2])
    is_v1 = (major, minor) >= (1, 4)
    if args.save_fixtures and not is_v1:
        parser.error(f"--save-fixtures needs dataretrieval 1.4 or later, not {version}")

    print(f"## dataretrieval {version}")
    print(f"pandas {pd.__version__}, python {sys.version.split()[0]}")
    if args.save_fixtures:
        FIXTURE_DIR.mkdir(parents=True, exist_ok=True)

    frames = {}
    for label, name, kwargs in CALLS:
        print(f"\n### {label}: {name}({kwargs})")
        result, caught = _call(getattr(waterdata, name), **kwargs)
        _print_warnings(caught)
        if isinstance(result, Exception):
            print(f"exception: {type(result).__name__}: {result}")
            continue
        frame, metadata = result
        frames[label] = frame
        print(f"url: {getattr(metadata, 'url', None)}")
        _print_frame(frame)
        if name == "get_monitoring_locations":
            _print_construction_dates(frame)
        if args.save_fixtures:
            _save_fixture(label, frame)

    if is_v1:
        _probe_v0(frames)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
