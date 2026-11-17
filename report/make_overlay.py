#!/usr/bin/env python3
"""
Figure: the block as the tag lid measured it, next to the block as the agent's find_block found it, both drawn as
3D boxes on the same plain tower-camera photo from one answer spot (real go/no-go data, no new pictures).

    python report/make_overlay.py <replay bundle> --spot A12_20261116_141518 --out report/fig_overlay.png

Tag box: the spot's first lid-on read (answer.json), moved down from the 3.0 mm offset used at capture to the
measured 4.5 mm lid. find_block box: its answer for that spot from the replay (replay_answers.json, identical to the
Pi's). Both are drawn with the arm pose saved with the photo (pose.json) through the world model's camera projection.
"""
import argparse
import json
import os
import sys

import cv2
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"]})

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "arm", "pi"))
from armlab.world import World  # noqa: E402

TOP_MM, BLOCK_MM = 39.7, 50.5   # top face (the brief), height (calipers)
LID_MM, CAPTURE_MM = 4.5, 3.0
TAG, AGENT = "#2a78d6", "#eb6834"   # categorical slots 1 and 2


def box(xyz, yaw_deg):
    """The block's 8 corners, table frame: xyz is the centre of its top face."""
    x, y, z = xyz
    t = np.radians(yaw_deg)
    c, s, h = np.cos(t), np.sin(t), TOP_MM / 2
    sq = [(-h, -h), (h, -h), (h, h), (-h, h)]
    top = [[x + c * u - s * v, y + s * u + c * v, z] for u, v in sq]
    return np.array(top + [[p[0], p[1], z - BLOCK_MM] for p in top])


EDGES = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]


def draw(ax, px, color, label):
    for i, j in EDGES:
        top = i < 4 and j < 4
        ax.plot(*zip(px[i], px[j]), color=color, lw=2.0 if top else 1.2, solid_capstyle="round")
    ax.text(0.03, 0.04, label, transform=ax.transAxes, fontsize=8, color="#1a1a19",
            bbox=dict(boxstyle="round,pad=0.25", fc="white", ec=color, lw=1.2))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("bundle")
    ap.add_argument("--spot", required=True)
    ap.add_argument("--cam", default="torre")
    ap.add_argument("--out", required=True)
    ap.add_argument("--pad", type=int, default=70, help="crop margin around the boxes, px")
    a = ap.parse_args()

    d = os.path.join(a.bundle, "answers", a.spot)
    w = World(os.path.join(a.bundle, "world.json"))
    pose = json.load(open(os.path.join(d, "pose.json")))
    truth = json.load(open(os.path.join(d, "answer.json")))
    agent = json.load(open(os.path.join(a.bundle, "replay_answers.json")))[a.spot]["answer"]
    img = cv2.cvtColor(cv2.imread(os.path.join(d, f"{a.cam}.jpg")), cv2.COLOR_BGR2RGB)

    t_xyz = list(truth["xyz"])
    t_xyz[2] -= LID_MM - truth.get("offset_mm", CAPTURE_MM)

    def proj(xyz, yaw):
        p = w.project(a.cam, box(xyz, yaw), pose["joints"], pose["base"],
                      base_offset=pose.get("base_offset", 0.0), dq=pose.get("slack"))
        return np.asarray(p, float)[:, :2]

    pt, pa = proj(t_xyz, truth["yaw_deg"]), proj(agent["xyz"], agent["yaw_deg"])
    both = np.vstack([pt, pa])
    x0, y0 = np.floor(both.min(0)).astype(int) - a.pad
    x1, y1 = np.ceil(both.max(0)).astype(int) + a.pad
    x0, y0 = max(x0, 0), max(y0, 0)
    x1, y1 = min(x1, img.shape[1]), min(y1, img.shape[0])
    crop = img[y0:y1, x0:x1]
    off = np.array([x0, y0])

    err = np.linalg.norm(np.subtract(agent["xyz"][:2], t_xyz[:2]))
    turn = abs((agent["yaw_deg"] - truth["yaw_deg"] + 45) % 90 - 45)

    fig, axs = plt.subplots(1, 2, figsize=(3.5, 3.5 * crop.shape[0] / crop.shape[1] / 2 + 0.05), dpi=300)
    for ax, px, col, lab in ((axs[0], pt, TAG, "AprilTag lid"), (axs[1], pa, AGENT, "Agent's find_block")):
        ax.imshow(crop)
        draw(ax, px - off, col, lab)
        ax.set_xlim(0, crop.shape[1]); ax.set_ylim(crop.shape[0], 0)
        ax.axis("off")
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0, wspace=0.03)
    fig.savefig(a.out, dpi=300)
    print(f"{a.spot}: find_block vs tag: {err:.1f} mm sideways, {turn:.1f} deg turn -> {a.out}")


if __name__ == "__main__":
    main()
