#!/usr/bin/env python3
"""
fig_search_protocols.png: what the three search protocols share and where they differ (from search() and
untagged_plan() in arm/pi/armlab/modes/grasp.py). Full IEEE width (7.16 in).

    python report/scripts/make_search_protocols_fig.py
"""
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "figures", "fig_search_protocols.png")

BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, MUTED, GRID, SHARED = "#1a1a19", "#4a4a46", "#8a8a84", "#e4e3de", "#f3f2ee"
FULL = 7.16

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
                     "font.size": 8, "savefig.dpi": 300, "figure.dpi": 300})

COLS = [("Tagged", BLUE), ("Untagged original", ORANGE), ("Untagged patch", AQUA)]
SHARED_ROWS = [
    ("1", "Look from home"),
    ("2", "Rise to the search pose and look"),
    ("3", "Look where the block was last seen*"),
    ("4", "Still look at each fixed stop†"),
]
DIFF_ROW = ("5", "If still not found", [
    "Slow sweep of the whole base\nrange, watching for the tag;\non a glimpse, still looks there",
    "Give up",
    "Still look every 6° over\nthe rest of the base range",
])
NOTE = ("* Study 1 picks only; skipped in the study 2 search tests, which start blind.   "
        "† The same stops for all three (−29, 17, 23, 70, 76° in study 2). "
        "The tagged search also watches for the tag while turning between stops; the untagged ones look only when stopped.")


def main():
    fig = plt.figure(figsize=(FULL, 2.1))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(9, 100)
    ax.axis("off")

    x0, step_w = 1.0, 25.0                  # step label column
    col_w = (99.0 - x0 - step_w) / 3
    cx = [x0 + step_w + col_w * (i + 0.5) for i in range(3)]
    top, head_h, row_h, diff_h = 97.0, 10.0, 9.0, 24.0

    # header
    y = top - head_h
    for (name, c), x in zip(COLS, cx):
        ax.add_patch(Rectangle((x - col_w / 2 + 0.6, y), col_w - 1.2, head_h, color=c, lw=0))
        ax.text(x, y + head_h / 2, name, ha="center", va="center", color="white", fontweight="bold", fontsize=9)
    ax.text(x0 + 1, y + head_h / 2, "Step", ha="left", va="center", color=INK2, fontweight="bold", fontsize=9)

    # shared rows: one band across all three columns
    for num, label in SHARED_ROWS:
        y -= row_h
        ax.add_patch(Rectangle((x0, y + 0.5), 98.0, row_h - 1.0, color=SHARED, lw=0))
        ax.text(x0 + 1, y + row_h / 2, f"{num}.  {label}", ha="left", va="center", color=INK, fontsize=8.5)
        ax.text((cx[0] + cx[2]) / 2, y + row_h / 2, "same in all three", ha="center", va="center",
                color=MUTED, fontsize=8, style="italic")

    # the one difference
    y -= diff_h
    ax.add_patch(Rectangle((x0, y + 0.5), 98.0, diff_h - 1.0, fill=False, ec=INK, lw=0.9))
    ax.text(x0 + 1, y + diff_h / 2, f"{DIFF_ROW[0]}.  {DIFF_ROW[1]}", ha="left", va="center", color=INK,
            fontsize=8.5, fontweight="bold")
    for (name, c), x, txt in zip(COLS, cx, DIFF_ROW[2]):
        ax.add_patch(Rectangle((x - col_w / 2 + 0.6, y + 1.2), 0.8, diff_h - 2.4, color=c, lw=0))
        ax.text(x + 0.6, y + diff_h / 2, txt, ha="center", va="center", color=INK, fontsize=8.5,
                fontweight="bold" if txt == "Give up" else "normal", linespacing=1.25)
    ax.text(99.0, y - 1.2, "where they differ", ha="right", va="top", color=INK2, fontsize=7.5, style="italic")

    ax.text(x0, y - 7.5, NOTE, ha="left", va="top", color=INK2, fontsize=7, wrap=True)
    fig.savefig(OUT, facecolor="white")
    print("wrote", os.path.normpath(OUT))


if __name__ == "__main__":
    main()
