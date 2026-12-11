"""Shared fixtures for the offline tests."""

from __future__ import annotations

import sys
import warnings
from dataclasses import dataclass, field

import dataretrieval.configuration
import pandas as pd
import pytest

WATERDATA_FUNCTIONS = (
    "get_daily",
    "get_time_series_metadata",
    "get_monitoring_locations",
    "get_field_measurements",
)


@dataclass
class FakeWaterdata:
    """What the patched ``dataretrieval.waterdata`` functions return and record.

    ``frames`` maps a function name to the frame it returns; ``warns`` maps a
    function name to warning messages it emits (as ``UserWarning``) before
    returning. ``calls`` records ``(function name, kwargs)`` in call order, and
    ``keys`` records ``(function name, API key in effect)`` at each call: the
    key dataretrieval's own request headers would carry.
    """

    frames: dict[str, pd.DataFrame] = field(default_factory=dict)
    warns: dict[str, list[str]] = field(default_factory=dict)
    calls: list[tuple[str, dict]] = field(default_factory=list)
    keys: list[tuple[str, str | None]] = field(default_factory=list)

    def function(self, name):
        """Return a fake for waterdata.<name> that records, warns and returns."""

        def fake(**kwargs):
            unknown = (set(self.frames) | set(self.warns)) - set(WATERDATA_FUNCTIONS)
            if unknown:
                raise KeyError(f"not a faked waterdata function: {sorted(unknown)}")
            self.calls.append((name, kwargs))
            self.keys.append((name, dataretrieval.configuration.api_key()))
            for message in self.warns.get(name, []):
                warnings.warn(message, UserWarning, stacklevel=2)
            return self.frames.get(name, pd.DataFrame()).copy(), {}

        fake.__name__ = name
        return fake


@pytest.fixture(autouse=True)
def no_embedded_app_key(monkeypatch):
    """No test sees an _app_key.py left in src/ by a keyed local build.

    A None entry in sys.modules makes its import raise ImportError, so
    embedded_app_key() returns None; the app-key tests embed a fake key.
    """
    monkeypatch.setitem(sys.modules, "hydrotoolbox_dataretrieval._app_key", None)


@pytest.fixture
def fake_waterdata(monkeypatch):
    """Replace the four waterdata functions the CLI calls, on the real module.

    Every entry point resolves ``dataretrieval.waterdata`` at call time, so
    ``xml-compat``, ``add-data`` and ``create-new-project`` all see the fakes.
    """
    from dataretrieval import waterdata

    fake = FakeWaterdata()
    for name in WATERDATA_FUNCTIONS:
        monkeypatch.setattr(waterdata, name, fake.function(name))
    return fake
