#!/usr/bin/env python3
"""
Does the search simulator's clock match the arm? For every Nov 16 untagged search, the real time from the first search
stop's turn to the end of the last stop's look, against search_sim.py's clock for the same stops. (In-sample: the clock
was fitted on these runs.)

    python report/scripts/search_sim_check.py --runs <grasp_runs>

Nov 17: 13 searches (1-10 stops), simulator minus real: mean +0.6 s, median +0.3 s, range -0.1 to +2.4 s.
"""
import argparse
import glob
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from search_sim import LOOK_S, TURN_S, TURN_S_PER_DEG  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", required=True)
    a = ap.parse_args()
    rows = []
    for f in sorted(glob.glob(os.path.join(a.runs, "grasp_*.json"))):
        o = json.load(open(f)).get("outcome") or {}
        if o.get("locator") != "untagged":
            continue
        ev = sorted((o.get("trace") or {}).get("events", []), key=lambda e: e[0])
        stops = [e for e in ev if isinstance(e[3], str) and e[3].startswith("search stop")]
        if not stops:
            continue
        looks = [e for e in ev if e[2] == "camera" and e[3] == "look" and e[0] >= stops[-1][1] - 0.05]
        if not looks:
            continue
        real = min(lk[1] for lk in looks) - stops[0][0]
        t, b = 0.0, 0.0
        for e in stops:
            nb = float(e[3].split()[-1])
            t += TURN_S_PER_DEG * abs(nb - b) + TURN_S + LOOK_S
            b = nb
        rows.append((os.path.basename(f)[6:-5], len(stops), real, t))
        print(f"{rows[-1][0]}: {len(stops)} stops, real {real:.1f} s, simulated {t:.1f} s")
    d = np.array([r[3] - r[2] for r in rows])
    print(f"simulated minus real over {len(rows)} searches: mean {d.mean():+.1f} s, median {np.median(d):+.1f} s, "
          f"range {d.min():+.1f} to {d.max():+.1f} s")


if __name__ == "__main__":
    main()
