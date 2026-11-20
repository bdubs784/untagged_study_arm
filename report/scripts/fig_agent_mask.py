#!/usr/bin/env python3
"""
What the search agent worked out by itself: the arm's fixed place in the webcam's picture (its own mask,
untagged/masks/webcam.png), laid over one of its own webcam photos. Our blind map (fig_blind_map) reached the same
cause, arm occlusion, from the world model; the agent got there from photos.

    python report/scripts/fig_agent_mask.py --session <search_agent_session_nov17> [--photo <its webcam jpg>]
"""
import argparse
import glob
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "..", "figures")          # figures land here; text results in RES
RES = os.path.join(HERE, "..", "results")
sys.path.insert(0, HERE)
from make_figures import plt, ORANGE, COL  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--session", required=True)
    ap.add_argument("--photo", default=None)
    ap.add_argument("--out", default=FIG)
    ap.add_argument("--crop-left", type=int, default=200, help="px cut off the left edge (keeps the room out)")
    a = ap.parse_args()
    if a.out:
        os.makedirs(a.out, exist_ok=True)
    repo = os.path.join(a.session, "agent_repo")
    mask = cv2.imread(os.path.join(repo, "untagged", "masks", "webcam.png"), cv2.IMREAD_GRAYSCALE)
    photo = a.photo or sorted(glob.glob(os.path.join(repo, "data", "*_webcam.jpg")))[len(glob.glob(os.path.join(
        repo, "data", "*_webcam.jpg"))) // 2]
    img = cv2.cvtColor(cv2.imread(photo), cv2.COLOR_BGR2RGB)
    m = cv2.resize(mask, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST) > 127
    tint = np.array([int(ORANGE[i:i + 2], 16) for i in (1, 3, 5)], float)
    out = img.astype(float)
    out[m] = 0.45 * out[m] + 0.55 * tint
    edge = cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_GRADIENT, np.ones((5, 5), np.uint8)) > 0
    out[edge] = tint
    out = out[:, a.crop_left:]
    img = img[:, a.crop_left:]
    fig, ax = plt.subplots(figsize=(COL, COL * img.shape[0] / img.shape[1]))
    ax.imshow(out.astype(np.uint8))
    ax.axis("off")
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    fig.savefig(os.path.join(a.out, "fig_agent_mask.png"), dpi=300)
    print(f"mask covers {100 * m.mean():.0f}% of the webcam picture; photo {os.path.basename(photo)}")


if __name__ == "__main__":
    main()
