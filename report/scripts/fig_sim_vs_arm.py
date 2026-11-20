#!/usr/bin/env python3
"""
How well our search simulator predicted the final test: for every search (24 spots x original, patch, agent), the
simulator's seconds against the arm's, and whether it called found / not found right.

    python report/scripts/fig_sim_vs_arm.py --results <search_final results.jsonl> \
        --predictions report/results/search_predictions_final.json
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "..", "figures")          # figures land here; text results in RES
RES = os.path.join(HERE, "..", "results")
sys.path.insert(0, HERE)
from make_figures import plt, BLUE, ORANGE, AQUA, INK2, COL  # noqa: E402

COLORS = {"original": ORANGE, "patch": BLUE, "agent": AQUA}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", required=True)
    ap.add_argument("--predictions", required=True)
    ap.add_argument("--out", default=FIG)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    pred = json.load(open(a.predictions))["predicted"]
    rows = [json.loads(x) for x in open(a.results) if x.strip()]
    fig, ax = plt.subplots(figsize=(COL, 2.6))
    right = total = 0
    pts = {st: [] for st in COLORS}
    for r in rows:
        st = r["what"]
        if st not in COLORS or r.get("rc") != 0:
            continue
        p = pred[r["spot"]][st]
        total += 1
        right += int(bool(p["found"]) == bool(r.get("found")))
        if p["found"] and r.get("found"):
            pts[st].append((p["s"], r["total_s"]))
        elif r.get("found") != p["found"]:
            ax.scatter([p["s"] if p["found"] else 0], [r["total_s"] if r.get("found") else 0], marker="x", s=30,
                       color=COLORS[st], zorder=4)
    allp = []
    for st, v in pts.items():
        if v:
            x, y = np.array(v).T
            ax.scatter(x, y, s=12, color=COLORS[st], label=f"{st} ({len(v)})", zorder=3, alpha=0.85)
            allp += v
    x, y = np.array(allp).T
    rank = lambda v: np.argsort(np.argsort(v))            # noqa: E731
    r = np.corrcoef(rank(x), rank(y))[0, 1]               # Spearman: one surprising spot doesn't swing it
    off = float(np.median(y - x))
    lim = max(x.max(), y.max()) * 1.05
    ax.plot([0, lim], [0, lim], color=INK2, lw=0.6, ls=(0, (3, 2)), label="same time")
    ax.plot([0, lim], [off, off + lim], color=INK2, lw=0.8, label=f"simulator + {off:.0f} s (median gap)")
    ax.set_xlim(0, lim)
    ax.set_ylim(0, lim)
    ax.set_xlabel("Simulator, seconds to find")
    ax.set_ylabel("Arm, seconds to find")
    ax.legend(fontsize=5.5, frameon=False, loc="upper left")
    ax.text(0.98, 0.04, f"found / not found right: {right}/{total}\nrank correlation {r:.2f} where both found it", fontsize=6,
            ha="right", va="bottom", transform=ax.transAxes, color=INK2)
    fig.tight_layout()
    fig.savefig(os.path.join(a.out, "fig_sim_vs_arm.png"), dpi=300)
    plt.close(fig)
    print(f"found/not found right {right}/{total}; Spearman {r:.3f}; median arm - sim {off:+.1f} s; n = {len(allp)}")


if __name__ == "__main__":
    main()
