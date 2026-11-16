#!/usr/bin/env python3
"""
The 20 trial spots and a printable sheet of 33 mm placing squares.

    python trials/make_spots.py            writes trials/spots.json (once: keeps an existing one) and trials/spot_squares.pdf

Spots: 300-360 mm from the base axis, bearings -45..+50 deg, random block turn (-45..45), shuffled order, fixed seed.
Each square goes under the block, fully hidden (33 mm + tape < 39.7 mm). Cut the number off before taping. The list
stays in this repo; it never goes near the agent.
"""
import json
import os
import random

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

HERE = os.path.dirname(os.path.abspath(__file__))
N, SIDE, SEED = 20, 33.0, 4401


def spots():
    p = os.path.join(HERE, "spots.json")
    if os.path.exists(p):
        return json.load(open(p))
    rng = random.Random(SEED)
    out = [{"spot": f"S{k + 1:02d}", "out_mm": round(rng.uniform(300, 360), 1),
            "bearing_deg": round(rng.uniform(-45, 50), 1), "turn_deg": round(rng.uniform(-45, 45), 1)} for k in range(N)]
    json.dump(out, open(p, "w"), indent=1)
    return out


def sheet(rows):
    W, H = 215.9, 279.4
    fig = plt.figure(figsize=(W / 25.4, H / 25.4))
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.set_aspect("equal"); ax.axis("off")
    ax.text(W / 2, H - 12, "Trial spot squares, 33 x 33 mm: print at 100%, check the ruler, cut the number off",
            ha="center", fontsize=9)
    for i, r in enumerate(rows):
        c, k = i % 4, i // 4
        x, y = 22 + c * 46, H - 62 - k * 46
        ax.add_patch(Rectangle((x, y), SIDE, SIDE, facecolor="0.15", edgecolor="none"))
        ax.text(x + SIDE / 2, y - 4, r["spot"], ha="center", fontsize=7)
    rx = (W - 100) / 2
    ax.add_patch(Rectangle((rx, 14), 100, 1, facecolor="black"))
    for t in range(0, 101, 10):
        ax.add_patch(Rectangle((rx + t - 0.1, 15), 0.2, 4, facecolor="black"))
        ax.text(rx + t, 21.5, str(t), ha="center", fontsize=6)
    fig.savefig(os.path.join(HERE, "spot_squares.pdf"))


if __name__ == "__main__":
    rows = spots()
    sheet(rows)
    for r in rows:
        print(f"{r['spot']}  {r['out_mm']:5.1f} mm out  bearing {r['bearing_deg']:+5.1f}  turn {r['turn_deg']:+5.1f}")
