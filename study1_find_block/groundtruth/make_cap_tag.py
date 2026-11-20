#!/usr/bin/env python3
"""
The grading cap's tag: AprilTag tag36h11 id 7, 30.0 mm black square, six copies on one Letter page.

    python study1_find_block/groundtruth/make_cap_tag.py                      writes study1_find_block/groundtruth/cap_tag7_30mm.pdf
    python study1_find_block/groundtruth/make_cap_tag.py --check              also renders it and checks it decodes as id 7 at 30 mm

The arm already knows this tag: TARGET_TAG = 7 and TAG_MM[7] = 30.0 in arm/pi/armlab/config.py. Never change
TAG_MM; reprint until the tag measures 30.0 mm instead.

The tag is drawn as vector shapes (one filled path for all its black cells, so no seams), not a picture, so its size
on paper is exact when printed at 100% ("Actual size", no "fit to page"). Check the 100 mm ruler and the tag's
black square with calipers before gluing one into the cap.
"""
import argparse
import os

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch, Rectangle
from matplotlib.path import Path
import numpy as np

TAG_ID = 7
TAG_MM = 30.0
CELLS = 8                          # tag36h11: 6x6 data inside a one-cell black border; the 8x8 is the 30 mm square
QUIET_CELLS = 1                    # white border the detector needs around the black square (cut line sits here)
PAGE_MM = (215.9, 279.4)           # US Letter
COPIES = (2, 3)                    # columns, rows
PITCH_MM = (80.0, 70.0)
HERE = os.path.dirname(os.path.abspath(__file__))


def bits(tag_id=TAG_ID):
    """The tag's 8x8 cells, 1 = black, row 0 at the top."""
    d = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36H11)
    img = cv2.aruco.generateImageMarker(d, int(tag_id), CELLS * 10, borderBits=1)
    return (img[5::10, 5::10] < 128).astype(np.uint8)


def tag_path(x0, y0, size, b):
    """One compound path of every black cell, lower-left corner of the tag at (x0, y0) mm."""
    c = size / CELLS
    verts, codes = [], []
    for r in range(CELLS):
        for k in range(CELLS):
            if not b[r, k]:
                continue
            x, y = x0 + k * c, y0 + (CELLS - 1 - r) * c
            verts += [(x, y), (x + c, y), (x + c, y + c), (x, y + c), (x, y)]
            codes += [Path.MOVETO, Path.LINETO, Path.LINETO, Path.LINETO, Path.CLOSEPOLY]
    return Path(verts, codes)


def draw(ax):
    W, H = PAGE_MM
    b = bits()
    q = QUIET_CELLS * TAG_MM / CELLS
    txt = dict(family="DejaVu Sans", color="black")
    ax.text(W / 2, H - 14, f"Grading cap tag: tag36h11 id {TAG_ID}, {TAG_MM:.1f} mm black square", ha="center",
            va="center", fontsize=12, weight="bold", **txt)
    ax.text(W / 2, H - 21, 'Print at 100% ("Actual size", not "fit to page"). Check the ruler reads 100 mm and the '
            "black square reads 30.0 mm.", ha="center", va="center", fontsize=7.5, **txt)
    ax.text(W / 2, H - 26, "Cut on the dashed line (keeps the one-cell white border the detector needs). Never have "
            "the cap and the old tagged block on the table together: both are id 7.", ha="center", va="center",
            fontsize=7.5, **txt)
    cols, rows = COPIES
    x_start = (W - (cols - 1) * PITCH_MM[0] - TAG_MM) / 2
    y_top = H - 45 - TAG_MM
    for i in range(cols):
        for j in range(rows):
            x0, y0 = x_start + i * PITCH_MM[0], y_top - j * PITCH_MM[1]
            ax.add_patch(PathPatch(tag_path(x0, y0, TAG_MM, b), facecolor="black", edgecolor="none", lw=0))
            ax.add_patch(Rectangle((x0 - q, y0 - q), TAG_MM + 2 * q, TAG_MM + 2 * q, fill=False, lw=0.4,
                                   edgecolor="0.55", linestyle=(0, (3, 2))))
            ax.text(x0 + TAG_MM / 2, y0 - q - 4, f"id {TAG_ID}  ·  {TAG_MM:.1f} mm", ha="center", va="center",
                    fontsize=6.5, **txt)
    # 100 mm ruler, ticks every 10 mm, 1 mm minor ticks
    rx, ry = (W - 100.0) / 2, 22.0
    ax.add_patch(Rectangle((rx, ry), 100.0, 1.2, facecolor="black", edgecolor="none"))
    for t in range(101):
        h = 6.0 if t % 10 == 0 else (4.0 if t % 5 == 0 else 2.5)
        ax.add_patch(Rectangle((rx + t - 0.1, ry + 1.2), 0.2, h, facecolor="black", edgecolor="none"))
        if t % 10 == 0:
            ax.text(rx + t, ry + 1.2 + h + 2.2, str(t), ha="center", va="center", fontsize=6, **txt)
    ax.text(W / 2, ry - 5, "100 mm", ha="center", va="center", fontsize=7, **txt)


def figure():
    W, H = PAGE_MM
    fig = plt.figure(figsize=(W / 25.4, H / 25.4))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.set_aspect("equal")
    ax.axis("off")
    draw(ax)
    return fig


def check(fig, dpi=600):
    """Render the page and read it back: every copy must decode as TAG_ID with a 30 mm black square."""
    fig.set_dpi(dpi)
    fig.canvas.draw()
    img = np.asarray(fig.canvas.buffer_rgba())[:, :, :3]
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    det = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36H11),
                                  cv2.aruco.DetectorParameters())
    corners, ids, _ = det.detectMarkers(gray)
    ids = [] if ids is None else ids.ravel().tolist()
    sides = [float(np.mean(np.linalg.norm(c[0] - np.roll(c[0], 1, axis=0), axis=1))) / dpi * 25.4 for c in corners]
    n = COPIES[0] * COPIES[1]
    ok = ids == [TAG_ID] * n and all(abs(s - TAG_MM) < 0.2 for s in sides)
    print(f"check: {len(ids)} of {n} tags found, ids {sorted(set(ids))}, black square "
          + (f"{min(sides):.2f}-{max(sides):.2f} mm" if sides else "n/a") + (" -> OK" if ok else " -> FAILED"))
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(HERE, f"cap_tag{TAG_ID}_{TAG_MM:.0f}mm.pdf"))
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    fig = figure()
    fig.savefig(a.out, format="pdf")
    print("wrote " + a.out)
    if a.check and not check(fig):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
