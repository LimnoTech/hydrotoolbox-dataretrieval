"""DataFrame dtype helpers for Water Data workflow outputs."""

from __future__ import annotations

import pandas as pd


def _is_missing(value):
    """Return whether a scalar-like value is missing without tripping on lists."""
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def _has_only_hashable_values(series):
    """Return whether every non-missing value in a series can be a category."""
    for value in series:
        if _is_missing(value):
            continue
        try:
            hash(value)
        except TypeError:
            return False
    return True


def categorize_existing_columns(frame, column_names):
    """Convert selected existing DataFrame columns to pandas categorical dtype."""
    category_dtype = pd.CategoricalDtype()
    for column_name in column_names:
        if column_name not in frame.columns:
            continue
        if str(frame[column_name].dtype) == "category":
            continue
        if not _has_only_hashable_values(frame[column_name]):
            continue
        frame[column_name] = frame[column_name].astype(category_dtype)
    return frame


def format_construction_date(value):
    """Return a v1 ``construction_date`` string as v0.1.0 wrote it.

    v1 sends the raw ``YYYYMMDD``, ``YYYYMM`` or ``YYYY`` string; v0.1.0, on
    dataretrieval 1.1.2 and 1.3, wrote ``YYYY-MM-DD``, ``YYYY-01-01`` and
    blank. Month precision stays blank (2026-12-02 decision; open with Paul
    whether to write ``YYYY-MM-01``). Anything else passes through unchanged.
    """
    if not isinstance(value, str) or not value.isdigit():
        return value
    if len(value) == 8:
        return f"{value[:4]}-{value[4:6]}-{value[6:]}"
    if len(value) == 4:
        return f"{value}-01-01"
    if len(value) == 6:
        return None
    return value
