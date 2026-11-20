#!/usr/bin/env python3
"""
Figures from the experiment agent's own debug pictures (its untagged/scratch/, recovered from the WSL disk). These
are the agent's working output, saved by its own scripts during the session; nothing here re-runs its code.

    python report/scripts/make_agent_figs.py <agent_data folder>

  fig_agent_steps.png   one tower-camera photo, the agent's cream-colour map of it, and its box fits (two columns)
  fig_agent_hand.png    a hand-camera photo next to the agent's drawing of the table tags it aligned it to (one column)
"""
import argparse
import os

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
                     "savefig.dpi": 300, "figure.dpi": 300})
INK = "#1a1a19"
COL, FULL = 3.5, 7.16
SHOT = "20261116_122023_845_torre"     # the agent's first tower photo (19:20 UTC): block A, the arm, the chair


def rgb(path):
    im = cv2.imread(path)
    if im is None:
        raise SystemExit(f"missing: {path}")
    return cv2.cvtColor(im, cv2.COLOR_BGR2RGB)


def panels(ims, labels, width, out):
    h = ims[0].shape[0]
    ims = [cv2.resize(i, (round(i.shape[1] * h / i.shape[0]), h)) for i in ims]
    ratio = sum(i.shape[1] for i in ims) / h
    gap = 0.012
    fig = plt.figure(figsize=(width, width / ratio * (1 + gap * (len(ims) - 1))))
    x = 0.0
    total = sum(i.shape[1] for i in ims) * (1 + gap * (len(ims) - 1))
    for im, lab in zip(ims, labels):
        w = im.shape[1] / total
        ax = fig.add_axes([x, 0, w, 1])
        ax.imshow(im)
        ax.axis("off")
        ax.text(0.02, 0.97, lab, transform=ax.transAxes, fontsize=7, color=INK, va="top",
                bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none"))
        x += w + gap * im.shape[1] / total * len(ims) / (len(ims) - 1 if len(ims) > 1 else 1)
    fig.savefig(out)
    plt.close(fig)
    print("wrote " + out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("agent_data")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "figures"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    s = os.path.join(a.agent_data, "_agent_untagged_folder", "scratch")

    cream = rgb(os.path.join(s, f"cream_{SHOT}.jpg"))           # photo | cream map, side by side
    half = cream.shape[1] // 2
    fit = rgb(os.path.join(s, f"fit_{SHOT}.jpg"))
    panels([cream[:, :half], cream[:, half:], fit], ["(a) tower photo", "(b) cream map", "(c) box fits"],
           FULL, os.path.join(a.out, "fig_agent_steps.png"))

    ecc = rgb(os.path.join(s, "ecc_dbg.jpg"))                    # hand photo | drawn table tags
    half = ecc.shape[1] // 2
    panels([ecc[:, :half], ecc[:, half:]], ["(a) hand camera", "(b) tags drawn from the model"],
           COL, os.path.join(a.out, "fig_agent_hand.png"))


if __name__ == "__main__":
    main()
