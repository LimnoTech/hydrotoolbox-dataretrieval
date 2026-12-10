"""Run the README Commands-table rows into a fresh output tree.

    python regenerate_outputs.py [out_root]

Runs this checkout's CLI (``python -m hydrotoolbox_dataretrieval`` with the
interpreter running this script) once per row, into ``<out_root>/<folder>``,
the folder names of ``dist/outputs``. Prints each command's exit code and
exits 1 if any failed. Each ``<out_root>/<folder>`` is deleted before its
command runs, so ``out_root`` set to ``dist/outputs`` replaces the committed
reference. It defaults to the git-ignored ``examples/outputs/regenerated``:
``dist/outputs`` is refreshed only after Paul Duda signs off. About 15
requests to the Water Data API.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

DEFAULT_OUT_ROOT = (
    Path(__file__).resolve().parents[1] / "examples" / "outputs" / "regenerated"
)
BBOX = ["-82.859", "31.899", "-82.013", "32.947"]

# (folder, arguments): README.md, "Commands", in table order.
ROWS = [
    (
        "create_new_project_discharge",
        ["create-new-project", "--wf", "discharge", "--bbox", *BBOX],
    ),
    (
        "create_new_project_multi",
        [
            "create-new-project",
            "--wf",
            "discharge",
            "--wf",
            "gw_daily",
            "--bbox",
            *BBOX,
        ],
    ),
    (
        "create_new_project_periodic_bbox",
        ["create-new-project", "--wf", "gw_periodic", "--bbox", *BBOX],
    ),
    ("add_data_discharge", ["add-data", "discharge", "--station-id", "02225500"]),
    ("add_data_daily", ["add-data", "gw_daily", "--station-id", "324209082430201"]),
    (
        "add_data_periodic",
        [
            "add-data",
            "gw_periodic",
            "--station-id",
            "410947071344803",
            "--start-date",
            "1880-01-01",
            "--end-date",
            "2100-01-01",
        ],
    ),
]


def main(argv=None):
    """Run every row; return 1 if any command exited non-zero."""
    args = sys.argv[1:] if argv is None else argv
    out_root = Path(args[0]) if args else DEFAULT_OUT_ROOT
    failed = 0
    for folder, arguments in ROWS:
        # A file left by an earlier run would otherwise survive into the
        # comparison and hide a file this run failed to write. A folder that
        # cannot be cleared (a file locked on Windows) stops the run.
        if (out_root / folder).exists():
            shutil.rmtree(out_root / folder)
        command = [
            sys.executable,
            "-m",
            "hydrotoolbox_dataretrieval",
            *arguments,
            "--output-dir",
            str(out_root / folder),
        ]
        status = subprocess.run(command, check=False).returncode
        print(f"EXIT {folder}={status}", flush=True)
        failed += status != 0
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
