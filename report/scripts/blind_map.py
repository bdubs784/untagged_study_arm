#!/usr/bin/env python3
"""
Where on the table can each untagged search see the block from home? Offline, from the world model only.

    python report/scripts/blind_map.py --world <world.json> [--home <home_pose.json>] [--runs <grasp_runs>]

For every spot of the reach area (block upright, its top at table + CUBE_MM) and every still look a search makes, the
spot counts as seen if the block's top is inside a base camera's picture by at least --edge px (grasp's own
SEARCH_EDGE_PX by default, the margin the search stops were chosen with) and the straight line from the camera to it
does not pass through the arm (the upper arm, forearm and hand as capsules). Every search starts the same way: the
look from home, then the look from the search pose at the same base angle; then each strategy's still looks:
  original  the greedy search stops only (as run before the Nov 16 fix)
  patch     those stops, then a still look every UNTAGGED_STEP_DEG (the Nov 16 fix)
Writes fig_blind_map.png and blind_map.json (coverage and looks-to-find per strategy), and prints where the 20 trial
squares fall when --runs gives the run files (their block positions come from the tagged runs).

Not modelled: find_block itself (a spot in view can still be missed), the cables and tower parts, lighting.
"""
import argparse
import glob
import json
import math
import os
import sys

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "..", "figures")          # figures land here; text results in RES
RES = os.path.join(HERE, "..", "results")
sys.path.insert(0, os.path.join(HERE, "..", "..", "arm", "pi"))
from armlab.world import World  # noqa: E402
from armlab.modes import grasp as G  # noqa: E402
from armlab import grasp as _g  # noqa: E402
from armlab.cube import CUBE_MM  # noqa: E402

INK, INK2, MUTED, GRID = "#1a1a19", "#4a4a46", "#8a8a84", "#e4e3de"
RAMP = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]   # light -> dark: more looks
BLIND = "#eb6834"
BINS = [0.5, 1.5, 2.5, 3.5, 6.5, 10.5, 20.5, 40.5]         # looks: 1, 2, 3, 4-6, 7-10, 11-20, 21+
CAPSULES = (("U", "F", 32.0), ("F", "H", 28.0), ("H", "TIP", 30.0))   # arm segments as capsules (radius, mm)
DEFAULT_HOME = [5.8, 75.0, 60.0]


def seg_dist(p, q, a, b):
    """Shortest distance between segments p-q (rows) and a-b (one segment)."""
    d1, d2, r = q - p, b - a, p - a
    aa, ee, ff = np.einsum("ij,ij->i", d1, d1), float(d2 @ d2), r @ d2
    cc, bb = np.einsum("ij,ij->i", d1, r), d1 @ d2
    den = aa * ee - bb * bb
    s = np.where(den > 1e-9, np.clip((bb * ff - cc * ee) / np.where(den > 1e-9, den, 1), 0, 1), 0.0)
    t = (bb * s + ff) / ee
    t = np.clip(t, 0, 1)
    s = np.where(t == 0, np.clip(-cc / np.maximum(aa, 1e-9), 0, 1), np.where(t == 1, np.clip((bb - cc) / np.maximum(aa, 1e-9), 0, 1), s))
    c1 = p + d1 * s[:, None]
    c2 = a + d2 * t[:, None]
    return np.linalg.norm(c1 - c2, axis=1)


def arm_points(w, q, b):
    parts = dict(zip(("W", "U", "F", "H", "T", "G"), w.parts(q[:4], b)))
    pts = {k: np.asarray(v[1], float) for k, v in parts.items()}
    R, o = parts["G"]
    pts["TIP"] = np.asarray(o, float) + np.asarray(R, float) @ np.asarray(w.tip_in_G, float)
    return pts


EDGE_PX = {"torre": 10.0, "webcam": 100.0}   # calibrated on the Nov 16 untagged searches (see calibrate())
ARM_CLEAR_MM = 32.0                          # ...the line of sight must pass this far outside the arm capsules


def seen(w, X, q, b, edge, arm_clear=ARM_CLEAR_MM):
    """bool per point: in some base camera's picture by edge px (a number, or {camera: px}), with the line of
    sight at least arm_clear mm outside the arm's capsules."""
    arm = arm_points(w, q, b)
    out = np.zeros(len(X), bool)
    for cam in G.BASE_CAMS:
        if cam not in w.cams:
            continue
        R, t = w.camera_pose(cam, q[:4], b)
        R, t = np.asarray(R, float), np.asarray(t, float)
        px = np.array(w.project(cam, X, q[:4], b), float).reshape(-1, 2)
        px[(X @ R.T + t)[:, 2] <= 0] = np.nan
        wide, high = _g.CAM_SIZE_PX[cam]
        e = edge.get(cam, 0.0) if isinstance(edge, dict) else edge
        room = np.minimum(np.minimum(px[:, 0], wide - px[:, 0]), np.minimum(px[:, 1], high - px[:, 1])) - e
        ok = np.where(np.isfinite(room), room, -1e9) >= 0
        C = -R.T @ t
        P = np.repeat(C[None, :], len(X), axis=0)
        for a, bb, rad in CAPSULES:
            ok &= seg_dist(P, X, arm[a], arm[bb]) - rad >= arm_clear
        out |= ok
    return out


def calibrate(w, runs_dir, q_search, edge, arm_clear):
    """Every still search look of the Nov 16 untagged runs, from their traces: the stop it found the block at
    (the last one) and the stops before it that missed, with the block where that run later grabbed it. Returns
    [(run, base, found, predicted)] for the rule used here."""
    out = []
    for f in sorted(glob.glob(os.path.join(runs_dir, "grasp_*.json"))):
        d = json.load(open(f))
        o = d.get("outcome") or {}
        if o.get("locator") != "untagged" or not (d.get("block") or {}).get("xyz"):
            continue
        ev = (o.get("trace") or {}).get("events", [])
        stops = [float(e[3].split()[-1]) for e in ev if isinstance(e[3], str) and e[3].startswith("search stop")]
        x, y = d["block"]["xyz"][:2]
        P = np.array([[x, y, w.table_height(x, y) + CUBE_MM]])
        for k, b in enumerate(stops):
            out.append((os.path.basename(f)[6:-5], b, k == len(stops) - 1, bool(seen(w, P, q_search, b, edge, arm_clear)[0])))
    return out


def sequence(kind, plan):
    """[(pose, base)] of every look a search makes, in order: home, search pose, then the strategy's stops."""
    return [("home", 0.0), ("search", 0.0)] + [("search", float(t)) for t in plan]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--world", required=True)
    ap.add_argument("--home", default=None, help="home_pose.json (default: shoulder 5.8, elbow 75, wrist 60)")
    ap.add_argument("--runs", default=None, help="grasp_runs folder: mark the 20 trial squares")
    ap.add_argument("--edge", type=float, default=None,
                    help="one edge margin for both cameras, px (default: the calibrated torre 10 / webcam 100)")
    ap.add_argument("--arm-clear", type=float, default=ARM_CLEAR_MM)
    ap.add_argument("--out", default=FIG)
    ap.add_argument("--height", type=float, default=None, help="figure height in inches (shrinks the maps, not the text)")
    a = ap.parse_args()
    if a.out:
        os.makedirs(a.out, exist_ok=True)
    w = World(a.world)
    edge = EDGE_PX if a.edge is None else a.edge
    home = json.load(open(a.home))["pose"] if a.home else DEFAULT_HOME
    level = [G.ROLL_SLIDER, G.TRAVEL_GRIP]
    q_home, q_search = list(home) + level, list(G.SEARCH_POSE) + level
    ax, ay = w.axis[:2]
    # the area the search is meant to cover (search_stops' own target: PRACTICE_R x PRACTICE_BEARING, +-20 mm / +-5 deg)
    rr = np.arange(G.PRACTICE_R[0] - 20.0, G.PRACTICE_R[1] + 20.0 + 1e-6, 4.0)
    bb = np.arange(G.PRACTICE_BEARING[0] - 5.0, G.PRACTICE_BEARING[1] + 5.0 + 1e-6, 2.0)
    R_, B_ = np.meshgrid(rr, bb)
    xs = ax + R_ * np.cos(np.radians(B_))
    ys = ay + R_ * np.sin(np.radians(B_))
    X = np.array([[x, y, w.table_height(x, y) + CUBE_MM] for x, y in zip(xs.ravel(), ys.ravel())])
    cache = {}

    def vis(pose, b):
        key = (pose, round(b, 2))
        if key not in cache:
            cache[key] = seen(w, X, q_home if pose == "home" else q_search, b, edge, a.arm_clear)
        return cache[key]

    res = {}
    for kind in ("original", "patch"):
        plan = G.untagged_plan(w, 0.0, kind)
        seq = sequence(kind, plan)
        first = np.full(len(X), -1)
        secs = np.full(len(X), np.nan)
        t, b_prev = 0.0, 0.0
        for k, (pose, b) in enumerate(seq):
            t += abs(b - b_prev) / G.SEARCH_DPS + 1.0           # turn at SEARCH_DPS, ~1 s per still look
            b_prev = b
            v = vis(pose, b) & (first < 0)
            first[v], secs[v] = k + 1, t
        res[kind] = {"plan": plan, "first": first, "secs": secs, "n_looks": len(seq)}
        cov = float(np.mean(first > 0))
        print(f"{kind}: {len(seq)} looks; covers {100 * cov:.1f}% of the area; median looks to find "
              f"{np.median(first[first > 0]):.0f}; blind spots {int(np.sum(first < 0))} of {len(X)}")

    squares = {}
    if a.runs:
        sys.path.insert(0, HERE)
        from make_figures import pick_log
        log = pick_log(os.path.join(HERE, "..", "..", "study1_find_block", "trials", "pick_log.md"))
        for s, (run, _) in log["tagged"].items():
            f = os.path.join(a.runs, run + ".json")
            if os.path.exists(f):
                blk = json.load(open(f)).get("block") or {}
                if blk.get("xyz"):
                    squares[s] = blk["xyz"][:2]
        for s, (x, y) in sorted(squares.items()):
            P = np.array([[x, y, w.table_height(x, y) + CUBE_MM]])
            out = []
            for kind in ("original", "patch"):
                k_found = next((k + 1 for k, (pose, b) in enumerate(sequence(kind, res[kind]["plan"]))
                                if seen(w, P, q_home if pose == "home" else q_search, b, edge, a.arm_clear)[0]), None)
                out.append(f"{kind} {'look ' + str(k_found) if k_found else 'BLIND'}")
            r = math.hypot(x - ax, y - ay)
            brg = math.degrees(math.atan2(y - ay, x - ax))
            print(f"   {s} ({r:.0f} mm, {brg:+.0f}): " + ", ".join(out))

    calib = []
    if a.runs:
        calib = calibrate(w, a.runs, q_search, edge, a.arm_clear)
        agree = sum(1 for *_, f, p in calib if f == p)
        print(f"rule vs the {len(calib)} real search looks of Nov 16: {agree} agree "
              + "; ".join(f"{r} base {b:+.0f}: real {'found' if f else 'missed'}, rule {'sees' if p else 'blind'}"
                          for r, b, f, p in calib if f != p))

    # --height shrinks the maps but keeps the figure 7.16 in wide (no tight crop), so the paper's
    # width=\textwidth keeps the text at its printed size
    h = a.height or 1.85
    fig, axs = plt.subplots(1, 2, figsize=(7.16, h))
    fig.subplots_adjust(left=0.0, right=0.86, bottom=0.02, top=1 - 0.30 / h, wspace=0.02)
    for axp, kind, title in ((axs[0], "original", "Original untagged search protocol"),
                             (axs[1], "patch", "Patch search protocol (+ a look every 6°)")):
        first = res[kind]["first"].reshape(R_.shape)
        px, py = R_ * np.sin(np.radians(B_)), R_ * np.cos(np.radians(B_))
        cmap = matplotlib.colors.ListedColormap(RAMP)
        norm = matplotlib.colors.BoundaryNorm(BINS, len(RAMP))
        m = np.ma.masked_where(first < 0, first)
        pc = axp.pcolormesh(px, py, m, cmap=cmap, norm=norm, shading="nearest")
        blind = np.ma.masked_where(first >= 0, np.ones_like(first))
        axp.pcolormesh(px, py, blind, cmap=matplotlib.colors.ListedColormap([BLIND]), shading="nearest")
        for s, (x, y) in squares.items():
            r = math.hypot(x - ax, y - ay)
            brg = math.radians(math.degrees(math.atan2(y - ay, x - ax)))
            mk = "X" if s in ("S12", "S13") else "o"
            axp.scatter([r * math.sin(brg)], [r * math.cos(brg)], s=14 if mk == "o" else 26, marker=mk,
                        facecolor="white", edgecolor=INK, linewidth=0.8, zorder=4)
            if s in ("S12", "S13"):
                axp.annotate(s[1:], (r * math.sin(brg), r * math.cos(brg)), xytext=(3, 3), textcoords="offset points",
                             fontsize=6, color=INK)
        cov = 100 * float(np.mean(res[kind]["first"] > 0))
        axp.set_title(f"{title}\n{cov:.0f}% of the search area seen, up to {res[kind]['n_looks']} looks", fontsize=7.5)
        axp.set_aspect("equal")
        axp.set_xlim(px.min() - 5, px.max() + 5)              # crop to the area: the arm base (0, 0) would add
        y_lo = py.min()                                        # a band of white below it, so it gets a label instead
        axp.set_ylim(y_lo - 40, py.max() + 5)
        axp.annotate("", (0, y_lo - 24), xytext=(0, y_lo - 6),
                     arrowprops=dict(arrowstyle="-|>", color=INK2, lw=0.6))
        axp.annotate("to arm base", (0, y_lo - 27), ha="center", va="top", fontsize=6, color=INK2)
        axp.axis("off")
    cb = fig.colorbar(pc, cax=fig.add_axes([0.875, 0.16, 0.012, 0.64]), ticks=[1, 2, 3, 5, 8.5, 15.5, 30.5])
    cb.ax.set_yticklabels(["1 (home)", "2", "3", "4-6", "7-10", "11-20", "21+"])
    cb.set_label("looks to find the block", fontsize=6.5)
    cb.ax.tick_params(labelsize=6)
    from matplotlib.lines import Line2D
    from matplotlib.patches import Patch
    handles = [Patch(facecolor=BLIND, label="never seen"),
               Line2D([], [], marker="o", ls="", ms=3.5, mfc="white", mec=INK, mew=0.8, label="Study 1 square"),
               Line2D([], [], marker="X", ls="", ms=4.5, mfc="white", mec=INK, mew=0.8, label="S12/S13")]
    axs[0].legend(handles=handles, loc="upper left", fontsize=5.5, frameon=False, handlelength=1.0,
                  handletextpad=0.4, borderaxespad=0.0, labelspacing=0.3)
    fig.savefig(os.path.join(a.out, "fig_blind_map.png"), dpi=300, bbox_inches=None if a.height else "tight")
    json.dump({k: {"plan": v["plan"], "n_looks": v["n_looks"],
                   "coverage": float(np.mean(v["first"] > 0)),
                   "median_looks": float(np.median(v["first"][v["first"] > 0]))} for k, v in res.items()}
              | {"rule": {"edge_px": edge, "arm_clear_mm": a.arm_clear},
                 "calibration": [{"run": r, "base": b, "found": f, "predicted": p} for r, b, f, p in calib]},
              open(os.path.join(RES if a.out == FIG else a.out, "blind_map.json"), "w"), indent=1)
    print("wrote fig_blind_map.png, blind_map.json")


if __name__ == "__main__":
    main()
