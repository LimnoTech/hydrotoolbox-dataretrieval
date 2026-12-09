"""Shared fixtures for the offline tests."""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field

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
    returning. ``calls`` records ``(function name, kwargs)`` in call order.
    """

    frames: dict[str, pd.DataFrame] = field(default_factory=dict)
    warns: dict[str, list[str]] = field(default_factory=dict)
    calls: list[tuple[str, dict]] = field(default_factory=list)

    def function(self, name):
        """Return a fake for waterdata.<name> that records, warns and returns."""

        def fake(**kwargs):
            unknown = (set(self.frames) | set(self.warns)) - set(WATERDATA_FUNCTIONS)
            if unknown:
                raise KeyError(f"not a faked waterdata function: {sorted(unknown)}")
            self.calls.append((name, kwargs))
            for message in self.warns.get(name, []):
                warnings.warn(message, UserWarning, stacklevel=2)
            return self.frames.get(name, pd.DataFrame()).copy(), {}

        fake.__name__ = name
        return fake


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
