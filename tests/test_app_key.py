"""The Water Data app key: carried into every call, and never written out.

Review Focus 3: with a fake key embedded, no stream or file the CLI writes
contains it. No test here uses a real key.
"""

from __future__ import annotations

import importlib.util
import runpy
import sys
import types
from pathlib import Path

import dataretrieval
import pytest
from waterdata_v1_fixtures import use_fixtures

from hydrotoolbox_dataretrieval import app, app_key, cli

FAKE = "fake-key-for-tests-0123"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
WRITE_APP_KEY = PROJECT_ROOT / "scripts" / "write_app_key.py"
BBOX = ["-82.859", "31.899", "-82.013", "32.947"]
ALL_FUNCTIONS = {
    "get_daily",
    "get_time_series_metadata",
    "get_monitoring_locations",
    "get_field_measurements",
}


@pytest.fixture
def v1_frames(fake_waterdata):
    """Frames that let station discovery and discharge add-data succeed."""
    use_fixtures(
        fake_waterdata,
        get_daily="daily_discharge",
        get_time_series_metadata="ts_metadata_discharge",
        get_monitoring_locations="bbox_locations_gw",
        get_field_measurements="bbox_field_measurements",
    )
    return fake_waterdata


@pytest.fixture
def no_user_key(monkeypatch, tmp_path):
    """No API key from the environment or a dataretrieval config file."""
    monkeypatch.delenv("API_USGS_PAT", raising=False)
    monkeypatch.setenv("DATARETRIEVAL_CONFIG", str(tmp_path / "absent.toml"))


def _embed(monkeypatch, key):
    monkeypatch.setattr(app_key, "embedded_app_key", lambda: key)


def _bundle_xml(save_in):
    """Station discovery and add-data in one request, as the Toolbox sends."""
    return (
        '<function name="GetNWISStations"><arguments>'
        f"<SaveIn>{save_in}</SaveIn><DataType>gw_periodic</DataType>"
        "<region><northbc>32.947</northbc><southbc>31.899</southbc>"
        "<eastbc>-82.013</eastbc><westbc>-82.859</westbc>"
        "<projection>EPSG:4326</projection></region>"
        "</arguments></function>"
        '<function name="GetNWISDailyDischarge"><arguments>'
        f"<SaveIn>{save_in}</SaveIn><stationid>02225500</stationid>"
        "</arguments></function>"
    )


def _run_every_entry_point(tmp_path, log=None):
    """Run xml-compat (bundle), add-data and create-new-project through app.main."""
    debug = ["--debug", "--debug-log", str(log)] if log else []
    statuses = [
        app.main(["xml-compat", *debug, "--xml", _bundle_xml(tmp_path / "xml")]),
        app.main(["add-data", "discharge", "--output-dir", str(tmp_path / "add")]),
        app.main(
            [
                "create-new-project",
                "--wf",
                "gw_periodic",
                "--bbox",
                *BBOX,
                "--output-dir",
                str(tmp_path / "create"),
            ]
        ),
    ]
    assert statuses == [0, 0, 0]


def test_no_key_opens_no_configure_block(v1_frames, no_user_key, monkeypatch, tmp_path):
    """Without a key, dataretrieval is left exactly as the user configured it."""
    _embed(monkeypatch, None)
    calls = []
    real_configure = dataretrieval.configure

    def spy(*configurations):
        calls.append(configurations)
        return real_configure(*configurations)

    monkeypatch.setattr(dataretrieval, "configure", spy)

    status = app.main(["add-data", "discharge", "--output-dir", str(tmp_path)])

    assert status == 0
    assert calls == []
    assert {key for _, key in v1_frames.keys} == {None}


def test_embedded_key_wraps_every_call(v1_frames, no_user_key, monkeypatch, tmp_path):
    """Every call from every entry point sends the embedded key."""
    _embed(monkeypatch, FAKE)

    _run_every_entry_point(tmp_path)

    assert {name for name, _ in v1_frames.keys} == ALL_FUNCTIONS
    assert {key for _, key in v1_frames.keys} == {FAKE}


def test_configure_block_beats_user_env(v1_frames, monkeypatch, tmp_path):
    """The embedded key wins over a user's own API_USGS_PAT."""
    monkeypatch.setenv("API_USGS_PAT", "user-key")
    _embed(monkeypatch, FAKE)

    status = app.main(["add-data", "discharge", "--output-dir", str(tmp_path)])

    assert status == 0
    assert {key for _, key in v1_frames.keys} == {FAKE}


def test_without_an_embedded_key_the_user_key_applies(v1_frames, monkeypatch, tmp_path):
    """An unkeyed build leaves the user's own API_USGS_PAT in effect."""
    monkeypatch.setenv("API_USGS_PAT", "user-key")
    _embed(monkeypatch, None)

    status = app.main(["add-data", "discharge", "--output-dir", str(tmp_path)])

    assert status == 0
    assert {key for _, key in v1_frames.keys} == {"user-key"}


@pytest.mark.parametrize(("key", "state"), [(FAKE, "embedded"), (None, "none")])
def test_debug_reports_state_not_value(
    no_user_key, monkeypatch, tmp_path, capsys, key, state
):
    """Review Focus 3: --debug names the key state, never the key."""
    _embed(monkeypatch, key)
    log = tmp_path / "debug.log"

    status = cli.run_cli(
        ["xml-compat", "--debug", "--debug-log", str(log), "--xml", "<function"]
    )

    captured = capsys.readouterr()
    assert status == 1
    assert f"[htdr-cli debug] Water Data app key: {state}" in captured.err.splitlines()
    assert f"[htdr-cli debug] Water Data app key: {state}" in log.read_text(
        encoding="utf-8"
    )
    assert FAKE not in captured.out + captured.err + log.read_text(encoding="utf-8")


def test_key_absent_from_outputs(v1_frames, no_user_key, monkeypatch, tmp_path, capsys):
    """Review Focus 3: no written file, stream or debug log carries the key."""
    _embed(monkeypatch, FAKE)
    log = tmp_path / "debug.log"

    _run_every_entry_point(tmp_path, log=log)

    captured = capsys.readouterr()
    written = [path for path in tmp_path.rglob("*") if path.is_file()]
    assert {path.suffix for path in written} >= {".csv", ".shp", ".dbf", ".log"}
    assert [path for path in written if FAKE.encode() in path.read_bytes()] == []
    assert FAKE not in captured.out + captured.err


def test_version_output_has_no_key(monkeypatch, capsys):
    """Review Focus 3: --version prints the version only."""
    _embed(monkeypatch, FAKE)

    with pytest.raises(SystemExit) as exit_info:
        app.main(["--version"])

    captured = capsys.readouterr()
    assert exit_info.value.code == 0
    assert captured.out.strip() != ""
    assert FAKE not in captured.out + captured.err


def _fake_key_module(monkeypatch, module):
    monkeypatch.setitem(sys.modules, "hydrotoolbox_dataretrieval._app_key", module)


def test_embedded_app_key_reads_the_generated_module(monkeypatch):
    """The key comes from the generated _app_key module."""
    _fake_key_module(monkeypatch, types.SimpleNamespace(APP_KEY=FAKE))

    assert app_key.embedded_app_key() == FAKE


@pytest.mark.parametrize("value", ["", "  \n"], ids=["empty", "whitespace"])
def test_embedded_app_key_treats_blank_as_none(monkeypatch, value):
    """A blank key is no key, so no configure block opens."""
    _fake_key_module(monkeypatch, types.SimpleNamespace(APP_KEY=value))

    assert app_key.embedded_app_key() is None


def test_embedded_app_key_is_none_without_the_module(monkeypatch):
    """A source checkout or an unkeyed build has no _app_key module."""
    # A None entry in sys.modules makes the import raise ImportError.
    _fake_key_module(monkeypatch, None)

    assert app_key.embedded_app_key() is None


def _write_app_key_main():
    spec = importlib.util.spec_from_file_location("write_app_key", WRITE_APP_KEY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.main


def test_write_app_key_embeds_and_removes(tmp_path):
    """The key is written from the secret, or the file is removed without one."""
    main = _write_app_key_main()
    target = tmp_path / "_app_key.py"

    assert main({"WATERDATA_APP_KEY": FAKE}, target) == "embedded"
    assert runpy.run_path(str(target))["APP_KEY"] == FAKE

    assert main({}, target) == "none"
    assert not target.exists()

    assert main({"WATERDATA_APP_KEY": "  "}, target) == "none"
    assert not target.exists()


def test_write_app_key_strips_the_value(tmp_path):
    """A secret pasted with a trailing newline still embeds the bare key."""
    target = tmp_path / "_app_key.py"

    _write_app_key_main()({"WATERDATA_APP_KEY": f" {FAKE}\n"}, target)

    assert runpy.run_path(str(target))["APP_KEY"] == FAKE
