#!/usr/bin/env zsh
# Run the six README Commands-table invocations with a given CLI launcher.
# Usage: run_six.sh <outroot> <launcher...>
# Each command's exit code and stderr are logged to <outroot>/run.log.
OUT="$1"; shift
mkdir -p "$OUT"
LOG="$OUT/run.log"; : > "$LOG"
BBOX=(-82.859 31.899 -82.013 32.947)
run() {
  local name="$1"; shift
  print -r -- "== $name: $*" >> "$LOG"
  "$@" --output-dir "$OUT/$name" >> "$LOG" 2>&1
  print -r -- "EXIT $name=$?" >> "$LOG"
}
run create_new_project_discharge "$@" create-new-project --wf discharge --bbox $BBOX
run create_new_project_multi "$@" create-new-project --wf discharge --wf gw_daily --bbox $BBOX
run create_new_project_periodic_bbox "$@" create-new-project --wf gw_periodic --bbox $BBOX
run add_data_discharge "$@" add-data discharge --station-id 02225500
run add_data_daily "$@" add-data gw_daily --station-id 324209082430201
run add_data_periodic "$@" add-data gw_periodic --station-id 410947071344803 --start-date 1880-01-01 --end-date 2100-01-01
