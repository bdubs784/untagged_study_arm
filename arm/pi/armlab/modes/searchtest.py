"""
searchtest: one untagged search from home, no grab. For the search experiment (logs/search_experiment_plan.md).

    python3 arm.py searchtest --data $HOME/untagged_study_data --locator untagged --hunt off --no-blind --no-watch \\
        --hand-rel --height-stop --search patch            (or original, or a folder with search_strategy.py)

Every test starts the same way: the arm at home with the base at --start-base (default 0). If it is anywhere else it
first goes up to HIGH_POSE, turns the base and comes down home (grasp's own go_home). Then it looks from home; if no
camera sees the block it runs grasp's search with the chosen strategy (any --search starts blind: it never looks
where the block was last seen) and goes back home. Nothing is grabbed or carried; every move is grasp's own checked
move. Writes <data>/search_runs/search_<time>.json: the strategy, found or not, where, how long, every look.
"""
import json
import os
import time

import numpy as np

from ..errors import ArmError
from ..hardware import arm_angles
from ..state import S
from . import grasp as G

RUNS_DIR = "search_runs"


def at_home(zone, b0, now=None):
    now = arm_angles() if now is None else now
    return (max(abs(float(now[i]) - float(zone.home[i])) for i in range(3)) <= G.START_TOL_DEG
            and abs(float(now[5]) - b0) <= 1.0)


def to_home(zone, b0, speed):
    """Home, with the base at b0, by grasp's own moves (up high first unless it's already up or home)."""
    from .survey import set_hand
    if at_home(zone, b0):
        return
    now = arm_angles()
    set_hand(G.ROLL_SLIDER, G.TRAVEL_GRIP)
    if not any(max(abs(now[i] - q[i]) for i in range(3)) <= G.START_TOL_DEG for q in (zone.home, G.HIGH_POSE,
                                                                                      G.SEARCH_POSE)):
        raise ArmError(f"searchtest starts from home, HIGH_POSE or the search pose; the arm is at shoulder "
                       f"{now[0]:.0f} elbow {now[1]:.0f} wrist {now[2]:.0f}. Send it home first (arm.py go).")
    G.go_home(zone, b0, speed)


def run_file(data_dir, rec):
    folder = os.path.join(data_dir, RUNS_DIR)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, time.strftime("search_%Y%m%d_%H%M%S.json"))
    json.dump(rec, open(path, "w"), indent=1)
    return path


def block_text(w, cube):
    xyz = np.asarray(cube["xyz"], float)
    d = xyz[:2] - w.axis[:2]
    return (f"{float(np.hypot(*d)):.0f} mm out, bearing {float(np.degrees(np.arctan2(d[1], d[0]))):+.0f} deg, "
            f"x {xyz[0]:.0f} y {xyz[1]:.0f}")


def mode_searchtest(args):
    if S.locator != "untagged":
        raise ArmError("searchtest is for --locator untagged (with its switches)")
    G.untagged_ready()
    G.search_ready(args)
    from ..grasp import set_limits
    from ..motion import base_ready, check_ready
    from ..safety import Zone
    from ..tablecheck import load
    S.exact_table = True
    check = load()
    w = check.w
    zone = Zone(args.margin)
    set_limits(zone)
    b0 = float(getattr(args, "start_base", None) or 0.0)
    G.LAST_BLOCK.clear()
    check_ready(zone)
    base_ready(zone)
    to_home(zone, b0, args.speed)
    G.AGENT_CALLS.clear()
    G.SEARCH_LOG.clear()
    t0 = time.time()
    rec = {"when": time.strftime("%Y-%m-%d %H:%M:%S"), "strategy": G.search_name(), "start_base": b0,
           "label": getattr(args, "label", None)}
    _, off, fit, cube, _ = G.find_cube(w)
    if cube is None:                                         # maybe a frame from before the arm stopped
        G.wait_fresh(time.time())
        _, off, fit, cube, _ = G.find_cube(w)
    rec["from_home"] = cube is not None
    searched = False
    if cube is None:
        searched = True
        try:
            cube = G.search(w, zone, check, args.speed)
        finally:
            rec["search_s"] = round(time.time() - t0, 2)
            rec["looks"] = list(G.SEARCH_LOG)
            try:
                G.go_home(zone, b0, args.speed)
            except ArmError as e:
                rec["home_error"] = str(e)
                print(f"   (could not go back home: {e})")
    rec.update(found=cube is not None, total_s=round(time.time() - t0, 2), n_looks=2 + len(rec.get("looks", []))
               if searched else 1, agent_calls=list(G.AGENT_CALLS))
    if cube is not None:
        rec["xyz"] = [round(float(v), 1) for v in cube["xyz"]]
        rec["yaw_deg"] = round(float(cube.get("yaw_deg", 0.0)), 1)
        print("Found: " + block_text(w, cube) + (" (from home)" if not searched else
                                                  f" after {len(rec['looks'])} search looks"))
    else:
        print("Not found.")
    path = run_file(S.data_dir, rec)
    print(f"   {rec['strategy']}: {'found' if rec['found'] else 'NOT found'} in {rec['total_s']:.1f} s  ({path})")
    return rec
