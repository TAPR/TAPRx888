#!/usr/bin/env python3
"""Report whether a board's SAVED zone fill differs from a fresh fill.

Usage: zone_fill_diff.py SAVED.kicad_pcb REFILLED.kicad_pcb

REFILLED is the same board after `kicad-cli pcb drc --refill-zones --save-board`.
For every zone and layer, the filled-polygon vertices of both files are compared
(rounded to 5 um). Any difference means the committed fill is stale: something
moved after the last refill. Releases always refill (scripts/build_release.sh),
so this is informational for the designer -- the committed file no longer shows
the copper that will ship. Expect occasional tiny diffs if the designer's KiCad
10.0.x differs from CI's.

Exit: 0 = fills match, 1 = fills differ, 2 = usage / parse error.
"""
import re
import sys

ROUND = 0.005  # mm


def fills(path):
    text = open(path, encoding="utf-8").read()
    out = {}
    for blk in text.split("\n\t(zone\n")[1:]:
        uuid = re.search(r'\(uuid "([^"]+)"\)', blk)
        if not uuid:
            continue
        net = re.search(r'\(net "([^"]*)"\)', blk)
        name = re.search(r'\(name "([^"]*)"\)', blk)
        label = (net.group(1) if net else "?") + (f" '{name.group(1)}'" if name else "")
        for fp in blk.split("(filled_polygon")[1:]:
            layer = re.search(r'\(layer "([^"]+)"\)', fp).group(1)
            end = fp.find("(filled_polygon")
            pts = re.findall(r"\(xy ([-\d.]+) ([-\d.]+)\)", fp if end < 0 else fp[:end])
            key = (uuid.group(1), layer)
            entry = out.setdefault(key, [label, set()])
            entry[1].update((round(float(x) / ROUND), round(float(y) / ROUND)) for x, y in pts)
    return out


def main():
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        saved, fresh = fills(sys.argv[1]), fills(sys.argv[2])
    except (OSError, AttributeError) as exc:
        print(f"ERROR: could not parse zone fills: {exc}", file=sys.stderr)
        return 2
    diffs = []
    for key in sorted(set(saved) | set(fresh)):
        label = (saved.get(key) or fresh.get(key))[0]
        a = saved.get(key, [label, set()])[1]
        b = fresh.get(key, [label, set()])[1]
        delta = a ^ b
        if delta:
            xs = [p[0] * ROUND for p in delta]
            ys = [p[1] * ROUND for p in delta]
            diffs.append(f"  {label} on {key[1]}: {len(delta)} vertices differ, "
                         f"around x {min(xs):.2f}..{max(xs):.2f}, y {min(ys):.2f}..{max(ys):.2f} mm")
    if not diffs:
        print("Zone fill: saved fill matches a fresh fill.")
        return 0
    print(f"Zone fill is STALE: {len(diffs)} zone layer(s) differ from a fresh fill.")
    print("\n".join(diffs))
    return 1


if __name__ == "__main__":
    sys.exit(main())
