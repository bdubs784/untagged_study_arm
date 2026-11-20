#!/usr/bin/env python3
"""
Offline check of relocate's planning: from a few start spots, plan the grab and then relocate's set-down toward a grid
of targets with the real planner, table model and safety map (a copy of the Pi's data folder). Nothing moves.

    python study2_search/eval/relocate_plan_check.py --data <copy of the Pi's untagged_study_data>

Prints, per start and target: whether a set-down plan was found, how far its spot is from the target (relocate walks
the rest over another round), and the planning time. Nov 17: 45/45 planned, most exactly on target.
"""
import argparse
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "arm", "pi"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    a = ap.parse_args()
    from armlab.state import S
    S.data_dir = a.data
    S.exact_table = True
    from armlab import tablecheck
    from armlab.modes import grasp as G
    from armlab.safety import Zone
    from armlab.grasp import set_limits
    check = tablecheck.load()
    w = check.w
    set_limits(Zone(20))
    ax = w.axis[:2]

    def at(r, b):
        xy = ax + r * np.array([math.cos(math.radians(b)), math.sin(math.radians(b))])
        return np.array([xy[0], xy[1], w.table_height(*xy) + 50.8])
    starts = {"(285, +45)": at(285, 45), "(330, -2)": at(330, -2), "(278, -40)": at(278, -40)}
    targets = [(r, b) for r in (250, 300, 340) for b in (-40, -20, 0, 20, 45)]
    rng = np.random.default_rng(1)
    tot = ok = 0
    for name, xyz in starts.items():
        cube = {"xyz": xyz, "yaw_deg": 0.0}
        p = G.plan_best(w, check, cube, 20, grasp_margin=12.0, hover_floor=G.HOVER_CLEAR_MM)
        if "why" in p:
            print(f"start {name}: no grab plan")
            continue
        for r, b in targets:
            tgt = at(r, b)[:2]
            G.CARRY_TO_XY = tgt
            t0 = time.time()
            d, plan = G.xy_shift(w, check, cube, p, 20, 12.0, rng, dq=None, floor=0.0)
            tot += 1
            if d is None:
                print(f"start {name} -> ({r}, {b:+d}): no set-down plan")
                continue
            ok += 1
            off = float(np.linalg.norm(np.array(plan["spot"][:2]) - tgt))
            print(f"start {name} -> ({r}, {b:+d}): set-down {off:.0f} mm short of the target, {time.time() - t0:.1f} s")
    G.CARRY_TO_XY = None
    print(f"planned {ok}/{tot}")


if __name__ == "__main__":
    main()
