#!/usr/bin/env python3
"""
fig_search_protocols.png: what the three search protocols share and where they differ (from search() and
untagged_plan() in arm/pi/armlab/modes/grasp.py). One IEEE column (3.5 in).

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
INK, INK2, MUTED, SHARED = "#1a1a19", "#4a4a46", "#8a8a84", "#f3f2ee"
COL_W = 3.5

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
                     "font.size": 7, "savefig.dpi": 300, "figure.dpi": 300})

SHARED_ROWS = ["1.  Look from home",
               "2.  Rise to the search pose and look",
               "3.  Look where the block was last seen*",
               "4.  Still look at each fixed stop†"]
COLS = [("Tagged", BLUE, "Slow sweep of the\nwhole range, watching\nfor the tag; still\nlooks on a glimpse"),
        ("Untagged original", ORANGE, "Give up"),
        ("Untagged patch", AQUA, "Still look every 6°\nover the rest of\nthe range")]
NOTE = ("* Study 1 picks only; skipped in the study 2 tests.  † Same stops for all three (−29, 17, 23,\n"
        "70, 76° in study 2). The tagged search also watches for the tag while turning;\n"
        "the untagged ones look only when stopped.")


def main():
    fig = plt.figure(figsize=(COL_W, 2.2))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")

    x0, x1 = 1.0, 99.0
    y = 98.0
    ax.text(x0 + 1, y, "Same in all three", ha="left", va="top", color=INK2, fontweight="bold", fontsize=7)
    y -= 6.5
    row_h = 8.0
    for label in SHARED_ROWS:
        y -= row_h
        ax.add_patch(Rectangle((x0, y + 0.6), x1 - x0, row_h - 1.2, color=SHARED, lw=0))
        ax.text(x0 + 2, y + row_h / 2, label, ha="left", va="center", color=INK, fontsize=7.5)

    y -= 3.0
    ax.text(x0 + 1, y, "5.  If still not found: where they differ", ha="left", va="top", color=INK,
            fontweight="bold", fontsize=7.5)
    y -= 6.0
    col_w = (x1 - x0) / 3
    head_h, body_h = 7.0, 22.0
    for i, (name, c, txt) in enumerate(COLS):
        cx0 = x0 + i * col_w + 0.6
        w = col_w - 1.2
        ax.add_patch(Rectangle((cx0, y - head_h), w, head_h, color=c, lw=0))
        ax.text(cx0 + w / 2, y - head_h / 2, name, ha="center", va="center", color="white", fontweight="bold",
                fontsize=7)
        ax.add_patch(Rectangle((cx0, y - head_h - body_h), w, body_h, fill=False, ec=c, lw=0.9))
        ax.text(cx0 + w / 2, y - head_h - body_h / 2, txt, ha="center", va="center", color=INK,
                fontsize=6.8 if txt != "Give up" else 8, fontweight="bold" if txt == "Give up" else "normal",
                linespacing=1.2)
    y -= head_h + body_h + 2.0
    ax.text(x0, y, NOTE, ha="left", va="top", color=INK2, fontsize=5.8, linespacing=1.25)
    fig.savefig(OUT, facecolor="white", bbox_inches="tight", pad_inches=0.02)
    print("wrote", os.path.normpath(OUT))


if __name__ == "__main__":
    main()
