"""Compare one output set against another: CSV headers/body and DBF schema/records.

Usage: python describe_differences.py <dirA> <dirB> <labelA> <labelB>

A description, not a check: it exits 0 whatever it finds. Named
compare_outputs.py until 2026-12-09, when Task 3.6's comparator took that name.
"""

import sys
from pathlib import Path

import shapefile

A, B, LA, LB = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]


def csv_parts(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    header = [ln for ln in lines if ln.startswith("#")]
    rest = [ln for ln in lines if not ln.startswith("#")]
    return header, rest[0] if rest else "", rest[1:]


def compare_csv(rel):
    ha, ca, ba = csv_parts(A / rel)
    hb, cb, bb = csv_parts(B / rel)
    print(f"### {rel}")
    print(f"header lines {LA}={len(ha)} {LB}={len(hb)}")
    for i, (x, y) in enumerate(zip(ha, hb)):
        if x != y:
            print(f"  header[{i}] {LA}: {x}\n  header[{i}] {LB}: {y}")
    for extra, lab in ((ha[len(hb):], LA), (hb[len(ha):], LB)):
        for x in extra:
            print(f"  header only {lab}: {x}")
    if ca != cb:
        print(f"  columns {LA}: {ca}\n  columns {LB}: {cb}")
    else:
        print(f"  columns same: {ca}")
    print(f"body rows {LA}={len(ba)} {LB}={len(bb)}")
    sa, sb = set(ba), set(bb)
    print(f"  rows only in {LA}={len(sa - sb)} only in {LB}={len(sb - sa)}")
    if ca == cb:
        for x, y in zip(ba, bb):
            if x != y:
                print(f"  first differing row\n    {LA}: {x}\n    {LB}: {y}")
                break
    print(f"  first row {LA}: {ba[0] if ba else ''}")
    print(f"  first row {LB}: {bb[0] if bb else ''}")
    print(f"  last row  {LA}: {ba[-1] if ba else ''}")
    print(f"  last row  {LB}: {bb[-1] if bb else ''}")


def compare_dbf(rel):
    ra, rb = shapefile.Reader(str(A / rel)), shapefile.Reader(str(B / rel))
    fa, fb = ra.fields[1:], rb.fields[1:]
    print(f"### {rel}")
    if [tuple(f) for f in fa] != [tuple(f) for f in fb]:
        print(f"  fields {LA}: {[tuple(f) for f in fa]}")
        print(f"  fields {LB}: {[tuple(f) for f in fb]}")
    else:
        print(f"  fields same ({len(fa)})")
    recs_a, recs_b = ra.records(), rb.records()
    print(f"  records {LA}={len(recs_a)} {LB}={len(recs_b)}")
    names = [f[0] for f in fa]
    if [f[0] for f in fa] == [f[0] for f in fb]:
        diffs = {}
        for x, y in zip(recs_a, recs_b):
            for n, vx, vy in zip(names, list(x), list(y)):
                if vx != vy:
                    diffs.setdefault(n, []).append((vx, vy))
        for n, pairs in diffs.items():
            print(f"  field {n}: {len(pairs)} records differ, e.g. {pairs[:3]}")
        if not diffs:
            print("  record values identical")
    ga = [s.points for s in ra.shapes()]
    gb = [s.points for s in rb.shapes()]
    nd = sum(1 for x, y in zip(ga, gb) if x != y)
    print(f"  geometries differing: {nd}")
    if nd:
        x, y = next((x, y) for x, y in zip(ga, gb) if x != y)
        print(f"    e.g. {LA}={x} {LB}={y}")


for p in sorted(A.rglob("*")):
    rel = p.relative_to(A)
    if not p.is_file() or not (B / rel).exists() or (p.read_bytes() == (B / rel).read_bytes()):
        continue
    if p.suffix == ".csv":
        compare_csv(rel)
    elif p.suffix == ".dbf":
        compare_dbf(rel.with_suffix(".shp"))
