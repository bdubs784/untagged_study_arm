#!/usr/bin/env python3
"""
fig_setup.png: the arm and what its three cameras see, 2 x 2, one IEEE column (3.5 in).
(a) a frame of the phone clip docs/media/grab_lid_on.webp (label strip and room cropped off);
(b)-(d) the tower, webcam and gripper photos of one figure spot (lid off), cropped to the table.

    python report/scripts/make_setup_fig.py --spot <untagged_study_secrets>/figure_spots/kept/F01_20261117_214844
"""
import argparse
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
OUT = os.path.join(HERE, "..", "figures", "fig_setup.png")
CLIP = os.path.join(ROOT, "docs", "media", "grab_lid_on.webp")
ASPECT = 4 / 3

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
                     "font.size": 7, "savefig.dpi": 300})


def crop(im, box):
    """box = (left, top, width) in pixels; height follows from ASPECT so all four panels match."""
    x, y, w = box
    return im.crop((x, y, x + w, y + round(w / ASPECT)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spot", required=True, help="figure spot folder with torre.jpg, webcam.jpg, gripper.jpg")
    ap.add_argument("--frame", type=int, default=102, help="frame of the phone clip (102: reaching over the block)")
    a = ap.parse_args()

    clip = Image.open(CLIP)
    clip.seek(a.frame)
    panels = [
        ("(a) the arm", crop(clip.convert("RGB"), (10, 0, 586))),                            # above the label strip
        ("(b) tower camera", crop(Image.open(os.path.join(a.spot, "torre.jpg")), (0, 240, 960))),
        ("(c) webcam", crop(Image.open(os.path.join(a.spot, "webcam.jpg")), (300, 0, 1440))),  # no laptop
        ("(d) gripper camera", crop(Image.open(os.path.join(a.spot, "gripper.jpg")), (0, 0, 1152))),
    ]
    fig, axs = plt.subplots(2, 2, figsize=(3.5, 3.5 / ASPECT + 0.22))
    fig.subplots_adjust(left=0, right=1, bottom=0, top=1, wspace=0.03, hspace=0.12)
    for ax, (label, im) in zip(axs.flat, panels):
        ax.imshow(im)
        ax.set_title(label, fontsize=7, pad=1.5)
        ax.axis("off")
    fig.savefig(OUT, bbox_inches="tight", pad_inches=0.01, facecolor="white")
    print("wrote", os.path.normpath(OUT))


if __name__ == "__main__":
    main()
