"""The one path every dataretrieval call takes: warning routing and the v0 guard."""

from __future__ import annotations

import warnings
from collections.abc import Callable
from typing import TypeVar

import pandas as pd

T = TypeVar("T")

_V0_MESSAGE = (
    "dataretrieval returned Water Data API v0 time-series metadata (begin_utc is "
    'present); this CLI requires v1. Remove api_version="v0" from the '
    "dataretrieval configuration."
)


class WaterDataApiVersionError(ValueError):
    """dataretrieval answered with Water Data API v0 data; the CLI needs v1."""


def call_waterdata(
    function: Callable[..., T],
    *,
    debug_logger: Callable[[str], None] | None = None,
    **kwargs,
) -> T:
    """Call one dataretrieval function, routing every warning it raises.

    With a ``debug_logger`` (``xml-compat --debug``), each warning becomes one
    debug line, so it never reaches stdout, which carries the XML response.
    Without one, each warning is re-raised with its original category and
    location, so Python shows it on stderr. None is dropped, including when
    the call raises.
    """
    caught: list[warnings.WarningMessage] = []
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            return function(**kwargs)
    finally:
        # After the recording block, so a re-raised warning is not recorded
        # again and dropped.
        for item in caught:
            if debug_logger is not None:
                debug_logger(
                    f"dataretrieval warning: {item.category.__name__}: {item.message}"
                )
            else:
                warnings.warn_explicit(
                    item.message, item.category, item.filename, item.lineno
                )


def check_time_series_metadata_shape(frame: pd.DataFrame) -> None:
    """Refuse v0-shaped time-series metadata: v1 dropped ``begin_utc``."""
    if "begin_utc" in frame.columns:
        raise WaterDataApiVersionError(_V0_MESSAGE)
