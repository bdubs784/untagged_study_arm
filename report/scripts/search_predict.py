#!/usr/bin/env python3
"""
Our simulator's predictions for a test's spots, the agent's frozen strategy included, written apart from the spots file
(which is frozen once drawn). search_analysis.py --predictions adds the agent to its simulator-vs-arm check.

    python report/scripts/search_predict.py --spots study2_search/eval/search_spots.json --world arm_data/world.json \
        --agent <frozen untagged/ folder> --out report/results/search_predictions_final.json
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "arm", "pi"))
from search_sim import Sim  # noqa: E402
from blind_map import DEFAULT_HOME  # noqa: E402
from armlab.world import World  # noqa: E402
from armlab.cube import CUBE_MM  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--spots", required=True)
    ap.add_argument("--world", required=True)
    ap.add_argument("--agent", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    sys.path.insert(0, os.path.abspath(a.agent))
    import search_strategy as agent                    # the frozen copy, imported by plain name as on the Pi
    w = World(a.world)
    spots = json.load(open(a.spots))["spots"]
    X = np.array([[s["x"], s["y"], w.table_height(s["x"], s["y"]) + CUBE_MM] for s in spots])
    sim = Sim(w, DEFAULT_HOME)
    res = {"original": sim.run(X, "original"), "patch": sim.run(X, "patch"), "agent": sim.run(X, agent.next_look)}
    out = {s["spot"]: {st: {"found": bool(r[i][0]), "looks": int(r[i][1]), "s": round(float(r[i][2]), 1)}
                       for st, r in res.items()} for i, s in enumerate(spots)}
    json.dump({"spots": a.spots, "agent": os.path.abspath(a.agent), "predicted": out}, open(a.out, "w"), indent=1)
    for st, r in res.items():
        f = np.array([x[0] for x in r])
        print(f"{st:8s} found {int(f.sum())}/{len(r)}, mean {np.mean([x[2] for x in r if x[0]]):.1f} s when found")


if __name__ == "__main__":
    main()
