#!/usr/bin/env python3
"""
The agent's answers against the hidden ones, on the bars in logs/PLAN.md.

    python study1_find_block/scoring/score.py <answers folder> agent_answers.json

Only kept spots count (the two cap-on reads agreed), and only those whose tag fit is at most 3 px. Far spots pass within 15 mm and 5 deg, hover spots within 5 mm.
The error is the distance between the two top-face centres (sideways and height together); the turn error is
folded for a square block. A spot where find_block returned nothing, raised, or broke the contract fails. Go if at
least 70% of the kept spots pass (the Nov 18 go/no-go).
"""
import argparse
import json
import os

import numpy as np

BARS = {"far": (15.0, 5.0), "hover": (5.0, None)}
GO_SHARE = 0.70
MAX_TRUTH_PX = 3.0              # an answer whose own tag fit is worse than this isn't trustworthy truth (Nov 16:
                                # both tower cameras on one far tag fit 8-9 px with the height ~10 mm off)


def fold(d):
    return (d + 45.0) % 90.0 - 45.0


def grade(truth, got, kind):
    """{pass, err_mm, side_mm, up_mm, turn_deg} for one spot; got is find_block's reply or None."""
    if not got:
        return {"pass": False, "err_mm": None, "side_mm": None, "up_mm": None, "turn_deg": None}
    t, g = np.asarray(truth["xyz"], float), np.asarray(got["xyz"], float)
    mm, deg = BARS[kind]
    err = float(np.linalg.norm(g - t))
    turn = abs(fold(float(got["yaw_deg"]) - float(truth["yaw_deg"])))
    ok = err <= mm and (deg is None or turn <= deg)
    return {"pass": ok, "err_mm": err, "side_mm": float(np.hypot(*(g - t)[:2])), "up_mm": float(g[2] - t[2]),
            "turn_deg": turn}


def score(answers_dir, agent, offset_mm=None, agree=None):
    man = [m for m in json.load(open(os.path.join(answers_dir, "manifest.json"))) if m.get("kept")]
    rows = []
    for m in man:
        truth = json.load(open(os.path.join(answers_dir, m["folder"], "answer.json")))
        px = max((r.get("px", 0.0) for r in truth.get("reads", [])), default=0.0)
        if px > MAX_TRUTH_PX:
            print(f"{m['spot']} ({m['folder']}): skipped, its tag fit {px:.1f} px is over {MAX_TRUTH_PX:g}")
            continue
        if agree is not None:                      # stricter than the limits the spot was kept with
            ag = truth.get("agree", {})
            if not (ag.get("sideways_mm", 1e9) <= agree[0] and ag.get("height_mm", 1e9) <= agree[0]
                    and ag.get("turn_deg", 1e9) <= agree[1]):
                print(f"{m['spot']} ({m['folder']}): skipped, its two lid-on reads differ more than {agree[0]:g} mm / {agree[1]:g} deg")
                continue
        if offset_mm is not None:                  # a better-measured cap offset than the one the spot was taken with
            truth = dict(truth, xyz=list(truth["xyz"][:2]) + [truth["xyz"][2] + truth.get("offset_mm", 0.0) - offset_mm])
        kind = truth.get("kind", m.get("kind", "far"))
        a = agent.get(m["folder"], {})
        g = grade(truth, a.get("answer"), kind)
        g.update(folder=m["folder"], spot=m["spot"], kind=kind, s=a.get("s"), error=a.get("error"))
        rows.append(g)
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("answers")
    ap.add_argument("agent_answers")
    ap.add_argument("--offset-mm", type=float, default=None,
                    help="the cap's tag face above the block's top, if measured better than when the spots were taken")
    ap.add_argument("--agree", type=float, nargs=2, metavar=("MM", "DEG"), default=None,
                    help="count only spots whose two lid-on reads agree this closely (e.g. 1 1, the original limits)")
    a = ap.parse_args()
    rows = score(a.answers, json.load(open(a.agent_answers)), a.offset_mm, a.agree)
    for r in rows:
        if r["err_mm"] is None:
            what = "no answer" + (f" ({r['error']})" if r.get("error") else "")
        else:
            what = (f"{r['err_mm']:5.1f} mm (sideways {r['side_mm']:.1f}, height {r['up_mm']:+.1f}), "
                    f"turn {r['turn_deg']:.1f} deg")
        t = "" if r["s"] is None else f"  {r['s']:.2f} s"
        print(f"{r['spot']:6s} {r['kind']:5s} {'PASS' if r['pass'] else 'fail'}  {what}{t}")
    if not rows:
        print("no kept spots")
        return
    for kind in ("far", "hover"):
        rs = [r for r in rows if r["kind"] == kind]
        if rs:
            seen = sum(r["err_mm"] is not None for r in rs)
            errs = [r["err_mm"] for r in rs if r["err_mm"] is not None]
            print(f"{kind}: {sum(r['pass'] for r in rs)} of {len(rs)} pass, found the block in {seen} of {len(rs)}"
                  + (f", median error {np.median(errs):.1f} mm" if errs else ""))
    share = sum(r["pass"] for r in rows) / len(rows)
    print(f"overall {share:.0%} of {len(rows)} kept spots pass -> " + ("GO" if share >= GO_SHARE else "NO GO")
          + f" (needs {GO_SHARE:.0%})")


if __name__ == "__main__":
    main()
