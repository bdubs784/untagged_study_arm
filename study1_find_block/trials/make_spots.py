#!/usr/bin/env python3
"""
A printable sheet of 20 numbered 33 mm placing squares for the trial spots.

    python study1_find_block/trials/make_spots.py            writes study1_find_block/trials/spot_squares.pdf (dark grey) and spot_squares_blue.pdf

Blaine places the squares; each goes under the block, fully hidden (33 mm + tape < 39.7 mm). Cut the number off
before taping. Where each spot is comes from the tagged baseline's own look at the block there (its run file).
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
N, SIDE = 20, 33.0


def sheet(rows, color="0.15", name="spot_squares.pdf"):
    W, H = 215.9, 279.4
    fig = plt.figure(figsize=(W / 25.4, H / 25.4))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.set_aspect("equal"); ax.axis("off")
    ax.text(W / 2, H - 12, "Trial spot squares, 33 x 33 mm: print at 100%, check the ruler, cut the number off",
            ha="center", fontsize=9)
    for i, r in enumerate(rows):
        c, k = i % 4, i // 4
        x, y = 22 + c * 46, H - 62 - k * 46
        ax.add_patch(Rectangle((x, y), SIDE, SIDE, facecolor=color, edgecolor="none"))
        ax.text(x + SIDE / 2, y - 4, r["spot"], ha="center", fontsize=7)
    rx = (W - 100) / 2
    ax.add_patch(Rectangle((rx, 14), 100, 1, facecolor="black"))
    for t in range(0, 101, 10):
        ax.add_patch(Rectangle((rx + t - 0.1, 15), 0.2, 4, facecolor="black"))
        ax.text(rx + t, 21.5, str(t), ha="center", fontsize=6)
    fig.savefig(os.path.join(HERE, name))


if __name__ == "__main__":
    rows = [{"spot": f"S{k + 1:02d}"} for k in range(N)]
    sheet(rows)
    sheet(rows, color="#1f5fbf", name="spot_squares_blue.pdf")
    print("wrote study1_find_block/trials/spot_squares.pdf and spot_squares_blue.pdf")
