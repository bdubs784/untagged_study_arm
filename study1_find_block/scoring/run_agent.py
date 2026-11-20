#!/usr/bin/env python3
"""
Run the experiment agent's find_block on every answer spot's cap-off pictures. It gets the pictures, the pose and
the world model, never the answer.

    python study1_find_block/scoring/run_agent.py <answers folder> <agent's untagged/ folder> <world.json> --out agent_answers.json
    python3 run_agent.py ... --code ~/untagged_study_arm      (on the Pi: the study's arm code, the Pi's own cv2)

The agent's folder goes through the same banned-word scan the arm uses before loading it (armlab.modes.grasp.
load_agent). Writes {spot folder: {"answer": find_block's reply or null, "s": seconds, "error": ... }}.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "arm", "pi"))


def plain(r):
    """find_block's reply as plain JSON (numpy arrays and numbers turned into lists and floats)."""
    if r is None:
        return None
    return {"xyz": [float(v) for v in r["xyz"]], "yaw_deg": float(r["yaw_deg"]), "cams": [str(c) for c in r["cams"]]}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("answers")
    ap.add_argument("agent")
    ap.add_argument("world")
    ap.add_argument("--out", required=True)
    ap.add_argument("--code", default=None, help="the arm code's pi/ folder (default: this repo's arm/pi)")
    a = ap.parse_args()
    if a.code:
        sys.path.insert(0, os.path.expanduser(a.code))
    import cv2
    from armlab.modes.grasp import load_agent
    from armlab.world import World
    fn = load_agent(os.path.abspath(a.agent))
    w = World(a.world)
    man = json.load(open(os.path.join(a.answers, "manifest.json")))
    out = {}
    for m in man:
        d = os.path.join(a.answers, m["folder"])
        p = json.load(open(os.path.join(d, "pose.json")))
        pose = {k: p[k] for k in ("joints", "grip", "base", "base_offset", "slack")}
        images = {c: cv2.imread(os.path.join(d, f"{c}.jpg")) for c in m["cams"]}
        t0 = time.time()
        try:
            out[m["folder"]] = {"answer": plain(fn(images, pose, w)), "s": round(time.time() - t0, 3)}
        except Exception as e:
            out[m["folder"]] = {"answer": None, "s": round(time.time() - t0, 3), "error": f"{type(e).__name__}: {e}"}
        print(f"{m['folder']}: {out[m['folder']]}")
    json.dump(out, open(a.out, "w"), indent=1)
    print("written to " + a.out)


if __name__ == "__main__":
    main()
