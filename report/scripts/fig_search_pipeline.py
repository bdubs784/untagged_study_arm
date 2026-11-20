#!/usr/bin/env python3
"""
The search experiment's pipeline figure (same style as make_figures.py's fig_pipeline), for the report.

    python report/scripts/fig_search_pipeline.py      writes fig_search_pipeline.png
"""
import argparse
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "..", "figures")          # figures land here; text results in RES
RES = os.path.join(HERE, "..", "results")
sys.path.insert(0, HERE)
from make_figures import BLUE, ORANGE, AQUA, INK, INK2, FULL  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=FIG)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "savefig.dpi": 300})
    fig, ax = plt.subplots(figsize=(FULL, 2.25))
    ax.set_xlim(-0.8, 100.8)
    ax.set_ylim(0, 31)
    ax.axis("off")

    def node(x, y, w, h, title, sub="", color=BLUE, fill="#f3f7fd"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.25,rounding_size=0.8", fc=fill, ec=color,
                                    lw=1.0))
        ax.text(x + w / 2, y + h - 1.5, title, ha="center", va="top", fontsize=7.5, color=INK, weight="bold")
        if sub:
            ax.text(x + w / 2, y + h - 4.6, sub, ha="center", va="top", fontsize=6.2, color=INK2, linespacing=1.25)

    def arrow(x0, y0, x1, y1, two=False):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="<|-|>" if two else "-|>", mutation_scale=7,
                                     color=INK2, lw=0.9, shrinkA=0, shrinkB=0))

    ax.text(0, 30.5, "1  Development: a second isolated agent writes a search strategy to beat the patch",
            fontsize=7.5, color=INK, va="top", style="italic")
    ax.text(20, 14.0, "2  Evaluation: same spots, all three strategies, each search from home",
            fontsize=7.5, color=INK, va="top", style="italic")
    node(0, 17.0, 22, 11, "Search agent", "Claude Code, sandboxed\nbrief: beat patch on\nfound rate and time",
         ORANGE, "#fdf1ec")
    node(28, 17.0, 20, 11, "MCP tools", "run_search(original | patch\n| mine), relocate(x, y)\nphoto, look, hover")
    node(54, 17.0, 21, 11, "Lab mode on the Pi", "token + lock file\nstrategy code scanned\nbefore it loads")
    node(81, 17.0, 19, 11, "Arm + base cameras", "home, then still looks\nfind_block (frozen)", "#4a4a46", "#f4f4f2")
    arrow(22.3, 22.5, 27.7, 22.5, two=True)
    arrow(48.3, 22.5, 53.7, 22.5)
    arrow(75.3, 22.5, 80.7, 22.5)
    node(0, 1.0, 17, 10.5, "search_strategy.py", "next_look(history, info)\n→ base angle or stop\nfrozen", ORANGE,
         "#fdf1ec")
    node(22, 1.0, 22, 10.5, "Place the block", "drawn spot, by hand\nmap + check sweep\nconfirms where it is", AQUA,
         "#eaf7f1")
    node(49, 1.0, 29, 10.5, "Three searches, shuffled order",
         "original  ·  patch  ·  agent\neach: home → look → still looks → home")
    node(83, 1.0, 17, 10.5, "Scored", "found the right block?\nseconds, looks\npaired tests", "#4a4a46", "#f4f4f2")
    arrow(8.5, 16.7, 8.5, 11.8)
    arrow(17.3, 6.2, 21.7, 6.2)
    arrow(44.3, 6.2, 48.7, 6.2)
    arrow(78.3, 6.2, 82.7, 6.2)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.98, bottom=0.02)
    fig.savefig(os.path.join(a.out, "fig_search_pipeline.png"))
    plt.close(fig)
    print("wrote fig_search_pipeline.png")


if __name__ == "__main__":
    main()
