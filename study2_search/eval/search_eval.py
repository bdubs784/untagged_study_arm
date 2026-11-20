#!/usr/bin/env python3
"""
The search experiment's evaluation, run on the Pi from the study's code folder (logs/search_experiment_plan.md):
for each test spot, relocate the block there, then run each strategy's searchtest from home, in a shuffled order.
With --hand, a person places the block instead (study2_search/eval/spot_map.html shows where) and a check sweep finds it first.

    cd ~/untagged_study_arm && python3 search_eval.py --spots search_spots.json --agent ~/untagged_study_arm/search_agent \
        [--data $HOME/untagged_study_data] [--pause] [--dry]

Every step is a normal `arm.py relocate` / `arm.py searchtest` run with the trials' switches (each takes the arm lock
in turn), so a person watches as for any grab run; --pause waits for Enter before each spot. It stops at the first
failure (a refused relocate, a lost block, an arm error) and says so; run it again to carry on: spots and strategies
already done (in <data>/search_eval/results.jsonl) are skipped.

--hand: per spot it waits for Enter, then runs the check (searchtest with study2_search/eval/check_strategy: a look every 4 deg over
the whole base range) and says how far the block is from the spot and which way to move it, until it is within
--match-mm (or s skips the spot: recorded as skipped, to report). The check's position is then what "found" is
compared with. The check is never one of the compared searches.

Per spot it records where the block really landed (the relocate's set-down look) and, per strategy, the searchtest
run file plus whether "found" was the block (its xyz within --match-mm of where it landed).
"""
import argparse
import glob
import json
import math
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


def run(cmd, dry, env=None):
    print("$ " + " ".join(cmd), flush=True)
    if dry:
        return 0
    return subprocess.call(cmd, env=env)


def done_keys(path):
    keys = set()
    if os.path.exists(path):
        for line in open(path):
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("rc") == 0 and (r["what"] not in ("relocate", "place") or r.get("landed")):
                keys.add((r["spot"], r["what"]))           # only steps that worked count as done
    return keys


def r_skip(prev, spot):
    return any(r["spot"] == spot and r["what"] == "place" and r.get("skipped") for r in prev)


def which_way(at, want, axis):
    """How to move the block from at to want, in the arm's terms (as spot_map.html says it)."""
    r0, r1 = math.dist(at[:2], axis), math.dist(want[:2], axis)
    b0 = math.atan2(at[1] - axis[1], at[0] - axis[0])
    b1 = math.atan2(want[1] - axis[1], want[0] - axis[0])
    dr, ds, w = r1 - r0, (b1 - b0) * r0, []
    if abs(dr) > 10:
        w.append(f"{abs(dr):.0f} mm {'farther from' if dr > 0 else 'closer to'} the base")
    if abs(ds) > 10:
        w.append(f"{abs(ds):.0f} mm {'counter-clockwise' if ds > 0 else 'clockwise'} (seen from above)")
    return ", ".join(w) or "about right"


LIVE = {"dir": None}


def live(**row):
    """--map: what the map page shows (live.json next to it)."""
    if LIVE["dir"]:
        tmp = os.path.join(LIVE["dir"], "live.json.tmp")
        json.dump(row, open(tmp, "w"))
        os.replace(tmp, os.path.join(LIVE["dir"], "live.json"))


def serve_map(path, port):
    """Serve the map page and live.json from a folder of their own, in a background thread."""
    import functools
    import http.server
    import shutil
    import tempfile
    import threading
    d = tempfile.mkdtemp(prefix="spot_map_")
    shutil.copy(path, os.path.join(d, "index.html"))
    LIVE["dir"] = d
    live(spot=None, status="starting")
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):                  # keep the Pi terminal for the arm's own output
            pass
    h = functools.partial(Quiet, directory=d)
    srv = http.server.ThreadingHTTPServer(("", port), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f"Map: open http://raspberrypi:{port}/ on the laptop (it follows each spot and check)")


def place(s, a, base, common, record):
    """--hand: wait for the block at s, check it with the sweep, repeat until close. Returns where it is, or None
    (skipped)."""
    want = (s["x"], s["y"])
    t = math.radians(s["bearing_deg"])
    axis = (s["x"] - s["r_mm"] * math.cos(t), s["y"] - s["r_mm"] * math.sin(t))   # the base axis, from the spot
    msg = f"\nSpot {s['spot']}: put the block on the X ({s['r_mm']:.0f} mm out, {s['bearing_deg']:+.0f} deg). Enter to check, s to skip: "
    live(spot=s["spot"], status="put the block on the X, then press Enter on the Pi")
    while True:
        if input(msg).strip().lower() == "s":
            record({"spot": s["spot"], "what": "place", "rc": 0, "skipped": True})
            print(f"   skipped {s['spot']} (recorded)")
            return None
        if a.dry:
            return [s["x"], s["y"], 0.0]
        before = listing(os.path.join(a.data, "search_runs"))
        env = dict(os.environ, CHECK_BASES=",".join(f"{b:g}" for b in s.get("check_bases", [])))
        rc = run(base + ["searchtest", "--search", os.path.abspath(a.check), "--label", f"{s['spot']} check"] + common,
                 False, env)
        path = new_file(os.path.join(a.data, "search_runs"), before)
        rec = json.load(open(path)) if path else {}
        if rc != 0:
            sys.exit(f"Stopped: the check at {s['spot']} ended with an error (exit {rc}). Check the arm, then run again.")
        xyz = rec.get("xyz") if rec.get("found") else None
        if xyz is None:
            live(spot=s["spot"], status="the check couldn't see the block anywhere")
            msg = "   The check couldn't see it anywhere. Move it a little (or check it's upright), Enter, or s to skip: "
            continue
        off = ((xyz[0] - want[0]) ** 2 + (xyz[1] - want[1]) ** 2) ** 0.5
        live(spot=s["spot"], xyz=xyz[:2], off=round(off, 1),
             status=(f"good: {off:.0f} mm off" if off <= a.match_mm else
                     f"{off:.0f} mm off: move it {which_way(xyz, want, axis)}, then Enter on the Pi"))
        if off <= a.match_mm:
            print(f"   good: {off:.0f} mm off (block at x {xyz[0]:.0f}, y {xyz[1]:.0f})")
            record({"spot": s["spot"], "what": "place", "rc": 0, "file": path, "landed": xyz, "off_mm": round(off, 1)})
            return xyz
        msg = (f"   {off:.0f} mm off (block at x {xyz[0]:.0f}, y {xyz[1]:.0f}): move it {which_way(xyz, want, axis)}. "
               "Enter to check again, s to skip: ")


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
    ap.add_argument("--hand", action="store_true", help="place by hand (spot_map.html) and check, instead of relocate")
    ap.add_argument("--map", default=None, help="--hand: serve this spot_map.html at http://<pi>:PORT/ and show "
                    "each check's reading on it live")
    ap.add_argument("--port", type=int, default=8097)
    ap.add_argument("--check", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "check_strategy"),
                    help="the check sweep's strategy folder (for --hand)")
    a = ap.parse_args()
    strategies = tuple(x.strip() for x in a.strategies.split(",") if x.strip())
    if set(strategies) - set(STRATEGIES):
        sys.exit(f"--strategies: only {', '.join(STRATEGIES)}")
    if "agent" in strategies and not a.agent:
        sys.exit("--agent is needed when the strategies include agent")
    if a.map and a.hand:
        serve_map(a.map, a.port)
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
            if r["spot"] == s["spot"] and r["what"] in ("relocate", "place") and r.get("landed") and r.get("rc") == 0:
                landed = r["landed"]
        if r_skip(prev, s["spot"]):
            continue
        if a.hand:
            if landed is None:
                landed = place(s, a, base, common, record)
                if landed is None:
                    continue
        elif a.pause:
            input(f"\nSpot {s['spot']} ({s['r_mm']:.0f} mm, bearing {s['bearing_deg']:+.0f}): Enter to go, Ctrl+C to stop ")
        if not a.hand and (landed is None or (s["spot"], "relocate") not in done):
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
