"""The Water Data app key embedded in the exe, and the block that applies it.

The CI build for a release writes ``_app_key.py`` from a GitHub Actions secret
(``scripts/write_app_key.py``); it is git-ignored and never committed. A
source checkout or an unkeyed build has no such module and uses no key of its
own, so dataretrieval falls back to whatever the user has configured.
"""

from __future__ import annotations

import contextlib
from typing import Literal


def embedded_app_key() -> str | None:
    """Return the key the build embedded, or ``None`` if there is none."""
    try:
        # Generated only for a keyed build, so absent in a checkout.
        # pyrefly: ignore[missing-import]
        from hydrotoolbox_dataretrieval._app_key import APP_KEY
    except ImportError:
        return None
    key = str(APP_KEY).strip()
    return key or None


def app_key_state(key: str | None) -> Literal["embedded", "none"]:
    """Return what ``--debug`` may say about the key: never the key itself."""
    return "none" if key is None else "embedded"


def water_data_configuration(
    key: str | None,
) -> contextlib.AbstractContextManager[None]:
    """Return a block in which every dataretrieval call sends ``key``.

    The block outranks the user's ``API_USGS_PAT`` and config file. With no
    key, nothing is configured.
    """
    if key is None:
        return contextlib.nullcontext()
    # Imported here, as elsewhere in the package, so --help and --version do
    # not load dataretrieval.
    import dataretrieval

    return dataretrieval.configure(dataretrieval.Configuration(api_key=key))
