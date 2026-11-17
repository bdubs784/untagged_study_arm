#!/usr/bin/env python3
"""
The search experiment's evaluation, run on the Pi from the study's code folder (logs/search_experiment_plan.md):
for each test spot, relocate the block there, then run each strategy's searchtest from home, in a shuffled order.

    cd ~/untagged_study_arm && python3 search_eval.py --spots search_spots.json --agent ~/untagged_study_arm/search_agent \
        [--data $HOME/untagged_study_data] [--pause] [--dry]

Every step is a normal `arm.py relocate` / `arm.py searchtest` run with the trials' switches (each takes the arm lock
in turn), so a person watches as for any grab run; --pause waits for Enter before each spot. It stops at the first
failure (a refused relocate, a lost block, an arm error) and says so; run it again to carry on: spots and strategies
already done (in <data>/search_eval/results.jsonl) are skipped.

Per spot it records where the block really landed (the relocate's set-down look) and, per strategy, the searchtest
run file plus whether "found" was the block (its xyz within --match-mm of where it landed).
"""
import argparse
import glob
import json
import os
import random
import subprocess
import sys
import time

FLAGS = ["--locator", "untagged", "--hunt", "off", "--no-blind", "--no-watch", "--hand-rel", "--height-stop",
         "--grasp-depth", "10", "--table-margin", "15", "--hover-clear", "0"]
STRATEGIES = ("original", "patch", "agent")


def listing(folder):
    return set(glob.glob(os.path.join(folder, "*.json")))


def new_file(folder, before):
    """The run file this step wrote: one that wasn't there before it ran (None if it wrote none)."""
    files = listing(folder) - before
    return max(files, key=os.path.getmtime) if files else None


def run(cmd, dry):
    print("$ " + " ".join(cmd), flush=True)
    if dry:
        return 0
    return subprocess.call(cmd)


def done_keys(path):
    keys = set()
    if os.path.exists(path):
        for line in open(path):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("rc") == 0 and (r["what"] != "relocate" or r.get("landed")):
                keys.add((r["spot"], r["what"]))           # only steps that worked count as done
    return keys


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--spots", required=True)
    ap.add_argument("--agent", default=None, help="the frozen agent strategy folder (search_strategy.py) on the Pi")
    ap.add_argument("--strategies", default="original,patch,agent",
                    help="which to run at each spot, e.g. original,patch for a baseline check without the agent")
    ap.add_argument("--data", default=os.path.expanduser("~/untagged_study_data"))
    ap.add_argument("--arm", default="arm.py")
    ap.add_argument("--match-mm", type=float, default=30.0)
    ap.add_argument("--pause", action="store_true")
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    strategies = tuple(x.strip() for x in a.strategies.split(",") if x.strip())
    if set(strategies) - set(STRATEGIES):
        sys.exit(f"--strategies: only {', '.join(STRATEGIES)}")
    if "agent" in strategies and not a.agent:
        sys.exit("--agent is needed when the strategies include agent")
    spots = json.load(open(a.spots))
    seed = int(spots.get("seed", 0))
    out_dir = os.path.join(a.data, "search_eval")
    os.makedirs(out_dir, exist_ok=True)
    res_path = os.path.join(out_dir, "results.jsonl")
    done = done_keys(res_path)
    base = [sys.executable, a.arm]
    common = FLAGS + ["--data", a.data]
    names = {"original": "original", "patch": "patch",
             "agent": os.path.abspath(os.path.expanduser(a.agent)) if a.agent else None}

    def record(row):
        row["t"] = time.strftime("%Y-%m-%d %H:%M:%S")
        if not a.dry:
            with open(res_path, "a") as f:
                f.write(json.dumps(row) + "\n")

    for k, s in enumerate(spots["spots"]):
        todo = [st for st in strategies if (s["spot"], st) not in done]
        if not todo:
            continue
        landed = None
        prev = [json.loads(l) for l in open(res_path)] if os.path.exists(res_path) else []
        for r in prev:
            if r["spot"] == s["spot"] and r["what"] == "relocate" and r.get("landed") and r.get("rc") == 0:
                landed = r["landed"]
        if a.pause:
            input(f"\nSpot {s['spot']} ({s['r_mm']:.0f} mm, bearing {s['bearing_deg']:+.0f}): Enter to go, Ctrl+C to stop ")
        if landed is None or (s["spot"], "relocate") not in done:
            before = listing(os.path.join(a.data, "relocate_runs"))
            rc = run(base + ["relocate", "--to", f"{s['x']},{s['y']}"] + common, a.dry)
            if a.dry:
                landed = [s["x"], s["y"], 0.0]
            else:
                rep_path = new_file(os.path.join(a.data, "relocate_runs"), before)
                rep = json.load(open(rep_path)) if rep_path else {}
                landed = rep.get("landed")
                record({"spot": s["spot"], "what": "relocate", "rc": rc, "file": rep_path, "landed": landed,
                        "off_mm": rep.get("off_mm")})
                if rc != 0 or landed is None:
                    sys.exit(f"Stopped: relocating to {s['spot']} failed (exit {rc}). Check the block, then run again.")
        order = list(strategies)
        random.Random(seed * 1000 + k).shuffle(order)
        for st in order:
            if (s["spot"], st) in done:
                continue
            before = listing(os.path.join(a.data, "search_runs"))
            rc = run(base + ["searchtest", "--search", names[st], "--label", f"{s['spot']} {st}"] + common, a.dry)
            if a.dry:
                continue
            path = new_file(os.path.join(a.data, "search_runs"), before)
            rec = json.load(open(path)) if path else {}
            ok = None
            if rec.get("found") and rec.get("xyz") and landed:
                ok = ((rec["xyz"][0] - landed[0]) ** 2 + (rec["xyz"][1] - landed[1]) ** 2) ** 0.5 <= a.match_mm
            record({"spot": s["spot"], "what": st, "rc": rc, "file": path, "found": rec.get("found"),
                    "from_home": rec.get("from_home"), "total_s": rec.get("total_s"), "search_s": rec.get("search_s"),
                    "n_looks": rec.get("n_looks"), "xyz": rec.get("xyz"), "correct": ok, "landed": landed})
            if rc != 0:
                sys.exit(f"Stopped: the {st} search at {s['spot']} ended with an error (exit {rc}). Check the arm, "
                         "then run again.")
    print("All spots done." if not a.dry else "(dry run: nothing moved)")


if __name__ == "__main__":
    main()
