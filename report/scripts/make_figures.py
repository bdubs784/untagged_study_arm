#!/usr/bin/env python3
"""
The report's figures and results table, all from the study's own data (nothing typed in by hand except the pick
outcomes, which come from study1_find_block/trials/pick_log.md).

    python report/scripts/make_figures.py --data <pi_data_nov16> --bundle <untagged_replay_bundle> \
        --transcript <agent transcript .jsonl>

Writes:
  fig_pipeline.png      the study at a glance: the agent's isolated session, then the frozen code in the grasp program
  fig_square_map.png    the 20 squares seen from above, by outcome in each run
  fig_accuracy.png      find_block's error at each kept answer spot, against the go/no-go bars
  fig_agent_timeline.png  the agent's hour: every tool call, the question and the two data requests
  table_results.md      held counts, 95% Wilson intervals, exact McNemar test, paired Newcombe interval

Every figure is sized for one IEEE column (3.5 in) except the pipeline, which spans both (7.16 in).
"""
import argparse
import collections
import datetime as dt
import json
import math
import os
import re
import sys

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "..", "figures")          # figures land here; text results in RES
RES = os.path.join(HERE, "..", "results")
sys.path.insert(0, os.path.join(HERE, "..", "..", "arm", "pi"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "study1_find_block", "scoring"))

# Palette: categorical slots in fixed order, text inks, recessive grid
BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"
INK, INK2, MUTED, GRID, SURFACE = "#1a1a19", "#4a4a46", "#8a8a84", "#e4e3de", "#ffffff"
COL, FULL = 3.5, 7.16

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"], "font.size": 8,
    "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": False, "legend.frameon": False,
    "savefig.dpi": 300, "figure.dpi": 300,
})

# As-run untagged misses (headline); S13 also held on its one redo after the search fix (secondary number)
AS_RUN_UNTAGGED_MISSES = {"S07", "S12", "S13"}
LABEL_AT = {"S20": (5, -8), "S01": (5, 3), "S13": (-4, 4), "S19": (-4, -9)}   # squares that sit close together


# ------------------------------------------------------------------------------------------------ pick outcomes
def pick_log(path):
    """{'tagged': {spot: (run, held)}, 'untagged': {...}} from study1_find_block/trials/pick_log.md."""
    out, part = {"tagged": {}, "untagged": {}}, None
    for line in open(path, encoding="utf-8"):
        if line.startswith("## Tagged"):
            part = "tagged"
        elif line.startswith("## Untagged"):
            part = "untagged"
        m = re.match(r"\| (S\d\d) \| (grasp_\d+_\d+)[^|]*\| ([^|]*)\| ([^|]*)\|", line)
        if part and m:
            spot, run, squeeze, seen = m.groups()
            out[part][spot] = (run, squeeze.strip() == "held" and seen.strip().startswith("yes"))
    return out


def outcomes(log):
    """{spot: (tagged held, untagged held as run, untagged held after the fix)}."""
    res = {}
    for s in sorted(log["tagged"]):
        t = log["tagged"][s][1]
        u_fix = log["untagged"][s][1]
        u_run = u_fix and s not in AS_RUN_UNTAGGED_MISSES
        res[s] = (t, u_run, u_fix)
    return res


# ------------------------------------------------------------------------------------------------------ stats
def wilson(k, n, z=1.959964):
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def mcnemar_exact(b, c):
    """Two-sided exact McNemar p from the discordant counts."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, p)


def newcombe_paired(a, b, c, d, z=1.959964):
    """Newcombe's (1998, method 10) 95% interval for the difference of two paired proportions, p1 - p2.

    a = both succeed, b = only the first, c = only the second, d = neither: the 2x2 table behind McNemar's test,
    where b and c are the discordant counts. The two Wilson intervals are combined through phi, the
    continuity-corrected correlation of the pairs (0 when a margin is empty or full). Returns (difference, lower, upper).
    """
    n = a + b + c + d
    if n == 0:
        raise ValueError("no pairs")
    p1, p2 = (a + b) / n, (a + c) / n
    l1, u1 = wilson(a + b, n, z)
    l2, u2 = wilson(a + c, n, z)
    prod = (a + b) * (c + d) * (a + c) * (b + d)
    bc = a * d - b * c
    if prod == 0:
        phi = 0.0
    elif bc > n / 2:
        phi = (bc - n / 2) / math.sqrt(prod)
    elif bc >= 0:
        phi = 0.0
    else:
        phi = bc / math.sqrt(prod)
    diff = p1 - p2
    lo = diff - math.sqrt(max(0.0, (p1 - l1) ** 2 + (u2 - p2) ** 2 - 2 * phi * (p1 - l1) * (u2 - p2)))
    hi = diff + math.sqrt(max(0.0, (u1 - p1) ** 2 + (p2 - l2) ** 2 - 2 * phi * (u1 - p1) * (p2 - l2)))
    return diff, lo, hi


def table(res, out):
    n = len(res)
    t = sum(v[0] for v in res.values())
    rows = [("Tagged (AprilTag lid)", t, None)]
    for name, i in (("Untagged, as run", 1), ("Untagged, after the search fix", 2)):
        u = sum(v[i] for v in res.values())
        b = sum(1 for v in res.values() if v[0] and not v[i])
        c = sum(1 for v in res.values() if v[i] and not v[0])
        rows.append((name, u, (b, c, mcnemar_exact(b, c))))
    lines = ["| Run | Held | 95% Wilson interval | Misses | Paired exact McNemar vs tagged |",
             "| --- | --- | --- | --- | --- |"]
    for (name, k, mc), idx in zip(rows, (0, 1, 2)):
        lo, hi = wilson(k, n)
        miss = ", ".join(s for s, v in res.items() if not v[idx])
        mtxt = "-" if mc is None else f"tagged only {mc[0]}, untagged only {mc[1]}, p = {mc[2]:.2f}"
        lines.append(f"| {name} | {k}/{n} | {100 * lo:.0f}-{100 * hi:.0f}% | {miss} | {mtxt} |")
    # how big a difference the data can rule out: tagged minus untagged, in percentage points
    # (a = both held, b = tagged only, c = untagged only, d = neither)
    pts = lambda x: f"{round(100 * x):+d}" if round(100 * x) else "0"  # noqa: E731
    extra = ["", "Paired difference in success rate, tagged minus untagged, with a 95% Newcombe interval "
                 "(percentage points):", ""]
    for name, i in (("Untagged, as run", 1), ("Untagged, after the search fix", 2)):
        a = sum(1 for v in res.values() if v[0] and v[i])
        b = sum(1 for v in res.values() if v[0] and not v[i])
        c = sum(1 for v in res.values() if v[i] and not v[0])
        diff, lo, hi = newcombe_paired(a, b, c, n - a - b - c)
        extra.append(f"- {name}: {pts(diff)} points ({pts(lo)} to {pts(hi)})")
    txt = "# Pick results (generated by make_figures.py)\n\n" + "\n".join(lines + extra) + "\n"
    open(os.path.join(out, "table_results.md"), "w", encoding="utf-8").write(txt)
    print(txt)


# --------------------------------------------------------------------------------------------------- square map
def square_map(res, log, data, world, out):
    w = world
    ax0, ay0 = w.axis[:2]
    pts = {}
    for s in res:
        for part in ("tagged", "untagged"):
            f = os.path.join(data, "grasp_runs", log[part][s][0] + ".json")
            blk = (json.load(open(f)).get("block") or {}) if os.path.exists(f) else {}
            if blk.get("xyz"):
                pts[s] = blk["xyz"][:2]
                break
    cats = [  # (name, test, face, edge, marker)
        ("Held in both", lambda v: v[0] and v[1], BLUE, BLUE, "o"),
        ("Tagged only", lambda v: v[0] and not v[1], ORANGE, ORANGE, "s"),
        ("Untagged only", lambda v: v[1] and not v[0], AQUA, AQUA, "D"),
        ("Missed in both", lambda v: not v[0] and not v[1], SURFACE, INK, "X"),
    ]
    fig, ax = plt.subplots(figsize=(COL, 3.0))
    # reach rings and bearing rays around the base axis: forward (bearing 0) points up
    for r in (250, 300, 350):
        th = np.radians(np.linspace(-60, 60, 200))
        ax.plot(r * np.sin(th), r * np.cos(th), color=GRID, lw=0.8, zorder=0)
        ax.text(r * np.sin(np.radians(-60)) - 4, r * np.cos(np.radians(-60)), f"{r} mm", fontsize=6, color=MUTED,
                ha="right", va="center")
    for b in (-45, 0, 45):
        th = math.radians(b)
        ax.plot([0, 380 * math.sin(th)], [0, 380 * math.cos(th)], color=GRID, lw=0.8, zorder=0)
        ax.text(392 * math.sin(th), 392 * math.cos(th), f"{b:+d}°" if b else "0°", fontsize=6, color=MUTED,
                ha="center", va="center")
    ax.plot([0], [0], marker="o", ms=9, color=INK2, zorder=3)
    ax.text(0, -22, "arm base", fontsize=6.5, color=INK2, ha="center", va="top")
    for name, test, face, edge, mk in cats:
        first = True
        for s, v in res.items():
            if s not in pts or not test(v):
                continue
            x, y = pts[s][0] - ax0, pts[s][1] - ay0
            r, bear = math.hypot(x, y), math.atan2(y, x)       # bearing measured from the table x axis
            px, py = r * math.sin(bear), r * math.cos(bear)
            ax.scatter([px], [py], s=34, marker=mk, facecolor=face, edgecolor=edge, linewidth=1.0, zorder=4,
                       label=name if first else None)
            first = False
            lab = s[1:].lstrip("0") + ("†" if s == "S13" else "")
            ax.annotate(lab, (px, py), xytext=LABEL_AT.get(s, (4, 3)), textcoords="offset points", fontsize=5.5,
                        color=INK2, ha="right" if LABEL_AT.get(s, (4, 3))[0] < 0 else "left")
    ax.set_aspect("equal")
    ax.set_xlim(-370, 340)
    ax.set_ylim(-40, 410)
    ax.axis("off")
    ax.legend(loc="lower left", bbox_to_anchor=(-0.02, -0.02), fontsize=6.5, handletextpad=0.3, borderaxespad=0,
              labelspacing=0.3)
    ax.text(1.0, 0.0, "Untagged as run. † held on its redo\nafter the search fix (18/20).", transform=ax.transAxes,
            fontsize=5.8, color=INK2, ha="right", va="bottom")
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    fig.savefig(os.path.join(out, "fig_square_map.png"))
    plt.close(fig)
    print("square map: " + ", ".join(f"{s} {math.hypot(pts[s][0] - ax0, pts[s][1] - ay0):.0f} mm "
                                     f"{math.degrees(math.atan2(pts[s][1] - ay0, pts[s][0] - ax0)):+.0f}"
                                     for s in sorted(pts)))


# ----------------------------------------------------------------------------------------------------- accuracy
def accuracy(bundle, out):
    from score import score
    agent = json.load(open(os.path.join(bundle, "replay_answers.json")))
    ans = os.path.join(bundle, "answers")
    rows = score(ans, agent, offset_mm=4.5)
    strict = {r["folder"] for r in score(ans, agent, offset_mm=4.5, agree=(1, 1))}
    rows = [r for r in rows if r["err_mm"] is not None]
    fig, axs = plt.subplots(1, 2, figsize=(COL, 2.1), sharey=True, gridspec_kw={"wspace": 0.12})
    ys = np.arange(len(rows))[::-1]
    seen = collections.Counter(r["spot"] for r in rows)
    nth = collections.Counter()
    labels = []
    for r in rows:
        nth[r["spot"]] += 1
        labels.append(r["spot"] + ("ab"[nth[r["spot"]] - 1] if seen[r["spot"]] > 1 else ""))
    for ax, key, bar, unit in ((axs[0], "err_mm", 15, "Position error (mm)"), (axs[1], "turn_deg", 5, "Turn error (°)")):
        vals = [r[key] for r in rows]
        top = max(bar * 1.35, max(vals) * 1.1)
        ax.axvspan(bar, top, color="#f6f5f2", zorder=0)
        ax.axvline(bar, color=INK2, lw=0.8, ls=(0, (3, 2)), zorder=1)
        ax.text(bar, len(rows) - 0.3, f" bar {bar}", fontsize=6, color=INK2, va="bottom")
        for y, v, r in zip(ys, vals, rows):
            ax.plot([0, v], [y, y], color=GRID, lw=1.0, zorder=1)
            filled = r["folder"] in strict
            ax.scatter([v], [y], s=22, facecolor=BLUE if filled else SURFACE, edgecolor=BLUE, lw=1.0, zorder=3)
        ax.set_xlim(0, top)
        ax.set_xlabel(unit)
        ax.tick_params(length=2)
    axs[0].set_yticks(ys)
    axs[0].set_yticklabels(labels, fontsize=6.5)
    axs[0].set_ylim(-0.7, len(rows) + 0.2)
    h1 = axs[1].scatter([], [], s=22, facecolor=BLUE, edgecolor=BLUE, label="truth reads agree within 1 mm / 1°")
    h2 = axs[1].scatter([], [], s=22, facecolor=SURFACE, edgecolor=BLUE, label="within 2 mm / 1.5° only")
    fig.legend(handles=[h1, h2], loc="upper center", ncol=2, fontsize=6, bbox_to_anchor=(0.55, 1.0),
               handletextpad=0.2, columnspacing=1.0)
    fig.subplots_adjust(left=0.13, right=0.98, top=0.88, bottom=0.2)
    fig.savefig(os.path.join(out, "fig_accuracy.png"))
    plt.close(fig)
    ok = sum(1 for r in rows if r["err_mm"] <= 15 and r["turn_deg"] <= 5)
    print(f"accuracy: {ok}/{len(rows)} pass; median {np.median([r['err_mm'] for r in rows]):.1f} mm; "
          f"strict {len(strict)}")


# ----------------------------------------------------------------------------------------------- agent timeline
def timeline(transcript, out):
    calls = []
    t0 = None
    for line in open(transcript, encoding="utf-8"):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        ts = d.get("timestamp") or d.get("t")          # the raw session file, or the published extract on Releases
        if not ts:
            continue
        t = dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).replace(tzinfo=None)
        t0 = t0 or t
        if "tool" in d:                                # published extract: one tool call per line
            calls.append(((t - t0).total_seconds() / 60, d["tool"], d.get("input") or {}))
            continue
        m = d.get("message") or {}
        for c in m.get("content") or [] if isinstance(m.get("content"), list) else []:
            if isinstance(c, dict) and c.get("type") == "tool_use":
                calls.append(((t - t0).total_seconds() / 60, c["name"], c.get("input") or {}))

    def changes_find_block(name, inp):
        """A write to find_block.py: the Write/Edit tools, or a patch from the shell (python replace, sed -i, redirect)."""
        if name in ("Write", "Edit"):
            return str(inp.get("file_path", "")).endswith("find_block.py")
        cmd = str(inp.get("command", "")) if name == "Bash" else ""
        return bool(re.search(r"p=['\"]untagged/find_block\.py['\"]", cmd)
                    or re.search(r"sed -i[^;|&]*untagged/find_block\.py", cmd)
                    or re.search(r">\s*untagged/find_block\.py", cmd))

    def group(name, inp):
        if changes_find_block(name, inp):
            return "change find_block"
        n = name.lower()
        if n.endswith("look"):
            return "look (arm)"
        if n.endswith("hover"):
            return "hover (arm)"
        if n.endswith("photo"):
            return "photo"
        if name == "Bash":
            return "run code (Bash)"
        if name in ("Read", "Grep", "Glob"):
            return "read"
        return None

    rows = ["look (arm)", "hover (arm)", "photo", "change find_block", "run code (Bash)", "read"]
    by = collections.defaultdict(list)
    for t, n, inp in calls:
        g = group(n, inp)
        if g:
            by[g].append(t)
    rows = [r for r in rows if by[r]]
    color = {"look (arm)": ORANGE, "hover (arm)": ORANGE, "photo": AQUA, "change find_block": AQUA}
    fig, ax = plt.subplots(figsize=(COL, 1.9))
    for i, r in enumerate(rows[::-1]):
        ax.vlines(by[r], i - 0.32, i + 0.32, color=color.get(r, BLUE), lw=0.9)
        ax.text(-1.0, i, f"{r}  ({len(by[r])})", ha="right", va="center", fontsize=6.5, color=INK)
    start = t0
    for hhmm, lab in (("19:21", "question"), ("19:38", "data request 1"), ("20:03", "data request 2")):
        h, mnt = map(int, hhmm.split(":"))
        x = (start.replace(hour=h, minute=mnt, second=0, microsecond=0) - start).total_seconds() / 60
        ax.axvline(x, color=INK2, lw=0.7, ls=(0, (3, 2)), zorder=0)
        ax.text(x, len(rows) - 0.35, lab, fontsize=6, color=INK2, ha="center", va="bottom",
                bbox=dict(fc=SURFACE, ec="none", pad=0.6))
    end = max(c[0] for c in calls)
    ax.set_xlim(0, math.ceil(end))
    ax.set_ylim(-0.6, len(rows) + 0.25)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xlabel(f"Minutes into the agent's session (started {start:%H:%M} UTC)")
    fig.subplots_adjust(left=0.30, right=0.98, top=0.9, bottom=0.24)
    fig.savefig(os.path.join(out, "fig_agent_timeline.png"))
    plt.close(fig)
    print("timeline: " + ", ".join(f"{r} {len(by[r])}" for r in rows) + f"; {end:.0f} min")


# ----------------------------------------------------------------------------------------------------- pipeline
def pipeline(out):
    fig, ax = plt.subplots(figsize=(FULL, 1.31))
    ax.set_xlim(-0.8, 100.8)
    ax.set_ylim(0, 18.05)
    ax.axis("off")

    def node(x, y, w, h, title, sub="", color=BLUE, fill="#f3f7fd"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.25,rounding_size=0.8", fc=fill, ec=color,
                                    lw=1.0))
        ax.text(x + w / 2, y + h - 0.15, title, ha="center", va="top", fontsize=8.2, color=INK, weight="bold")
        if sub:
            ax.text(x + w / 2, y + h - 2.05, sub, ha="center", va="top", fontsize=6.9, color=INK2, linespacing=1.25)

    def arrow(x0, y0, x1, y1, txt="", dy=1.0, two=False):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="<|-|>" if two else "-|>", mutation_scale=7,
                                     color=INK2, lw=0.9, shrinkA=0, shrinkB=0))
        if txt:
            ax.text((x0 + x1) / 2, (y0 + y1) / 2 + dy, txt, ha="center", va="bottom", fontsize=5.8, color=INK2)

    # band labels
    ax.text(0, 17.95, "1  Development: one sandboxed Claude Code session (about 1 h)", fontsize=7.5, color=INK,
            va="top", style="italic")
    ax.text(20, 7.95, "2  Trials: the agent is gone; its frozen code replaces the tagged block locator", fontsize=7.5,
            color=INK, va="top", style="italic")
    # row 1
    node(0, 8.55, 22, 7.3, "Sandboxed agent", "Claude Opus 5.5\nbrief: goal + interface contract\nno method hints",
         ORANGE, "#fdf1ec")
    node(28, 8.55, 20, 7.3, "MCP tools", "photo(cam)\nlook(base_angle)\nhover(x, y)")
    node(54, 8.55, 21, 7.3, "Lab mode on the Pi", "10 min motion, then 4 min rest\narm stays 66 mm above table\nshoulder temperature limit")
    node(81, 8.55, 19, 7.3, "Arm + 3 cameras", "photos + pose saved\nworld model (read-only)", INK2, "#f4f4f2")
    arrow(22.3, 12.2, 27.7, 12.2, two=True)
    arrow(48.3, 12.2, 53.7, 12.2)
    arrow(75.3, 12.2, 80.7, 12.2)
    # row 2
    node(0, 0.35, 17, 5.5, "find_block.py", "untagged block locator\nuses only time, numpy, cv2", ORANGE, "#fdf1ec")
    node(22, 0.35, 17, 5.5, "--locator untagged", "swaps find_block in for\nthe tagged block locator")
    node(44, 0.35, 34, 5.5, "Grasp program (unchanged safety checks)",
         "search  →  confirm block + plan  →  grab\n(tagged run: AprilTag; untagged run: find_block)")
    node(83, 0.35, 17, 5.5, "Squeeze check", "+ we watched the lift\n20 squares × 2 runs", INK2, "#f4f4f2")
    arrow(8.5, 8.25, 8.5, 6.15)
    ax.text(9.3, 7.2, "frozen", fontsize=5.8, color=INK2, va="center")
    arrow(17.3, 3.1, 21.7, 3.1)
    arrow(39.3, 3.1, 43.7, 3.1)
    arrow(78.3, 3.1, 82.7, 3.1)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.98, bottom=0.02)
    fig.savefig(os.path.join(out, "fig_pipeline.png"))
    plt.close(fig)
    print("pipeline drawn")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="the Pi data copy (has grasp_runs/)")
    ap.add_argument("--bundle", required=True, help="the replay bundle (answers/, world.json, replay_answers.json)")
    ap.add_argument("--transcript", help="the agent session's .jsonl (raw, or study1_find_block_agent.jsonl from "
                                         "untagged_agent_transcripts.zip); without it the timeline is skipped")
    ap.add_argument("--out", default=FIG)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    from armlab.world import World
    log = pick_log(os.path.join(HERE, "..", "..", "study1_find_block", "trials", "pick_log.md"))
    res = outcomes(log)
    table(res, RES if a.out == FIG else a.out)
    square_map(res, log, a.data, World(os.path.join(a.bundle, "world.json")), a.out)
    accuracy(a.bundle, a.out)
    if a.transcript:
        timeline(a.transcript, a.out)
    else:
        print("timeline skipped (no --transcript)")
    pipeline(a.out)


if __name__ == "__main__":
    main()
