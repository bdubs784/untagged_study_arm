#!/usr/bin/env python3
"""
Depth from data we already have: the 40 counted picks' run files (study1_find_block/trials/pick_log.md says which) and the agent's
session transcript. Numbers only; writes report/results/analysis.md and report/figures/fig_pick_times.png.

    python report/scripts/analyze_picks.py --data <pi_data_nov16> --transcript <agent .jsonl>

Per pick (from the run file's outcome): total time and each phase, whether the block was seen from home or needed the
search, how far the close look moved the block from the first estimate (close_look_moved_mm: the hand camera's view
against the far estimate, so a field measure of the first look's accuracy), where it was set down vs where it was
picked up, and for untagged picks every find_block call and its time on the Pi. From the transcript: tokens used.
"""
import argparse
import json
import os
import statistics as st
import sys

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "..", "figures")          # figures land here; text results in RES
RES = os.path.join(HERE, "..", "results")
sys.path.insert(0, HERE)
from make_figures import INK, COL, pick_log  # noqa: E402

PHASES = [("search", "search"), ("looks", "far looks"), ("to hover", "to hover"), ("close look", "close look"),
          ("in", "in + close + lift"), ("home", "set down + home")]


def load(data, run):
    f = os.path.join(data, "grasp_runs", run + ".json")
    return json.load(open(f)) if os.path.exists(f) else None


def fmt(v, nd=1):
    return "-" if v is None else f"{v:.{nd}f}"


def med(xs):
    xs = [x for x in xs if x is not None]
    return st.median(xs) if xs else None


def summary(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return "-"
    return f"median {st.median(xs):.1f}, range {min(xs):.1f}-{max(xs):.1f} (n={len(xs)})"


def phase_times(o):
    t = dict(o.get("times_s") or [])
    get = lambda *ks: sum(t.get(k, 0.0) for k in ks)  # noqa: E731
    return {"search": get("search"), "far looks": get("looks", "turn", "plan"), "to hover": get("to hover"),
            "close look": get("close look", "re-plan"), "in + close + lift": get("in", "close", "lift", "squeeze"),
            "set down + home": get("carry plan", "carry", "down", "let go", "check", "home", "home check")}


def picks(data, log):
    rows = {"tagged": [], "untagged": []}
    for part in rows:
        for spot, (run, held) in sorted(log[part].items()):
            d = load(data, run)
            if d is None:
                continue
            o = d.get("outcome") or {}
            t = dict(o.get("times_s") or [])
            calls = o.get("agent_calls") or []
            rows[part].append({
                "spot": spot, "run": run, "held": held, "total": o.get("total_s"),
                "search": t.get("search", 0.0), "needed_search": t.get("search", 0.0) > 0.5,
                "close_moved": o.get("close_look_moved_mm"), "placed_off": o.get("placed_off_mm"),
                "phases": phase_times(o), "calls": [c.get("s") for c in calls if c.get("s") is not None],
                "result": (o.get("result") or "").split(" (")[0] or ("refused before the hover" if not d.get("planned", True) else "-"),
            })
    return rows


PRICE = {"input": 4.0, "output": 20.0, "cache_read": 0.20, "write_5m": 5.0, "write_1h": 8.0}   # $/M tokens, Opus 5.5


def cost(tk, write_price):
    return (tk["input"] * PRICE["input"] + tk["output"] * PRICE["output"] + tk["cache_read"] * PRICE["cache_read"]
            + tk["cache_write"] * write_price) / 1e6


def tokens(transcript):
    tot = {"input": 0, "output": 0, "cache_write": 0, "cache_read": 0}
    seen = set()
    for line in open(transcript, encoding="utf-8"):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        m = d.get("message") or {}
        u = m.get("usage")
        mid = m.get("id")
        if not u or mid in seen:                 # one API reply can be logged over several lines
            continue
        seen.add(mid)
        tot["input"] += u.get("input_tokens", 0)
        tot["output"] += u.get("output_tokens", 0)
        tot["cache_write"] += u.get("cache_creation_input_tokens", 0)
        tot["cache_read"] += u.get("cache_read_input_tokens", 0)
    tot["replies"] = len(seen)
    return tot


def times_fig(rows, out):
    fig, ax = plt.subplots(figsize=(COL, 1.55))
    names = [p for _, p in PHASES]
    shades = ["#2a78d6", "#5598e7", "#86b6ef", "#eb6834", "#f29a74", "#c3c2b7"]
    for y, (part, label) in enumerate((("untagged", "Untagged (agent)"), ("tagged", "Tagged"))):
        held = [r for r in rows[part] if r["held"]]
        left = 0.0
        for name, col in zip(names, shades):
            v = med([r["phases"][name] for r in held]) or 0.0
            ax.barh(y, v, left=left, color=col, height=0.55, edgecolor="white", linewidth=1.0,
                    label=name if y == 0 else None)
            left += v
        ax.text(left + 1, y, f"{left:.0f} s", va="center", fontsize=6.5, color=INK)
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["Untagged (agent)", "Tagged"], fontsize=7)
    ax.set_xlabel("Seconds per held pick: median of each phase, stacked")
    ax.tick_params(length=2)
    ax.legend(ncol=3, fontsize=5.8, loc="upper center", bbox_to_anchor=(0.5, 1.55), handlelength=1, columnspacing=0.8)
    ax.set_xlim(0, max(ax.get_xlim()[1], 10) * 1.08)
    fig.subplots_adjust(left=0.27, right=0.97, top=0.70, bottom=0.27)
    fig.savefig(os.path.join(out, "fig_pick_times.png"), dpi=300)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--transcript", required=True)
    ap.add_argument("--out", default=FIG)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    log = pick_log(os.path.join(HERE, "..", "..", "study1_find_block", "trials", "pick_log.md"))
    rows = picks(a.data, log)
    L = ["# Pick analysis (generated by analyze_picks.py from the run files; numbers only)", ""]

    L += ["## Time per pick (seconds)", "", "| | Tagged | Untagged |", "| --- | --- | --- |"]
    for name, f in (("Whole pick, held picks", lambda r: r["total"] if r["held"] else None),
                    ("Search (when needed)", lambda r: r["search"] if r["needed_search"] else None)):
        L.append(f"| {name} | {summary([f(r) for r in rows['tagged']])} | {summary([f(r) for r in rows['untagged']])} |")
    for _, p in PHASES:
        L.append(f"| {p} (held picks) | {fmt(med([r['phases'][p] for r in rows['tagged'] if r['held']]))} | "
                 f"{fmt(med([r['phases'][p] for r in rows['untagged'] if r['held']]))} |")
    L.append("")

    for part in ("tagged", "untagged"):
        n = len(rows[part])
        home = sum(1 for r in rows[part] if not r["needed_search"])
        L.append(f"- {part}: found from home on {home} of {n} picks; the rest needed the search.")
    calls = [c for r in rows["untagged"] for c in r["calls"]]
    per = [len(r["calls"]) for r in rows["untagged"]]
    L += [f"- find_block on the Pi: {len(calls)} calls over the untagged picks ({min(per)}-{max(per)} per pick), "
          f"median {st.median(calls):.2f} s, 90th percentile {np.percentile(calls, 90):.2f} s, max {max(calls):.2f} s.", ""]

    L += ["## How good was the first look? (the close look's correction, mm)", "",
          "The hand camera's close look at the hover re-measures the block; this is how far that moved it from the "
          "far estimate the arm planned with.", "",
          f"- Tagged: {summary([r['close_moved'] for r in rows['tagged']])}",
          f"- Untagged: {summary([r['close_moved'] for r in rows['untagged']])}",
          "- Caveat: each run's close look uses its own locator (tag vs find_block), so this is self-consistency, not "
          "accuracy against truth. And the tagged runs had the lid on: its tag sits ~4 mm above the 50.8 mm the grasp "
          "program assumes for the tag (cube.locate holds the tag near that height), which can shift the far estimate "
          "sideways along the camera's line of sight. Part of the tagged 9.5 mm may be that, not the tag being worse.", ""]

    L += ["## Set-down (mm between where the block was picked up and where it was put back)", "",
          f"- Tagged: {summary([r['placed_off'] for r in rows['tagged'] if r['held']])}",
          f"- Untagged: {summary([r['placed_off'] for r in rows['untagged'] if r['held']])}", ""]

    L += ["## Every pick", "", "| Spot | Tagged: held / s / search s / close-look mm | Untagged: held / s / search s / "
          "close-look mm / find_block calls |", "| --- | --- | --- |"]
    by = {p: {r["spot"]: r for r in rows[p]} for p in rows}
    for s in sorted(by["tagged"]):
        t, u = by["tagged"][s], by["untagged"].get(s)
        tt = f"{'yes' if t['held'] else 'no'} / {fmt(t['total'], 0)} / {fmt(t['search'], 0)} / {fmt(t['close_moved'])}"
        ut = "-" if u is None else (f"{'yes' if u['held'] else 'no'} / {fmt(u['total'], 0)} / {fmt(u['search'], 0)} / "
                                    f"{fmt(u['close_moved'])} / {len(u['calls'])}")
        L.append(f"| {s} | {tt} | {ut} |")
    L.append("")

    tk = tokens(a.transcript)
    L += ["## The agent's session: tokens (from the transcript's usage records)", "",
          f"- {tk['replies']} model replies; input {tk['input']:,}, output {tk['output']:,}, cache writes "
          f"{tk['cache_write']:,}, cache reads {tk['cache_read']:,} tokens.",
          f"- At Claude Opus 5.5 API prices (${PRICE['input']}/{PRICE['output']} per M input/output, cache reads "
          f"${PRICE['cache_read']}, cache writes ${PRICE['write_5m']} (5 min) to ${PRICE['write_1h']} (1 h) per M), that is "
          f"about ${cost(tk, PRICE['write_5m']):.2f}-{cost(tk, PRICE['write_1h']):.2f} API-equivalent. Most of it is "
          f"cache reads: the whole conversation is re-read on every one of its replies.", ""]

    times_fig(rows, a.out)
    open(os.path.join(RES if a.out == FIG else a.out, "analysis.md"), "w", encoding="utf-8").write("\n".join(L))
    print("\n".join(L))


if __name__ == "__main__":
    main()
