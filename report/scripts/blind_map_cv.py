#!/usr/bin/env python3
"""
How much of the blind map's 39/40 is fitting? Leave-one-out over the 40 real search looks of Nov 16: for each look,
pick the visibility thresholds (webcam edge px, torre edge px, arm clearance mm) that agree best with the other 39,
then predict the one left out.

    python report/scripts/blind_map_cv.py --world <world.json> --runs <grasp_runs>
"""
import argparse
import itertools
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "arm", "pi"))
from blind_map import calibrate, ARM_CLEAR_MM, EDGE_PX  # noqa: E402
from armlab.world import World  # noqa: E402
from armlab.modes import grasp as G  # noqa: E402

WEBCAM = (25, 50, 75, 100, 125, 150)
TORRE = (0, 10, 25, 50)
CLEAR = (16, 24, 28, 32, 36, 40, 48)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--world", required=True)
    ap.add_argument("--runs", required=True)
    a = ap.parse_args()
    w = World(a.world)
    q_search = list(G.SEARCH_POSE) + [G.ROLL_SLIDER, G.TRAVEL_GRIP]
    grid = list(itertools.product(WEBCAM, TORRE, CLEAR))
    pred = {}                                                      # params -> [predicted per look]
    truth = None
    for wc, tr, cl in grid:
        rows = calibrate(w, a.runs, q_search, {"webcam": float(wc), "torre": float(tr)}, float(cl))
        pred[(wc, tr, cl)] = np.array([p for *_, p in rows])
        truth = np.array([f for *_, f, _ in rows])
    n = len(truth)
    agree = {k: (v == truth) for k, v in pred.items()}
    full = max(agree, key=lambda k: agree[k].sum())
    loo = 0
    for i in range(n):
        mask = np.ones(n, bool)
        mask[i] = False
        best = max(agree, key=lambda k: (agree[k][mask].sum(), -abs(k[0] - EDGE_PX["webcam"]) - abs(k[2] - ARM_CLEAR_MM)))
        loo += int(agree[best][i])
    used = (int(EDGE_PX["webcam"]), int(EDGE_PX["torre"]), int(ARM_CLEAR_MM))
    print(f"{n} looks. Rule used (webcam {used[0]} px, torre {used[1]} px, arm {used[2]} mm): "
          f"{int(agree[used].sum()) if used in agree else '?'}/{n}. Best on all 40: {full} with {int(agree[full].sum())}/{n}.")
    print(f"Leave-one-out (thresholds re-fitted without the look they predict): {loo}/{n}")
    base = int(max(truth.sum(), n - truth.sum()))
    noarm = calibrate(w, a.runs, q_search, EDGE_PX, 0.0)
    noarm_ok = sum(1 for *_, f, p in noarm if f == p)
    print(f"For scale: always guessing the commoner outcome gets {base}/{n}; the same edges but ignoring the arm "
          f"(clearance 0 mm) get {noarm_ok}/{n}")


if __name__ == "__main__":
    main()
