#!/usr/bin/env python3
"""
One answer spot: cap on, cap off, cap on, with the arm standing still. Nothing here moves the arm.

    (on the Pi, with the arm parked where the photos should be taken from, the block at the spot)
    python3 answer_spot.py --spot A01 --offset-mm 3.0

  1. Cap on: reads tag 7 from every camera, LOOKS times, and takes the median. The block's top centre is the tag's
     centre lowered by --offset-mm (the tag face's height above the block's top face, measured with calipers).
  2. Asks you to lift the cap straight off without touching the block, then saves one fresh raw picture from every
     camera (frames captured after you pressed Enter) and the pose the agent would get with them.
  3. Asks you to put the cap back, and reads it again.
  4. Keeps the spot only if the two cap-on readings agree within --agree-mm (each of sideways and height) and
     --agree-deg. The answer is their mean.

Writes <data>/answers/<spot>_<time>/: one .jpg per camera, pose.json, answer.json (the hidden answer: never copy
it anywhere the experiment agent can read). Adds a line to <data>/answers/manifest.json with the files and their
md5s but not the answer; that manifest is what gets committed. Photos and answers stay out of git (published in the replay bundle on Releases).

Why the height prior is moved: cube.locate holds the tag near "table + CUBE_MM" (50.8) unless the cameras clearly
say otherwise. With the cap the tag sits --block-mm + --offset-mm up, so this script sets that prior for its own
reads only; the arm's code is not changed. The per-camera height correction (cam_top_bias) still applies.

It takes the same lock as arm.py and lab mode (armlab/lock.py), so it refuses to start while either runs: they share
one cable to the ESP32.
"""
import argparse
import hashlib
import json
import math
import os
import sys
import time

import numpy as np

KEEP_MM = 1.0
KEEP_DEG = 1.0
LOOKS = 5


def fold(d):
    """A square block's turn, folded into -45..45."""
    return (d + 45.0) % 90.0 - 45.0


def yaw_diff(a, b):
    return abs(fold(a - b))


def combine(reads):
    """Median of several cube.locate readings: xyz, yaw (unwrapped around the first), height above the table."""
    xyz = np.median(np.array([r["xyz"] for r in reads], float), axis=0)
    y0 = reads[0]["yaw_deg"]
    yaw = fold(y0 + float(np.median([fold(r["yaw_deg"] - y0) for r in reads])))
    top = float(np.median([r["above_table_mm"] for r in reads]))
    cams = sorted({c for r in reads for c in r["cams"]})
    px = float(np.median([r["px"] for r in reads]))
    return {"xyz": xyz.tolist(), "yaw_deg": yaw, "above_table_mm": top, "cams": cams, "px": px, "n": len(reads),
            "top_corrected": all(r.get("top_corrected") for r in reads)}


def agree(a, b, mm=KEEP_MM, deg=KEEP_DEG):
    """(kept, sideways mm, height mm, turn deg) between two cap-on readings."""
    side = float(np.hypot(a["xyz"][0] - b["xyz"][0], a["xyz"][1] - b["xyz"][1]))
    up = abs(a["xyz"][2] - b["xyz"][2])
    turn = yaw_diff(a["yaw_deg"], b["yaw_deg"])
    return side <= mm and up <= mm and turn <= deg, side, up, turn


def answer(a, b, offset_mm):
    """The block's top-face centre from the two cap-on readings: their mean, lowered by the tag's offset."""
    xyz = (np.array(a["xyz"]) + np.array(b["xyz"])) / 2.0
    xyz[2] -= offset_mm
    yaw = fold(a["yaw_deg"] + fold(b["yaw_deg"] - a["yaw_deg"]) / 2.0)
    return {"xyz": xyz.tolist(), "yaw_deg": yaw,
            "above_table_mm": (a["above_table_mm"] + b["above_table_mm"]) / 2.0 - offset_mm}


def md5(path):
    return hashlib.md5(open(path, "rb").read()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--spot", required=True, help="the spot's name, e.g. A01")
    ap.add_argument("--kind", choices=("far", "hover"), default="far",
                    help="far: the base cameras' pictures (graded at 15 mm and 5 deg); hover: from the grab's hover "
                         "pose (graded at 5 mm)")
    ap.add_argument("--offset-mm", type=float, required=True, help="tag face above the block's top face (calipers)")
    ap.add_argument("--block-mm", type=float, default=51.0, help="the plain block's height (calipers)")
    ap.add_argument("--truth-cams", default=None,
                    help="only these cameras' tag readings make the answer, e.g. torre (comma separated). Both tower "
                         "cameras on one far tag fit ~8-9 px and read the height ~10 mm off")
    ap.add_argument("--looks", type=int, default=LOOKS)
    ap.add_argument("--agree-mm", type=float, default=KEEP_MM)
    ap.add_argument("--agree-deg", type=float, default=KEEP_DEG)
    ap.add_argument("--code", default=os.path.expanduser("~/untagged_study_arm"), help="the study's arm code")
    ap.add_argument("--data", default=os.path.expanduser("~/untagged_study_data"))
    ap.add_argument("--figure", action="store_true",
                    help="a spot for the report's figure only: also saves the cap-on pictures ({cam}_lid.jpg) and writes to "
                         "<data>/figure_spots/ with its own manifest, so the study's answers/ and scores are untouched")
    a = ap.parse_args()

    sys.path.insert(0, a.code)
    from armlab import cube, link, lock
    from armlab.errors import ArmError
    from armlab.hardware import arm_angles
    from armlab.state import S
    from armlab.world import World
    from armlab.modes import grasp as G
    from armlab.modes.where import sightings_now
    S.data_dir = a.data
    try:
        lock.acquire("answer_spot.py")                  # same lock as arm.py and lab mode (armlab/lock.py)
    except ArmError as e:
        raise SystemExit(str(e))
    print("(ESP32 over the cable)" if link.setup("auto") == "cable" else "(ESP32 over WiFi)")
    w = World(os.path.join(a.data, "world.json"))
    cube.CUBE_MM = a.block_mm + a.offset_mm            # this script's reads only: the tag sits this high with the cap

    def pose_now():
        """Joints, base, the base offset from the table tags, and the slack from the arm tags, right now."""
        q = arm_angles()
        seen = sightings_now()
        off, fit = w.fit_base_offset(seen, q[:4], q[5])
        dq, px, n = G.arm_slack(w, q, off, seen)
        slack = [float(v) for v in dq] if n >= G.SLACK_GP_MIN_TAGS else None
        return q, seen, float(off), float(fit), slack, n

    only = None if not a.truth_cams else set(c.strip() for c in a.truth_cams.split(","))

    def read_cap(what):
        reads, q0, raw = [], None, []
        for k in range(a.looks):
            G.wait_fresh(time.time())
            q, seen, off, fit, slack, n = pose_now()
            if q0 is None:
                q0 = q
            elif max(abs(q[i] - q0[i]) for i in range(6)) > 0.05:
                raise SystemExit("The arm moved while reading. Park it and start again.")
            raw.append({"joints": [float(v) for v in q], "base_offset": off, "slack": slack,
                        "seen": [[cam, int(t), np.asarray(px, float).round(2).tolist()] for cam, t, px in seen if t == 7]})
            seen = [s_ for s_ in seen if only is None or s_[0] in only]
            c = cube.locate(w, seen, q[:4], q[5], base_offset=off, grip=q[4],
                            dq=None if slack is None else np.array(slack))
            if c is not None:
                reads.append(c)
        if len(reads) < max(2, a.looks // 2 + 1):
            raise SystemExit(f"{what}: tag 7 seen in only {len(reads)} of {a.looks} looks. Is the cap on and in view?")
        r = combine(reads)
        r["raw"] = raw                                    # every tag-7 sighting, so the answer can be redone later
        print(f"   {what}: x {r['xyz'][0]:.1f}  y {r['xyz'][1]:.1f}  tag {r['above_table_mm']:.1f} mm up  turned "
              f"{r['yaw_deg']:+.1f}  ({', '.join(r['cams'])}, {r['n']} looks, {r['px']:.1f} px"
              + ("" if r["top_corrected"] else ", height NOT corrected per camera") + ")")
        return r

    import urllib.request
    from armlab.hardware import http_json
    folder = "figure_spots" if a.figure else "answers"

    def save_photos(after, suffix=""):
        """The newest picture from every camera, taken after `after`, as <cam><suffix>.jpg. Returns {cam: file}."""
        files = {}
        for cam in sorted(w.cams):
            G.wait_fresh(after, cams=(cam,))
            info = http_json(S.cam_url + "/tags", tries=1).get(cam)
            if not isinstance(info, dict) or not info.get("t_cap", 0.0) > after:
                print(f"   {cam}: no fresh frame, skipped")
                continue
            jpg = urllib.request.urlopen(S.cam_url + f"/raw/{cam}", timeout=5.0).read()
            p = os.path.join(out, f"{cam}{suffix}.jpg")
            open(p, "wb").write(jpg)
            files[cam] = os.path.basename(p)
        return files

    stamp = time.strftime("%Y%m%d_%H%M%S")
    out = os.path.join(a.data, folder, f"{a.spot}_{stamp}")
    print(f"Answer spot {a.spot}. The arm stays where it is; nothing moves.")
    input("Cap ON, block at the spot. Enter = read: ")
    first = read_cap("cap on (1)")
    if a.figure:
        os.makedirs(out, exist_ok=True)
        lid = save_photos(time.time(), "_lid")
        print(f"   saved the cap-on pictures: {', '.join(lid.values()) or 'nothing'}")

    input("Lift the cap straight off without touching the block. Enter = take the pictures: ")
    after = time.time()
    q, seen, off, fit, slack, n = pose_now()
    os.makedirs(out, exist_ok=True)
    files = save_photos(after)
    if any(t == 7 for _, t, _ in sightings_now()):
        print("   WARNING: a camera still sees tag 7 -- is the cap really off (and the old tagged block off the table)?")
    pose = {"joints": [float(v) for v in q[:4]], "grip": float(q[4]), "base": float(q[5]), "base_offset": off,
            "slack": slack, "table_fit_px": fit, "slack_tags": n, "t": round(after, 2)}
    json.dump(pose, open(os.path.join(out, "pose.json"), "w"), indent=1)
    print(f"   saved {', '.join(files) or 'nothing'} and the pose (base offset {off:+.2f}, slack from {n} arm tags"
          + ("" if slack else ": too few, none") + ")")

    input("Put the cap back on without touching the block. Enter = read again: ")
    second = read_cap("cap on (2)")
    kept, side, up, turn = agree(first, second, a.agree_mm, a.agree_deg)
    ans = answer(first, second, a.offset_mm)
    ans.update(spot=a.spot, kind=a.kind, kept=kept, agree={"sideways_mm": side, "height_mm": up, "turn_deg": turn},
               reads=[first, second], truth_cams=sorted(only) if only else "all", offset_mm=a.offset_mm, block_mm=a.block_mm, out_mm=float(np.hypot(
                   ans["xyz"][0] - w.axis[0], ans["xyz"][1] - w.axis[1])))
    json.dump(ans, open(os.path.join(out, "answer.json"), "w"), indent=1)
    print(f"   the two cap-on reads differ by {side:.2f} mm sideways, {up:.2f} mm in height, {turn:.2f} deg -> "
          + ("KEPT" if kept else f"NOT kept (needs {a.agree_mm:g} mm and {a.agree_deg:g} deg)"))
    print(f"   block {ans['out_mm']:.0f} mm out, top {ans['above_table_mm']:.1f} mm up   ({out})")

    mpath = os.path.join(a.data, folder, "manifest.json")
    man = json.load(open(mpath)) if os.path.exists(mpath) else []
    man.append({"spot": a.spot, "kind": a.kind, "folder": os.path.basename(out), "kept": kept, "cams": sorted(files),
                "files": {f: md5(os.path.join(out, f)) for f in sorted(os.listdir(out))},
                "joints": pose["joints"], "base": pose["base"]})
    json.dump(man, open(mpath, "w"), indent=1)


if __name__ == "__main__":
    main()
