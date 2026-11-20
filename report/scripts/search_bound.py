#!/usr/bin/env python3
"""
How fast could a search be, by the calibrated model? A reference point for the search experiment's Discussion, never
given to the agent: a fixed list of still looks built greedily on the simulator (search_sim.py), each next stop the
base angle (2 deg grid) that finds the most of the not-yet-found spots per second of turning and looking, until every
spot is found. Built on one random sample of spots, scored on another.

    python report/scripts/search_bound.py --world <world.json> [--home <home_pose.json>] [--n 1500] --out report/results

It is only as good as the model (visibility rule 39/40 on the Nov 16 looks, a fitted clock); a strategy that adapts
to what it saw, or one the model misjudges, can do differently on the arm.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "arm", "pi"))
from search_sim import (LOOK_S, TURN_S, TURN_S_PER_DEG, Sim, random_spots, summary)  # noqa: E402
from blind_map import DEFAULT_HOME  # noqa: E402
from armlab.world import World  # noqa: E402
from armlab.grasp import BASE_RANGE  # noqa: E402


def greedy_plan(sim, X, b0=0.0, step=2.0):
    """Base angles in order: each the one that finds the most remaining spots per second from the current base."""
    lo, hi = BASE_RANGE
    cands = np.arange(lo, hi + 1e-6, step)
    V = np.array([sim.vis(X, "search", b) for b in cands])          # [angle, spot]
    left = ~(sim.vis(X, "home", b0) | sim.vis(X, "search", b0))
    plan, b = [], b0
    while left.any():
        gain = (V & left).sum(axis=1)
        cost = TURN_S_PER_DEG * np.abs(cands - b) + TURN_S + LOOK_S
        k = int(np.argmax(gain / cost))
        if gain[k] == 0:
            break                                                    # what's left no look can see
        plan.append(float(cands[k]))
        left &= ~V[k]
        b = float(cands[k])
    return plan, int(left.sum())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--world", required=True)
    ap.add_argument("--home", default=None)
    ap.add_argument("--n", type=int, default=1500)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    if a.out:
        os.makedirs(a.out, exist_ok=True)
    w = World(a.world)
    home = json.load(open(a.home))["pose"] if a.home else DEFAULT_HOME
    sim = Sim(w, home)
    train = random_spots(w, a.n, np.random.default_rng(11))
    test = random_spots(w, a.n, np.random.default_rng(12))
    plan, unseen = greedy_plan(sim, train)
    print(f"model-best fixed order: {len(plan)} stops {[round(b) for b in plan]} "
          f"({unseen} of {a.n} training spots no look sees)")
    rows = {}
    for name, strat in (("original", "original"), ("patch", "patch"),
                        ("model-best", lambda h, i, p=plan: p[len(h)] if len(h) < len(p) else None)):
        rows[name] = summary(sim.run(test, strat))
        s = rows[name]
        print(f"{name:>10}: found {100 * s['found']:.1f}%; searched ones {s['secs_mean_searched_found']:.1f} s mean "
              f"(p90 over all found {s['secs_p90_found']:.1f} s)")
    if a.out:
        json.dump({"plan": plan, "n": a.n, "strategies": rows}, open(os.path.join(a.out, "search_bound.json"), "w"),
                  indent=1)


if __name__ == "__main__":
    main()
