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

    Reporting a warning can itself fail: a filter may turn it into an error
    (``-W error``), or the debug log may not be writable. Every warning is
    still offered first. Then, if the call raised, its exception wins and
    carries each failure as a note; otherwise the first failure is raised.
    """
    caught: list[warnings.WarningMessage] = []
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            result = function(**kwargs)
    except Exception as exc:
        for problem in _report(caught, debug_logger):
            exc.add_note(f"while reporting a dataretrieval warning: {problem!r}")
        raise
    problems = _report(caught, debug_logger)
    if problems:
        raise problems[0]
    return result


def _report(caught, debug_logger) -> list[Exception]:
    """Offer each recorded warning; return what failed, in order.

    Called after the recording block, so a re-raised warning is not recorded
    again and dropped.
    """
    problems = []
    for item in caught:
        try:
            if debug_logger is not None:
                debug_logger(
                    f"dataretrieval warning: {item.category.__name__}: {item.message}"
                )
            else:
                warnings.warn_explicit(
                    item.message, item.category, item.filename, item.lineno
                )
        except Exception as problem:  # any failure is returned to the caller
            problems.append(problem)
    return problems


def check_time_series_metadata_shape(frame: pd.DataFrame) -> None:
    """Refuse v0-shaped time-series metadata: v1 dropped ``begin_utc``."""
    if "begin_utc" in frame.columns:
        raise WaterDataApiVersionError(_V0_MESSAGE)
