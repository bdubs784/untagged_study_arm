#!/usr/bin/env python3
"""
One line per grab from the arm's run files, then totals per set of settings.

    python study1_find_block/trials/tally_grabs.py arm_data/grasp_runs                 every grasp_*.json in the folder
    python study1_find_block/trials/tally_grabs.py arm_data/grasp_runs --since 20261115_180000

Columns: when, the study switches it ran with, the raw squeeze (before the lift check can turn "not seen" into held;
the study scores on this plus the video), what the lift check saw, the program's own RESULT, the round's time, the
plan's time (seconds means the plan table was used; 20-40 s means it planned from scratch), and the shoulder/elbow/
wrist slack the cameras measured at the hover. Runs from before squeeze_raw existed show the squeeze after the lift
check with a "*" (not counted in the totals).
"""
import argparse
import glob
import json
import os
import statistics

SWITCHES = (("hunt", "off", "hunt off"), ("no_blind", True, "no-blind"), ("no_watch", True, "no-watch"),
            ("hand_rel", True, "hand-rel"), ("height_stop", True, "height-stop"))


def switches(args):
    on = [name for key, val, name in SWITCHES if args.get(key) == val]
    loc = args.get("locator", "tag")
    return ("untagged " if loc == "untagged" else "") + (" ".join(on) if on else "defaults")


def row(path):
    d = json.load(open(path))
    if d.get("kind") == "snap":
        return None
    o, a = d.get("outcome") or {}, d.get("args") or {}
    times = dict((k, v) for k, v in o.get("times_s") or [])
    slack = ((o.get("slack_gp") or {}).get("measured")) or None
    return {"when": os.path.basename(path)[6:-5], "set": switches(a),
            "squeeze_raw": o.get("squeeze_raw") or (o["squeeze"] + "*" if o.get("squeeze") else "-"), "lifted": o.get("lifted"), "lift_mm": o.get("lift_mm"),
            "result": (o.get("result") or ("no plan" if not d.get("planned", True) else "-")).split(" (")[0],
            "total_s": o.get("total_s"), "plan_s": times.get("plan"), "slack": slack}


def fmt(r):
    lift = "-" if r["lifted"] is None else ("up" if r["lifted"] else "down") + f" {r['lift_mm']:.0f}"
    slack = "-" if not r["slack"] else " ".join(f"{v:+.1f}" for v in r["slack"])
    t = "-" if r["total_s"] is None else f"{r['total_s']:.0f}"
    p = "-" if r["plan_s"] is None else f"{r['plan_s']:.1f}"
    return (f"{r['when']}  {r['set']:44s} squeeze {r['squeeze_raw']:9s} lift {lift:8s} {r['result'][:20]:20s} "
            f"{t:>4s} s  plan {p:>5s} s  slack {slack}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder")
    ap.add_argument("--since", default=None, help="only runs from this stamp on, e.g. 20261115_180000")
    a = ap.parse_args()
    rows = []
    for f in sorted(glob.glob(os.path.join(a.folder, "grasp_*.json"))):
        if a.since and os.path.basename(f)[6:-5] < a.since:
            continue
        r = row(f)
        if r is not None:
            rows.append(r)
            print(fmt(r))
    print()
    for s in sorted({r["set"] for r in rows}):
        rs = [r for r in rows if r["set"] == s]
        held = sum(r["squeeze_raw"] == "held" for r in rs)
        known = sum(r["squeeze_raw"] != "-" and not r["squeeze_raw"].endswith("*") for r in rs)
        ts = [r["total_s"] for r in rs if r["total_s"] is not None]
        sh = [r["slack"][0] for r in rs if r["slack"]]
        print(f"{s}: {len(rs)} runs, squeeze held {held} of {known}"
              + (f", median {statistics.median(ts):.0f} s" if ts else "")
              + (f", shoulder slack {min(sh):+.1f} to {max(sh):+.1f}" if sh else ""))


if __name__ == "__main__":
    main()
