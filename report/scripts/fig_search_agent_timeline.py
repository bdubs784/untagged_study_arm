#!/usr/bin/env python3
"""
The search agent's session as a timeline (same style as make_figures.py's fig_agent_timeline): one row per kind of
tool call, a tick per call, dashed lines at its commits and at the arm's forced rest.

    python report/scripts/fig_search_agent_timeline.py --transcript <session .jsonl>
writes fig_search_agent_timeline.png
"""
import argparse
import collections
import datetime as dt
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(HERE, "..", "figures")          # figures land here; text results in RES
RES = os.path.join(HERE, "..", "results")
sys.path.insert(0, HERE)
from make_figures import plt, BLUE, ORANGE, AQUA, INK, INK2, SURFACE, COL  # noqa: E402


def group(name, inp):
    if name in ("Write", "Edit") and str(inp.get("file_path", "")).endswith("search_strategy.py"):
        return "change strategy"
    n = name.lower()
    if n.endswith("run_search"):
        return {"mine": "search: mine"}.get(inp.get("strategy"), "search: original/patch")
    if n.endswith("relocate"):
        return "relocate (arm)"
    if n.endswith("look") or n.endswith("hover"):
        return "look / hover (arm)"
    if n.endswith("photo"):
        return "photo"
    if name == "Bash":
        return "run code (Bash)"
    if name in ("Read", "Grep", "Glob"):
        return "read"
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--transcript", required=True)
    ap.add_argument("--out", default=FIG)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    calls, commits, rests, t0 = [], [], [], None
    results = {}
    lines = [json.loads(x) for x in open(a.transcript, encoding="utf-8") if x.strip()]
    for d in lines:
        m = d.get("message") or {}
        if d.get("type") == "user" and isinstance(m.get("content"), list):
            for c in m["content"]:
                if isinstance(c, dict) and c.get("type") == "tool_result":
                    results[c.get("tool_use_id")] = json.dumps(c.get("content"))
    for d in lines:
        ts = d.get("timestamp")
        if not ts:
            continue
        t = dt.datetime.fromisoformat(ts.replace("Z", "+00:00"))
        t0 = t0 or t
        x = (t - t0).total_seconds() / 60
        m = d.get("message") or {}
        for c in m.get("content") or [] if isinstance(m.get("content"), list) else []:
            if isinstance(c, dict) and c.get("type") == "tool_use":
                inp = c.get("input") or {}
                calls.append((x, c["name"], inp))
                if c["name"] == "Bash" and "git commit" in str(inp.get("command", "")):
                    commits.append(x)
                if "resting:" in results.get(c.get("id"), ""):
                    rests.append(x)
    rows = ["search: original/patch", "search: mine", "relocate (arm)", "look / hover (arm)", "photo",
            "change strategy", "run code (Bash)", "read"]
    by = collections.defaultdict(list)
    for x, n, inp in calls:
        g = group(n, inp)
        if g:
            by[g].append(x)
    rows = [r for r in rows if by[r]]
    color = {"search: original/patch": ORANGE, "search: mine": ORANGE, "relocate (arm)": ORANGE,
             "look / hover (arm)": ORANGE, "photo": AQUA, "change strategy": AQUA}
    fig, ax = plt.subplots(figsize=(COL, 2.1))
    for i, r in enumerate(rows[::-1]):
        ax.vlines(by[r], i - 0.32, i + 0.32, color=color.get(r, BLUE), lw=0.9)
        ax.text(-1.0, i, f"{r}  ({len(by[r])})", ha="right", va="center", fontsize=6.5, color=INK)
    for x in commits:
        ax.axvline(x, color=INK2, lw=0.6, ls=(0, (3, 2)), zorder=0)
    if rests:
        ax.axvspan(min(rests), max(rests), color="#e4e3de", zorder=-1, lw=0)
        ax.text((min(rests) + max(rests)) / 2, len(rows) - 0.35, "arm resting", fontsize=6, color=INK2,
                ha="center", va="bottom", bbox=dict(fc=SURFACE, ec="none", pad=0.6))
    end = max(c[0] for c in calls)
    ax.set_xlim(0, math.ceil(end))
    ax.set_ylim(-0.6, len(rows) + 0.25)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("Minutes into the session (dashed: its commits)")
    fig.subplots_adjust(left=0.36, right=0.98, top=0.9, bottom=0.22)
    fig.savefig(os.path.join(a.out, "fig_search_agent_timeline.png"))
    plt.close(fig)
    print("timeline: " + ", ".join(f"{r} {len(by[r])}" for r in rows) + f"; {end:.0f} min; {len(commits)} commits")


if __name__ == "__main__":
    main()
