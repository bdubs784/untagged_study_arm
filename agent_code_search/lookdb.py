"""Offline analysis: run the block finder on every saved look (data/*_torre.jpg, *_webcam.jpg) and log, per camera,
whether it found the block and where the block really was in the picture.

Where the block really was comes from untagged/block_at.json: [[first look stamp, x, y], ...] in time order (the block
stays put until the next entry; x None = no block on the table).

    python3 untagged/lookdb.py     -> untagged/looks.json (one row per look and camera)
"""
import glob
import json
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, "vendor"), os.path.join(ROOT, "vendor", "block_finder")]
from world import World          # noqa: E402
import find_block as fb          # noqa: E402

W = World(os.path.join(ROOT, "vendor", "world.json"))


def block_at(stamp):
    rows = json.load(open(os.path.join(HERE, "block_at.json")))
    cur = None
    for s, x, y in rows:
        if stamp >= s:
            cur = None if x is None else (x, y)
    return cur


def main():
    out_path = os.path.join(HERE, "looks.json")
    old = {(r["stamp"], r["cam"]): r for r in json.load(open(out_path))} if os.path.exists(out_path) else {}
    rows = []
    fb.TIME_BUDGET = 100.0
    for f in sorted(glob.glob(os.path.join(ROOT, "data", "2026*_*.jpg"))):
        cam = f.rsplit("_", 1)[1][:-4]
        if cam not in ("torre", "webcam"):
            continue
        stamp = os.path.basename(f)[:15]
        pose = json.load(open(f[:-4] + ".json"))
        p = fb._pose(pose)
        if p["joints"][:3] != [51.0, 55.0, 96.0]:
            continue                                           # not the look pose (home, hover)
        bl = block_at(stamp)
        key = (stamp, cam)
        if key in old and old[key].get("block") == (list(bl) if bl else None):
            rows.append(old[key])
            continue
        im = cv2.imread(f)
        res = fb.find_block({cam: im}, pose, W)
        r = {"stamp": stamp, "cam": cam, "base": p["base"], "block": list(bl) if bl else None,
             "found": None if res is None else [round(v, 1) for v in res["xyz"][:2]]}
        if bl:
            t = fb.Table(W)
            fb.AXIS = (float(W.axis[0]), float(W.axis[1]))
            c = fb.Cam(W, cam, p, im.shape)
            uv, _ = c.proj(fb.box_corners(bl[0], bl[1], 0.0, float(t.z(*bl)) + fb.HEIGHT))
            r["uv"] = [round(float(v)) for v in uv.mean(0)]
            r["hit"] = bool(res is not None and np.hypot(res["xyz"][0] - bl[0], res["xyz"][1] - bl[1]) < 40)
            # the finder's own fit near the block, for how close it came
            found = fb.detect({cam: im}, pose, W)
            near = [g for g in found if np.hypot(g["xyz"][0] - bl[0], g["xyz"][1] - bl[1]) < 40]
            if near:
                g = max(near, key=lambda g: g["fill"])
                r["fit"] = {k: round(float(g[k]), 3) for k in ("fill", "leak", "edge", "seen", "clear")}
        if res is not None and not r.get("hit"):
            r["false"] = True
        rows.append(r)
        print(r)
    json.dump(rows, open(out_path, "w"), indent=0)


if __name__ == "__main__":
    main()
