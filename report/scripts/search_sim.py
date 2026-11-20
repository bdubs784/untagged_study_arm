#!/usr/bin/env python3
"""
Offline simulator for untagged search strategies: score any strategy on many random block spots in seconds, using the
visibility rule calibrated on the real Nov 16 search looks (blind_map.py: 39/40 agree) and a clock fitted on the
same runs (a base turn costs TURN_S_PER_DEG per degree + TURN_S, each still look LOOK_S more).

    python report/scripts/search_sim.py --world <world.json> [--home <home_pose.json>] [--n 500] [--seed 1] \
        [--strategy original --strategy patch --strategy <folder with search_strategy.py>] [--out report/results]

Each simulated test is a real searchtest: the look from home, then (if not seen) the look from the search pose at the
start base, then the strategy's still looks, each fed the same history the arm would give it (found or not, and
find_block's answer when found: here the true spot). Spots are drawn uniformly over the search's target area
(PRACTICE_R x PRACTICE_BEARING, the area the stops were built to cover). Prints found rate, looks and seconds per
strategy, and writes search_sim.json. It is a model: it predicts, the arm decides (searchtest runs).
"""
import argparse
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "arm", "pi"))
from blind_map import DEFAULT_HOME, EDGE_PX, ARM_CLEAR_MM, seen  # noqa: E402
from armlab.world import World  # noqa: E402
from armlab.modes import grasp as G  # noqa: E402
from armlab.grasp import BASE_RANGE  # noqa: E402
from armlab.cube import CUBE_MM  # noqa: E402

TURN_S_PER_DEG, TURN_S = 0.084, 0.46      # fitted on 27 base moves between search stops, Nov 16
LOOK_S = 1.64                             # median from a stop to the end of its look (40 stops)
TO_SEARCH_POSE_S = 2.0                    # home -> search pose (arm move ~1.5 s) before the first search look


def random_spots(w, n, rng):
    """n spots uniform over the target area (r drawn so area, not radius, is uniform)."""
    r0, r1 = G.PRACTICE_R
    b0, b1 = G.PRACTICE_BEARING
    r = np.sqrt(rng.uniform(r0 ** 2, r1 ** 2, n))
    b = np.radians(rng.uniform(b0, b1, n))
    x, y = w.axis[0] + r * np.cos(b), w.axis[1] + r * np.sin(b)
    return np.array([[xi, yi, w.table_height(xi, yi) + CUBE_MM] for xi, yi in zip(x, y)])


class Sim:
    def __init__(self, w, home, edge=None, arm_clear=ARM_CLEAR_MM):
        self.w, self.edge, self.arm_clear = w, (EDGE_PX if edge is None else edge), arm_clear
        level = [G.ROLL_SLIDER, G.TRAVEL_GRIP]
        self.q_home, self.q_search = list(home) + level, list(G.SEARCH_POSE) + level
        self.cache = {}

    def vis(self, X, pose, b):
        key = (id(X), pose, round(float(b), 2))
        if key not in self.cache:
            self.cache[key] = seen(self.w, X, self.q_home if pose == "home" else self.q_search, b, self.edge,
                                   self.arm_clear)
        return self.cache[key]

    def run(self, X, strategy, b0=0.0):
        """[(found, looks, seconds, stops)] per spot for one strategy (a name or a next_look function)."""
        lo, hi = BASE_RANGE
        info = {"base_range": (float(lo), float(hi)), "start_base": float(b0), "max_looks": G.SEARCH_MAX_LOOKS,
                "max_s": G.SEARCH_MAX_S, "original": G.untagged_plan(self.w, b0, "original"),
                "patch": G.untagged_plan(self.w, b0, "patch")}
        if isinstance(strategy, str):
            plan = G.untagged_plan(self.w, b0, strategy)
            nxt = lambda hist, info: plan[len(hist)] if len(hist) < len(plan) else None   # noqa: E731
        else:
            nxt = strategy
        home = self.vis(X, "home", b0)
        pose0 = self.vis(X, "search", b0)
        out = []
        for i in range(len(X)):
            if home[i]:
                out.append((True, 1, 0.0, []))
                continue
            t = TO_SEARCH_POSE_S + LOOK_S
            if pose0[i]:
                out.append((True, 2, t, []))
                continue
            hist, b, found = [], b0, False
            while len(hist) < G.SEARCH_MAX_LOOKS and t < G.SEARCH_MAX_S:
                try:
                    nb = nxt([dict(h) for h in hist], dict(info))
                except Exception:
                    break
                if nb is None:
                    break
                try:
                    nb = float(nb)
                except (TypeError, ValueError):
                    break
                if not math.isfinite(nb):
                    break
                nb = min(max(nb, lo), hi)
                t += TURN_S_PER_DEG * abs(nb - b) + TURN_S + LOOK_S
                b = nb
                hit = bool(self.vis(X, "search", nb)[i])
                look = {"base": round(nb, 2), "found": hit, "t": round(t, 2)}
                if hit:
                    look.update(xyz=[round(float(v), 1) for v in X[i]], yaw_deg=0.0, cams=["sim"])
                hist.append(look)
                if hit:
                    found = True
                    break
            out.append((found, 2 + len(hist), t, [h["base"] for h in hist]))
        return out


def summary(res):
    f = np.array([r[0] for r in res])
    looks = np.array([r[1] for r in res], float)
    secs = np.array([r[2] for r in res], float)
    searched = looks > 2
    return {"n": len(res), "found": float(f.mean()), "looks_median": float(np.median(looks[f])) if f.any() else None,
            "secs_mean_found": float(secs[f].mean()) if f.any() else None,
            "secs_p90_found": float(np.percentile(secs[f], 90)) if f.any() else None,
            "secs_mean_searched_found": float(secs[f & searched].mean()) if (f & searched).any() else None,
            "searched": float(searched.mean())}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--world", required=True)
    ap.add_argument("--home", default=None)
    ap.add_argument("--n", type=int, default=500)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--strategy", action="append", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    if a.out:
        os.makedirs(a.out, exist_ok=True)
    w = World(a.world)
    home = json.load(open(a.home))["pose"] if a.home else DEFAULT_HOME
    X = random_spots(w, a.n, np.random.default_rng(a.seed))
    sim = Sim(w, home)
    rows = {}
    for spec in a.strategy or ["original", "patch"]:
        strat = spec if spec in ("original", "patch") else G.load_search(spec)
        rows[spec] = summary(sim.run(X, strat))
        s = rows[spec]
        print(f"{spec:>10}: found {100 * s['found']:.1f}% of {s['n']}; searched {100 * s['searched']:.0f}%; "
              f"mean {s['secs_mean_found']:.1f} s when found (searched ones {s['secs_mean_searched_found'] or 0:.1f} s, "
              f"p90 {s['secs_p90_found']:.1f} s)")
    if a.out:
        json.dump({"n": a.n, "seed": a.seed, "clock": {"turn_s_per_deg": TURN_S_PER_DEG, "turn_s": TURN_S,
                                                       "look_s": LOOK_S}, "strategies": rows},
                  open(os.path.join(a.out, "search_sim.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
