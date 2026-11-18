"""
relocate: move the block to (about) a given table spot with ordinary grabs. For the search experiment
(logs/search_experiment_plan.md): it puts the block somewhere new so the next search starts without knowing where.

    python3 arm.py relocate --data $HOME/untagged_study_data --locator untagged --hunt off --no-blind --no-watch \\
        --hand-rel --height-stop --to 250,-120            (table mm)   or   --to-polar 280,-35   (mm out, bearing deg)

Each round is a normal grab (grasp's mode_grasp: find, plan, hover, grab, squeeze check) whose carry aims at the spot
instead of the small nudge: the set-down nearest the spot along the straight line toward it that passes show's own
checks (inside the practice area, clear of the way home, reachable, pickable afterwards). Up to --rounds rounds, until
the block lands within --within mm of the spot. Accuracy doesn't matter much: the set-down look reports where it really
landed, and the next search never sees the target. If a round can't see the block after setting it down, relocate stops
(it may have tipped over) and says so.
"""
import json
import math
import os

import numpy as np

from ..cube import CUBE_MM
from ..errors import ArmError
from ..state import S
from . import grasp as G

ROUNDS = 1                 # one grab by default (Nov 17): a person moves it by hand if it lands too far off
WITHIN_MM = 25.0
STANDING_TOL_MM = 6.0      # the set-down look's top height must be this close to CUBE_MM (standing: within ~3)


def parse_target(args, w):
    """(x, y) table mm from --to x,y or --to-polar r,bearing."""
    if getattr(args, "to", None):
        try:
            x, y = (float(v) for v in str(args.to).split(","))
        except ValueError:
            raise ArmError("--to wants x,y in table mm, e.g. --to 250,-120")
        return np.array([x, y])
    if getattr(args, "to_polar", None):
        try:
            r, b = (float(v) for v in str(args.to_polar).split(","))
        except ValueError:
            raise ArmError("--to-polar wants mm-out,bearing-deg, e.g. --to-polar 280,-35")
        return np.asarray(w.axis[:2], float) + r * np.array([math.cos(math.radians(b)), math.sin(math.radians(b))])
    raise ArmError("relocate needs --to x,y or --to-polar r,bearing")


def polar_text(w, xy):
    d = np.asarray(xy[:2], float) - w.axis[:2]
    return f"{float(np.hypot(*d)):.0f} mm out, bearing {float(np.degrees(np.arctan2(d[1], d[0]))):+.0f}"


def last_outcome():
    path = G.LAST_RUN_PATH[0]
    if not path or not os.path.exists(path):
        return path, {}
    try:
        return path, (json.load(open(path)).get("outcome") or {})
    except (OSError, ValueError):
        return path, {}


def mode_relocate(args):
    from ..tablecheck import load
    w = load().w
    target = parse_target(args, w)
    if not G.in_practice_area(w, [target[0], target[1], 0.0]):
        raise ArmError(f"relocate refused: {polar_text(w, target)} is outside the set-down area "
                       f"({G.PRACTICE_R[0]:.0f}-{G.PRACTICE_R[1]:.0f} mm out, bearing {G.PRACTICE_BEARING[0]:+.0f} to "
                       f"{G.PRACTICE_BEARING[1]:+.0f})")
    rounds = int(getattr(args, "rounds_relocate", None) or ROUNDS)
    within = float(getattr(args, "within", None) or WITHIN_MM)
    args.grab, args.dry, args.hover, args.snap = True, False, False, False
    args.search = None                        # relocate's own finding uses the normal search
    print(f"Relocate: the block to {polar_text(w, target)} (x {target[0]:.0f} y {target[1]:.0f}), "
          f"within {within:.0f} mm, at most {rounds} rounds")
    report = {"target": [round(float(v), 1) for v in target], "rounds": []}
    was = G.CARRY_TO_XY
    G.CARRY_TO_XY = target
    try:
        for i in range(1, rounds + 1):
            print(f"\n=== relocate round {i} of {rounds} ===")
            G.LAST_RUN_PATH[0] = None
            G.mode_grasp(args)
            path, o = last_outcome()
            found = o.get("found_xyz")
            report["rounds"].append({"run": path and os.path.basename(path), "result": o.get("result"),
                                     "landed": found})
            held = o.get("held")
            if held is False or (held is None and not o.get("carried")):     # squeeze unread: the carry decides
                raise ArmError(f"relocate: round {i} did not pick the block up ({o.get('result') or 'no result'})")
            if found is None:
                raise ArmError(f"relocate: after round {i} no camera saw the block where it was set down. It may have "
                               "tipped over: check it before the next search.")
            top = float(found[2]) - float(w.table_height(found[0], found[1]))
            if abs(top - CUBE_MM) > STANDING_TOL_MM:                         # on its side the top is ~11 mm lower
                raise ArmError(f"relocate: after round {i} the block's top reads {top:.0f} mm up, not ~{CUBE_MM:.0f}: "
                               "it may have tipped over. Stand it up before the next search.")
            off = float(np.linalg.norm(np.asarray(found[:2], float) - target))
            print(f"   landed at {polar_text(w, found)}, {off:.0f} mm from the target")
            if off <= within:
                break
        report["landed"] = report["rounds"][-1]["landed"]
        report["off_mm"] = round(off, 1)
        return report
    finally:
        G.CARRY_TO_XY = was
        folder = os.path.join(S.data_dir, "relocate_runs")
        os.makedirs(folder, exist_ok=True)
        import time
        json.dump(report, open(os.path.join(folder, time.strftime("relocate_%Y%m%d_%H%M%S.json")), "w"), indent=1)
