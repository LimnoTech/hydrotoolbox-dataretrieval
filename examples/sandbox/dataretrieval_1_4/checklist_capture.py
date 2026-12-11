"""Capture the responses for docs/toolbox-test-checklist.md (Task 3.7).

    python checklist_capture.py <save_root>

Runs each checklist request through `pixi run -e default cli -- xml-compat`
with SaveIn under <save_root>, and writes <save_root>/results.json: each
request's XML, exit code, stdout and stderr. The committed
checklist_capture.json is that file with the record counts of the written
files added and <save_root> replaced by "<SaveIn root>". About 20 requests.
"""
import json, subprocess, sys
from pathlib import Path
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
REGION = ("<region><northbc>4116087.71455496</northbc><southbc>3971380.60224013</southbc>"
          "<eastbc>-9284994.6510355</eastbc><westbc>-9412819.34952669</westbc>"
          "<projection>+x_0=0 +y_0=0 +lon_0=0 +lat_1=0 +proj=merc +ellps=WGS84 +no_defs</projection></region>")
AEA = "+proj=aea +ellps=GRS80 +lon_0=-96 +lat_0=23.0 +lat_1=29.5 +lat_2=45.5 +x_0=0 +y_0=0 +datum=NAD83 +units=m"
def stations(dt, save):
    return (f"<function name='GetNWISStations'><arguments><DataType>{dt}</DataType>"
            f"<SaveIn>{save}</SaveIn><DesiredProjection>{AEA}</DesiredProjection>{REGION}</arguments></function>")
def add(fn, sid, save):
    return f"<function name='{fn}'><arguments><SaveIn>{save}</SaveIn><stationid>{sid}</stationid></arguments></function>"
cases = {
 "stations_discharge": stations("discharge", out/"stations_discharge"),
 "stations_gw_daily": stations("gw_daily", out/"stations_gw_daily"),
 "stations_gw_periodic": stations("gw_periodic", out/"stations_gw_periodic"),
 "add_discharge": add("GetNWISDailyDischarge", "02225500", out/"add_discharge"),
 "add_gw_daily": add("GetNWISDailyGroundwater", "324209082430201", out/"add_gw_daily"),
 "add_gw_periodic": add("GetNWISPeriodicGroundwater", "410947071344803", out/"add_gw_periodic"),
 "bundle": stations("discharge", out/"bundle") + add("GetNWISDailyDischarge", "02225500", out/"bundle"),
 "invalid_missing_savein": "<function name='GetNWISDailyDischarge'><arguments><stationid>02225500</stationid></arguments></function>",
 "invalid_malformed": "<function",
}
results = {}
for name, xml in cases.items():
    p = subprocess.run(["pixi", "run", "-e", "default", "cli", "--", "xml-compat", "--xml", xml], capture_output=True, text=True)
    results[name] = {"xml": xml, "exit": p.returncode, "stdout": p.stdout, "stderr": [l for l in p.stderr.splitlines() if not l.startswith((" WARN", "✨"))]}
    print(name, p.returncode, p.stdout.strip()[:300], flush=True)
p = subprocess.run(["pixi", "run", "-e", "default", "cli", "--", "xml-compat", "--debug", "--xml", "<function"], capture_output=True, text=True)
results["debug_state"] = {"exit": p.returncode, "stderr": [l for l in p.stderr.splitlines() if "app key" in l]}
print("debug_state", results["debug_state"])
(out / "results.json").write_text(json.dumps(results, indent=1, default=str))
