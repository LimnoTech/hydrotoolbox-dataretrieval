"""Load the captured Water Data API v1 frames under ``fixtures/waterdata_v1/``.

They are what dataretrieval 1.5 returned on 2026-12-09 for the CLI's own
calls (``probe.py --save-fixtures`` in ``examples/sandbox/dataretrieval_1_4``).
``dtypes.json`` holds each frame's dtypes as captured, and the loader restores
them. A helper module, not a conftest fixture, so test modules can also use
it at collection time (parametrization).
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import geopandas as gpd
import pandas as pd

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "waterdata_v1"
DTYPES = json.loads((FIXTURES / "dtypes.json").read_text(encoding="utf-8"))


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


def use_fixtures(fake_waterdata, **labels):
    """Make each named waterdata function return the named fixture frame."""
    for function_name, label in labels.items():
        fake_waterdata.frames[function_name] = load_fixture(label)
