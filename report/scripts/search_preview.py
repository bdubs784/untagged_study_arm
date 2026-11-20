#!/usr/bin/env python3
"""
A SIMULATED stand-in for search_eval.py's results.jsonl, used to lay out the report's search table and figure
before the arm runs (kept for re-running that step). Every row is marked "preview"; search_analysis.py then stamps the table and the figure
SIMULATED PREVIEW. The real results.jsonl replaces it (same command, no flag).

    python report/scripts/search_preview.py --spots study2_search/eval/search_spots_baseline.json --world arm_data/world.json \
        --out report/results/preview_results.jsonl
    python report/scripts/search_analysis.py --results report/results/preview_results.jsonl --spots study2_search/eval/search_spots_baseline.json

original and patch: report/scripts/search_sim.py's predictions. "agent": the model-best fixed order from
report/scripts/search_bound.py (a stand-in for the agent's strategy, NOT the agent).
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

BOUND_ORDER = [-21.0, 19.0, 43.0, 53.0, -29.0, 23.0, -1.0, 55.0]     # search_bound.py, Nov 17


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--spots", required=True)
    ap.add_argument("--world", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    w = World(a.world)
    spots = json.load(open(a.spots))["spots"]
    X = np.array([[s["x"], s["y"], w.table_height(s["x"], s["y"]) + CUBE_MM] for s in spots])
    sim = Sim(w, DEFAULT_HOME)
    agent = lambda hist, info: BOUND_ORDER[len(hist)] if len(hist) < len(BOUND_ORDER) else None   # noqa: E731
    res = {"original": sim.run(X, "original"), "patch": sim.run(X, "patch"), "agent": sim.run(X, agent)}
    with open(a.out, "w") as f:
        for i, s in enumerate(spots):
            for st, rr in res.items():
                found, looks, secs = rr[i][0], rr[i][1], rr[i][2]
                f.write(json.dumps({"spot": s["spot"], "what": st, "rc": 0, "preview": True, "found": bool(found),
                                    "correct": True if found else None, "total_s": round(float(secs), 1),
                                    "n_looks": int(looks), "from_home": int(looks) == 0}) + "\n")
    print(f"wrote {a.out}: {len(spots)} spots x {len(res)} (SIMULATED)")


if __name__ == "__main__":
    main()
