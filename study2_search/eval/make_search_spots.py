#!/usr/bin/env python3
"""
The search experiment's test spots (logs/search_experiment_plan.md), drawn AFTER the agent's strategy is frozen, with a
fixed seed so anyone can redraw them.

    python study2_search/eval/make_search_spots.py --world <world.json> [--home <home_pose.json>] --n 24 --seed 20261118 \
        [--blind-share 0.33] --out study2_search/eval/search_spots.json

Spots are uniform over the set-down area (230-350 mm out, bearing -45..+50: what relocate accepts and the agent was told),
stratified so about --blind-share of them fall where the blind map says the original search can't see the block from
home (otherwise a few random spots might never test the gap the patch was made for). Each spot also carries the
simulator's predictions (report/scripts/search_sim.py) for original and patch, to compare with what the arm does.
"""
import argparse
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "report", "scripts"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "arm", "pi"))
from search_sim import Sim, random_spots  # noqa: E402
from blind_map import DEFAULT_HOME  # noqa: E402
from armlab.world import World  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--world", required=True)
    ap.add_argument("--home", default=None)
    ap.add_argument("--n", type=int, default=24)
    ap.add_argument("--seed", type=int, default=20261118)
    ap.add_argument("--blind-share", type=float, default=1 / 3)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    w = World(a.world)
    home = json.load(open(a.home))["pose"] if a.home else DEFAULT_HOME
    rng = np.random.default_rng(a.seed)
    pool = random_spots(w, 4000, rng)
    sim = Sim(w, home)
    orig = sim.run(pool, "original")
    patch = sim.run(pool, "patch")
    blind = np.array([not r[0] for r in orig])
    n_blind = int(round(a.n * a.blind_share))
    idx_b = rng.permutation(np.flatnonzero(blind))[:n_blind]
    idx_s = rng.permutation(np.flatnonzero(~blind))[:a.n - len(idx_b)]
    order = rng.permutation(np.concatenate([idx_b, idx_s]))
    # For the --hand placement check only (never a compared search): the base angles the model says see each spot,
    # the middle of the widest run of them first, so the check looks there before sweeping everything.
    from armlab.grasp import BASE_RANGE
    cands = np.arange(BASE_RANGE[0], BASE_RANGE[1] + 1e-6, 2.0)
    V = np.array([sim.vis(pool, "search", b) for b in cands])          # [angle, spot]

    def check_bases(i):
        ok = cands[V[:, i]]
        if not len(ok):
            return []
        runs, cur = [], [ok[0]]
        for b in ok[1:]:
            if b - cur[-1] <= 2.0 + 1e-6:
                cur.append(b)
            else:
                runs.append(cur)
                cur = [b]
        runs.append(cur)
        runs.sort(key=len, reverse=True)
        return [round(float(r[len(r) // 2]), 1) for r in runs[:3]]

    spots = []
    for k, i in enumerate(order, 1):
        x, y = float(pool[i][0]), float(pool[i][1])
        dx, dy = x - w.axis[0], y - w.axis[1]
        spots.append({"spot": f"T{k:02d}", "x": round(x, 1), "y": round(y, 1), "r_mm": round(math.hypot(dx, dy), 1),
                      "bearing_deg": round(math.degrees(math.atan2(dy, dx)), 1),
                      "original_blind_predicted": bool(blind[i]), "check_bases": check_bases(i),
                      "predicted": {"original": {"found": orig[i][0], "looks": orig[i][1], "s": round(orig[i][2], 1)},
                                    "patch": {"found": patch[i][0], "looks": patch[i][1], "s": round(patch[i][2], 1)}}})
    out = {"seed": a.seed, "n": len(spots), "blind_share": a.blind_share, "area": {"r_mm": [230, 350],
           "bearing_deg": [-45, 50]}, "spots": spots}
    json.dump(out, open(a.out, "w"), indent=1)
    print(f"{len(spots)} spots ({len(idx_b)} in the original's predicted blind zone) -> {a.out}")
    for s in spots:
        print(f"  {s['spot']}: x {s['x']:7.1f} y {s['y']:7.1f}  ({s['r_mm']:.0f} mm, {s['bearing_deg']:+.0f})"
              f"{'  [original blind]' if s['original_blind_predicted'] else ''}")


if __name__ == "__main__":
    main()
