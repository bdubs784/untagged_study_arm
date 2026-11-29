#!/usr/bin/env python3
"""
Recomputes the numbers the paper quotes from the raw files and prints OK or MISMATCH next to each one.

    python report/scripts/verify_numbers.py

The numbers and where each comes from are in logs/report_material.md; what cannot be checked yet, and why, is in
report/scripts/VERIFY_NUMBERS_GAPS.md. Every line is one of:

    OK                    the data gives the value the paper quotes (compared at the precision the paper uses)
    MISMATCH              the data gives a different value: a typo or a stale number
    SKIPPED (no data)     the data is not here (or the number cannot be recomputed from it); the reason follows
    ERROR                 the data is here but reading it failed (a bug or an unexpected file)

The exit code is 1 if any line is MISMATCH or ERROR, else 0. SKIPPED lines do not fail it.

Folders (each defaults to a sibling of the repo folder, "keep it outside the repo"; pass the path if yours is elsewhere):
    --data         untagged_study_data/   search_final_nov17/, search_baseline_nov17/, pi_data_nov16/grasp_runs/,
                                          search_agent_frozen/, search_agent_session_nov17/
    --replay       untagged_replay_bundle/   pi_answers.json (or replay_answers.json), answers/manifest.json
    --transcripts  untagged_agent_transcripts/   study2_search_agent.jsonl
    --spots        study2_search/eval/search_spots.json (in the repo)
    --predictions  search_predict.py's file with the agent's simulator predictions (optional; without it the
                   simulator lines are skipped)
The pick outcomes come from study1_find_block/trials/pick_log.md, as in make_figures.py.
"""
import argparse
import contextlib
import io
import json
import os
import re
import sys
from decimal import ROUND_HALF_UP, Decimal

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "study1_find_block", "scoring"))
from make_figures import mcnemar_exact, outcomes, pick_log  # noqa: E402
from search_analysis import STRATS, load, sign_test  # noqa: E402

CORNER = (-37.5, -18.5)        # "the blind corner (bearing -37 to -19 deg)", as rounded in the paper
NEAR_MM = 25.0                 # "within 25 mm of a practice spot"
DROP_MM = 30.0                 # the leakage check drops every test spot within 30 mm of a practice spot


class Missing(Exception):
    """A folder or file this group needs is not there."""


class Skip:
    """A value that cannot be recomputed from the data at hand; reason says why."""

    def __init__(self, reason):
        self.reason = reason


# ------------------------------------------------------------------------------------------------ helpers
def need(path):
    if not path or not os.path.exists(path):
        raise Missing(f"not found: {path}")
    return path


def read_jsonl(path):
    out = []
    for line in open(need(path), encoding="utf-8"):
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def decimals(text):
    return len(text.split(".")[1]) if "." in text else 0


def compare(paper, got, tol=None):
    """(ok, text of the data's value). A paper value that is a number is compared at the paper's own precision
    (19.9 means one decimal), or within tol when the paper says "about"; anything else is compared as text."""
    if re.fullmatch(r"-?\d+(\.\d+)?", paper):
        d = decimals(paper)
        g = Decimal(repr(float(got)))
        q = g.quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP)
        if tol is not None:
            return abs(float(got) - float(paper)) <= tol, f"{float(got):.2f}"
        return q == Decimal(paper), str(q)
    return str(got) == paper, str(got)


class Ctx:
    def __init__(self, a):
        self.a = a
        self._cache = {}

    def data(self, *parts):
        return os.path.join(self.a.data, *parts)

    def cached(self, key, fn):
        if key not in self._cache:
            self._cache[key] = fn()
        return self._cache[key]

    def spots(self):
        return self.cached("spots", lambda: {s["spot"]: s for s in json.load(open(need(self.a.spots)))["spots"]})

    def raw_rows(self, folder):
        """{spot: {strategy: row}} of the rows that ran (rc 0), the later row winning a repeat."""
        def read():
            out = {}
            for r in read_jsonl(self.data(folder, "results.jsonl")):
                if r.get("what") in STRATS and r.get("rc", 0) == 0:
                    out.setdefault(r["spot"], {})[r["what"]] = r
            return out
        return self.cached("raw:" + folder, read)

    def search(self, folder, predictions=None):
        need(self.data(folder, "results.jsonl"))
        need(self.a.spots)
        with contextlib.redirect_stdout(io.StringIO()):
            return load(self.data(folder, "results.jsonl"), self.a.spots, predictions)

    def transcript(self):
        return self.cached("transcript", lambda: read_jsonl(os.path.join(self.a.transcripts, "study2_search_agent.jsonl")))


# ---------------------------------------------------------------------------------------- the groups
# Each group: (title, [(key, label, paper value, tol or None)], compute(ctx) -> {key: value or Skip})
def baseline(c):
    table, sp, done, strats = c.search("search_baseline_nov17")
    n = len(done)
    ok = {st: [s for s in done if table[s][st]["ok"]] for st in strats}
    po = [s for s in done if table[s]["patch"]["ok"] and not table[s]["original"]["ok"]]
    op = [s for s in done if table[s]["original"]["ok"] and not table[s]["patch"]["ok"]]
    failed = sum(1 for r in read_jsonl(c.data("search_baseline_nov17", "results.jsonl"))
                 if r.get("what") in STRATS and r.get("rc", 0) != 0)
    return {"orig": f"{len(ok['original'])}/{n}", "patch": f"{len(ok['patch'])}/{n}",
            "p": mcnemar_exact(len(po), len(op)),
            "miss": ",".join(sorted(s for s in done if not table[s]["original"]["ok"])),
            "glitch": failed}


def final(c):
    table, sp, done, strats = c.search("search_final_nov17")
    raw = c.raw_rows("search_final_nov17")
    n = len(done)
    k = {st: sum(table[s][st]["ok"] for s in done) for st in STRATS}

    def mc(a, b):
        return mcnemar_exact(sum(table[s][a]["ok"] and not table[s][b]["ok"] for s in done),
                             sum(table[s][b]["ok"] and not table[s][a]["ok"] for s in done))
    need_search = [s for s in done if not raw[s]["original"].get("from_home")]
    mean = lambda st, ss: float(np.mean([table[s][st]["s"] for s in ss]))  # noqa: E731
    d = [table[s]["agent"]["s"] - table[s]["patch"]["s"] for s in done]
    found = [s for s in need_search if table[s]["original"]["ok"]]
    missed = [s for s in need_search if not table[s]["original"]["ok"]]
    out = {
        "orig": f"{k['original']}/{n}", "patch": f"{k['patch']}/{n}", "agent": f"{k['agent']}/{n}",
        "wrong": sum(table[s][st]["wrong"] for s in done for st in STRATS),
        "p_patch": mc("patch", "original"), "p_agent": mc("agent", "original"), "p_ap": mc("agent", "patch"),
        "n_need": len(need_search),
        "t_agent": mean("agent", need_search), "t_patch": mean("patch", need_search),
        "diff": mean("agent", need_search) - mean("patch", need_search),
        "pct": 100 * (mean("agent", need_search) / mean("patch", need_search) - 1),
        "all_patch": mean("patch", done), "all_agent": mean("agent", done),
        "faster": f"{sum(x < 0 for x in d)} of {len(d)}", "sign_p": sign_test(d),
        "fast2": sum(x < -2 for x in d), "slow2": sum(x > 2 for x in d),
        "t_orig21": mean("original", need_search), "n_found": len(found),
        "t14_o": mean("original", found), "t14_p": mean("patch", found), "t14_a": mean("agent", found),
        "miss_s": float(np.mean([table[s]["original"]["s"] for s in missed])) if missed else Skip("no misses"),
        "miss_looks": ",".join(sorted({str(table[s]["original"]["looks"]) for s in missed})),
    }
    try:
        from scipy.stats import wilcoxon
        out["wilcoxon"] = float(wilcoxon([table[s]["patch"]["s"] for s in done],
                                         [table[s]["agent"]["s"] for s in done]).pvalue)
    except ImportError:
        out["wilcoxon"] = Skip("scipy is not installed")
    rows = [json.loads(l) for l in open(c.data("search_final_nov17", "results.jsonl")) if l.strip()]
    out["skipped"] = len({r["spot"] for r in rows if r.get("what") == "place" and r.get("skipped")})
    # the blind corner
    spots = c.spots()
    corner = [s for s in done if CORNER[0] <= spots[s]["bearing_deg"] <= CORNER[1]]
    out["corner_n"] = len(corner)
    out["corner_miss"] = f"{sum(not table[s]['original']['ok'] for s in corner)} of {len(corner)}"
    for st in ("patch", "agent"):
        t = [table[s][st]["s"] for s in corner]
        out[f"corner_{st}"] = f"{round(min(t))}-{round(max(t))}"
    out["corner_looks"] = float(np.median([table[s]["agent"]["looks"] for s in corner])
                                / np.median([table[s]["patch"]["looks"] for s in corner]))
    out["blind"] = sum(bool(spots[s]["original_blind_predicted"]) for s in done)
    return out


def leakage2(c):
    spots = c.spots()
    table, sp, done, strats = c.search("search_final_nov17")
    practice = [(p[1], p[2]) for p in json.load(open(need(c.data("search_agent_frozen", "untagged", "block_at.json"))))]
    dist = {s: min(float(np.hypot(spots[s]["x"] - px, spots[s]["y"] - py)) for px, py in practice) for s in done}
    near = sorted((s for s in done if dist[s] < NEAR_MM), key=lambda s: dist[s])
    corner = [s for s in done if CORNER[0] <= spots[s]["bearing_deg"] <= CORNER[1]]
    gain = lambda ss: float(np.mean([table[s]["patch"]["s"] - table[s]["agent"]["s"] for s in ss]))  # noqa: E731
    keep = [s for s in done if dist[s] >= DROP_MM]
    d = [table[s]["patch"]["s"] - table[s]["agent"]["s"] for s in keep]
    out = {"n_practice": len(practice), "near": ",".join(sorted(near)),
           "near_n": len(near), "near_corner": sum(s in corner for s in near),
           "nearest_blind": min(dist[s] for s in done if spots[s]["original_blind_predicted"]),
           "gain_all": gain(done), "gain_keep": gain(keep), "n_keep": len(keep),
           "keep_fast": f"{sum(x > 2 for x in d)} of {len(keep)}", "keep_slow": sum(x < -2 for x in d)}
    for s in ("T17", "T13", "T02"):
        out["d_" + s] = dist[s]
    return out


def simulator(c):
    pred = c.a.predictions
    table, sp, done, strats = c.search("search_final_nov17", pred if pred and os.path.exists(pred) else None)
    pairs = [(s, st) for s in done for st in STRATS if sp[s].get("predicted", {}).get(st)]
    have = {st for _, st in pairs}
    if have != set(STRATS):
        right = sum(sp[s]["predicted"][st]["found"] == table[s][st]["ok"] for s, st in pairs)
        why = (f"needs the agent's simulator predictions (--predictions, search_predict.py's output); the spots "
               f"file only has original and patch, which agree on {right} of {len(pairs)} searches")
        return {k: Skip(why) for k in ("agree", "gap", "rank")}
    right = sum(sp[s]["predicted"][st]["found"] == table[s][st]["ok"] for s, st in pairs)
    both = [(s, st) for s, st in pairs if sp[s]["predicted"][st]["found"] and table[s][st]["ok"]]
    gap = float(np.mean([table[s][st]["s"] - sp[s]["predicted"][st]["s"] for s, st in both]))
    out = {"agree": f"{right} of {len(pairs)}", "gap": gap}
    try:
        from scipy.stats import spearmanr
        out["rank"] = float(spearmanr([sp[s]["predicted"][st]["s"] for s, st in both],
                                      [table[s][st]["s"] for s, st in both]).correlation)
    except ImportError:
        out["rank"] = Skip("scipy is not installed")
    return out


def session(c):
    T = c.transcript()
    tools = [d for d in T if "tool" in d]
    name = lambda d: d["tool"].replace("mcp__arm__", "")  # noqa: E731
    count = lambda *ns: sum(name(d) in ns for d in tools)  # noqa: E731
    times = [d["t"] for d in T if d.get("t")]
    from datetime import datetime
    span = (datetime.fromisoformat(max(times)) - datetime.fromisoformat(min(times))).total_seconds() / 60
    bash = [str((d.get("input") or {}).get("command", "")) for d in tools if d["tool"] == "Bash"]
    strat = [str((d.get("input") or {}).get("strategy", "")) for d in tools if name(d) == "run_search"]
    photos = len([f for f in os.listdir(need(c.data("search_agent_session_nov17", "agent_repo", "data")))
                  if f.endswith(".jpg")])
    return {"calls": len(tools), "look": count("look"), "search": count("run_search"), "relocate": count("relocate"),
            "bash": count("Bash"), "read": count("Read"), "write": count("Write", "Edit"), "min": span,
            "own": sum(s.startswith("mine") for s in strat),
            "old": sum(s in ("patch", "original") for s in strat),
            "msgs": sum(1 for d in T if d.get("role") == "user" and "text" in d),
            "commits": sum(len(re.findall(r"git\s+commit", b)) for b in bash), "photos": photos,
            "tokens": Skip("the published transcript leaves out session metadata, so token counts are not in it"),
            "model": Skip("the published transcript leaves out session metadata, so the model is not in it")}


def agent_work(c):
    from PIL import Image
    base = c.data("search_agent_frozen", "untagged")
    mask = np.asarray(Image.open(need(os.path.join(base, "masks", "webcam.png"))))
    looks = json.load(open(need(os.path.join(c.data("search_agent_session_nov17", "agent_repo", "untagged"),
                                             "looks.json"))))
    notes = open(need(os.path.join(base, "NOTES.md")), encoding="utf-8").read()
    seq = re.search(r"Sequence from 0:\s*([^\n]*\n?[^\n]*?)\s*\(", notes.replace("\n60,", " 60,"))
    first = [x.strip() for x in re.split(r",", seq.group(1))][:8] if seq else []
    commit = open(need(os.path.join(c.data("search_agent_frozen"), "COMMIT"))).read().strip()
    torre = [r for r in looks if r["cam"] == "torre"]
    web = [r for r in looks if r["cam"] == "webcam"]
    n_spots = len({json.dumps(r["block"]) for r in web})
    return {"mask": 100 * float((mask > 0).mean()), "torre_hits": sum(bool(r["hit"]) for r in torre),
            "order": ", ".join(first), "commit": commit[:7],
            "torre_n": Skip(f"looks.json has {len(torre)} tower looks at {len({json.dumps(r['block']) for r in torre})} "
                            f"spots, 0 hits; the '32 looks' is NOTES.md's own count and is not derivable from it"),
            "web_n": Skip(f"looks.json has {len(web)} webcam looks at {n_spots} spots; the '49 looks at 6 spots' "
                          f"is NOTES.md's own count and is not derivable from it")}


def picks(c):
    log = pick_log(need(os.path.join(REPO, "study1_find_block", "trials", "pick_log.md")))
    res = outcomes(log)
    n = len(res)
    out = {"tag": f"{sum(v[0] for v in res.values())}/{n}", "unt": f"{sum(v[1] for v in res.values())}/{n}",
           "fix": f"{sum(v[2] for v in res.values())}/{n}"}
    runs = c.data("pi_data_nov16", "grasp_runs")
    if not os.path.isdir(runs):
        why = Skip(f"the run files are not here ({runs})")
        return dict(out, tag_files=why, fix_files=why)

    def held(part):
        k = 0
        for s in sorted(log[part]):
            f = os.path.join(runs, log[part][s][0] + ".json")
            if os.path.exists(f):
                k += (json.load(open(f)).get("outcome") or {}).get("squeeze_raw") == "held"
        return f"{k}/{n}"
    return dict(out, tag_files=held("tagged"), fix_files=held("untagged"))


def accuracy(c):
    base = need(c.a.replay)
    f = next((os.path.join(base, n) for n in ("replay_answers.json", "pi_answers.json")
              if os.path.exists(os.path.join(base, n))), None)
    if not f:
        raise Missing(f"no replay_answers.json or pi_answers.json in {base}")
    from score import score
    with contextlib.redirect_stdout(io.StringIO()):
        rows = score(need(os.path.join(base, "answers")), json.load(open(f)), offset_mm=4.5)
    rows = [r for r in rows if r["err_mm"] is not None]
    return {"median": float(np.median([r["err_mm"] for r in rows])),
            "pass": f"{sum(r['pass'] for r in rows)} of {len(rows)}",
            "n": (len(rows), f"{len({r['spot'] for r in rows})} distinct spots; the same spot can have more than one answer")}


NOT_HERE = [   # numbers whose data is not in any bundle we have; the reason goes to the gaps file
    ("Blind map: visibility rule agrees with real search looks", "39/40",
     "needs the 40 real search looks with arm pose and line of sight (the blind-map data), which is not in the bundle"),
    ("Blind map: the same with the arm ignored", "32/40", "same data as the line above"),
    ("Why the original missed: line of sight from base +70/+76 passed the arm at (mm)", "8-25",
     "needs the world model and the study 1 search runs for S12/S13, not in the bundle"),
    ("Why the original missed: redo line of sight was clear by (mm)", "41-54", "same data as the line above"),
    ("Blind map predictions on the arm: S12 patch found at base +57 in 9 stops, 38 s", "9 stops, 38 s",
     "needs the Nov 16 study 1 search runs (search_runs/), not in the bundle"),
    ("Replay filmed: patch looks / s", "9 / 49.7", "the film (docs/media/search_race_replay.webp) has no data file"),
    ("Replay filmed: agent looks / s", "3 / 31.8", "same as the line above"),
    ("Agent learnt a visibility rule from webcam looks that never predicted a find that did not happen", "3 cautious misses",
     "needs running the agent's sim.webcam_ok on looks.json; not attempted"),
    ("Agent's relocate landed off target by (mm)", "20-70", "the 12 relocate files in the bundle are not the 13 calls; not attempted"),
    ("Study 1 leakage: median distance from a test spot to a practice position (mm)", "57",
     "the practice positions come from running the frozen find_block on the agent's photos, which the transcript omits"),
    ("Study 1 leakage: closest test spot to a practice position (mm)", "32", "same as the line above"),
    ("Pick trials: distinct positions over the 20 picks", "19",
     "needs the square positions as laid out, not the block as found; the run files give 18 within 20 mm"),
    ("Fig. 2: both lid-on reads of F01 apart (mm)", "0.31", "spot F01 is not in the replay bundle (A01-A12 only)"),
    ("Fig. 2: agent's find_block vs the tag on F01 (mm)", "3.5", "same as the line above"),
    ("Fig. 2: agent's find_block vs the tag on F01 (deg)", "4.0", "same as the line above"),
]

GROUPS = [
    ("Search study: the 10-spot baseline", baseline, [
        ("orig", "original found", "6/10"), ("patch", "patch found", "10/10"),
        ("p", "McNemar p, patch vs original", "0.125"), ("miss", "original's misses", "T02,T03,T09,T10"),
        ("glitch", "baseline searches that failed to run (the ESP32 glitch)", "1")]),
    ("Search study: the 24-spot final test", final, [
        ("orig", "original found", "17/24"), ("patch", "patch found", "24/24"), ("agent", "agent found", "24/24"),
        ("wrong", "wrong blocks (all strategies)", "0"), ("skipped", "spots skipped at placement", "0"),
        ("p_patch", "McNemar p, patch vs original", "0.016"), ("p_agent", "McNemar p, agent vs original", "0.016"),
        ("p_ap", "McNemar p, agent vs patch", "1"),
        ("n_need", "spots the home look missed", "21"),
        ("t_agent", "mean s on those, agent", "19.9"), ("t_patch", "mean s on those, patch", "25.9"),
        ("diff", "difference, agent - patch (s)", "-6.0"), ("pct", "difference (%)", "-23"),
        ("all_patch", "mean s over all 24, patch (Table II)", "22.8"),
        ("all_agent", "mean s over all 24, agent (Table II)", "17.6"),
        ("faster", "spots where the agent was faster", "19 of 24"), ("sign_p", "sign test p, agent vs patch", "0.007"),
        ("fast2", "spots where the agent was faster by more than 2 s", "8"),
        ("slow2", "spots where the agent was slower by more than 2 s", "0"),
        ("wilcoxon", "Wilcoxon p over all 24", "0.0004"),
        ("t_orig21", "mean s, original on those 21 (misses at the time it gave up)", "22.0"),
        ("n_found", "of those 21, found by the original", "14"),
        ("miss_s", "original's mean s on the 7 it missed (about 37)", "37", 1.0),
        ("miss_looks", "original's looks on those misses", "7"),
        ("t14_o", "mean s on the 14 the original found, original", "14.2"),
        ("t14_p", "mean s on the 14 the original found, patch", "14.2"),
        ("t14_a", "mean s on the 14 the original found, agent", "13.7"),
        ("corner_n", "test spots in the blind corner (bearing -37 to -19)", "7"),
        ("corner_miss", "original's misses in the corner", "7 of 7"),
        ("corner_patch", "patch s in the corner", "45-55"), ("corner_agent", "agent s in the corner", "28-35"),
        ("corner_looks", "agent's looks as a share of patch's in the corner (about half)", "0.5", 0.1),
        ("blind", "test spots predicted blind for the original", "8")]),
    ("Leakage check, study 2", leakage2, [
        ("n_practice", "practice positions the agent learnt from", "5"),
        ("near", "test spots within 25 mm of a practice position", "T02,T13,T17"),
        ("d_T17", "T17's distance to a practice position (mm)", "9"),
        ("d_T13", "T13's distance (mm)", "18"), ("d_T02", "T02's distance (mm)", "22"),
        ("near_corner", "of those, in the blind corner", "0"),
        ("nearest_blind", "nearest original-blind test spot to a practice position (mm)", "26"),
        ("gain_all", "mean saving, patch - agent, all 24 (s)", "5.2"),
        ("n_keep", "test spots left after dropping those within 30 mm", "19"),
        ("gain_keep", "mean saving on those (s)", "6.5"),
        ("keep_fast", "agent faster by more than 2 s on", "7 of 19"),
        ("keep_slow", "agent slower by more than 2 s on", "0")]),
    ("Simulator vs the arm", simulator, [
        ("agree", "searches where the simulator called found / not found right", "71 of 72"),
        ("gap", "where both found it, the arm took longer by (s, about 7)", "7", 1.0),
        ("rank", "rank correlation, simulator vs arm times", "0.82", 0.01)]),
    ("The search agent's session", session, [
        ("calls", "tool calls", "170"), ("look", "looks", "50"), ("search", "searches", "24"),
        ("old", "searches with the patch or the original", "12"), ("own", "searches with its own strategy", "12"),
        ("relocate", "relocates", "13"), ("bash", "shell commands", "56"), ("read", "reads", "17"),
        ("write", "writes or edits", "9"), ("min", "minutes", "55"), ("msgs", "messages from us", "1"),
        ("commits", "commits", "7"), ("photos", "photos saved (only look saves them: 50 looks x 3 cameras)", "150"),
        ("tokens", "tokens: 78k out, 15.7M cached in, 229k cached written", "78k / 15.7M / 229k"),
        ("model", "model", "Claude Opus 5.5")]),
    ("What the agent worked out", agent_work, [
        ("commit", "frozen strategy commit", "533f090"),
        ("mask", "webcam mask covers (% of the picture)", "28"),
        ("torre_hits", "tower camera hits in its test looks", "0"),
        ("torre_n", "tower camera test looks", "32"), ("web_n", "webcam looks the rule was learnt from", "49"),
        ("order", "first looks from base 0", "-24, 23, 44, 54, 36, 19, 13, -10")]),
    ("Study 1: the 20 picks", picks, [
        ("tag", "tagged held (pick_log.md)", "17/20"), ("tag_files", "tagged held (run files' raw squeeze)", "17/20"),
        ("unt", "untagged held, as run (pick_log.md)", "17/20"),
        ("fix", "untagged held after the search fix (pick_log.md)", "18/20"),
        ("fix_files", "untagged held after the fix (run files' raw squeeze)", "18/20")]),
    ("Study 1: find_block's accuracy on the replay bundle", accuracy, [
        ("median", "median position error (mm)", "3.9"), ("pass", "answers inside the bars", "9 of 10"),
        ("n", "answers scored (README says '10 test spots')", "10")]),
]


# ------------------------------------------------------------------------------------------------- main
def report(status, label, paper, got="", note=""):
    tail = f"  paper: {paper}" + (f"   data: {got}" if got != "" else "") + (f"   ({note})" if note else "")
    print(f"  {status:<18s}{label}{tail}")


def main(argv=None):
    sib = lambda n: os.path.join(os.path.dirname(REPO), n)  # noqa: E731
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default=sib("untagged_study_data"))
    ap.add_argument("--replay", default=sib("untagged_replay_bundle"))
    ap.add_argument("--transcripts", default=sib("untagged_agent_transcripts"))
    ap.add_argument("--spots", default=os.path.join(REPO, "study2_search", "eval", "search_spots.json"))
    ap.add_argument("--predictions", default=None)
    c = Ctx(ap.parse_args(argv))
    count = {"OK": 0, "MISMATCH": 0, "SKIPPED (no data)": 0, "ERROR": 0}

    def say(status, *args, **kw):
        count[status] += 1
        report(status, *args, **kw)

    for title, fn, lines in GROUPS:
        print(f"\n{title}")
        try:
            vals = fn(c)
        except Missing as e:
            for key, label, paper, *_ in lines:
                say("SKIPPED (no data)", label, paper, note=str(e))
            continue
        except Exception as e:                      # a bug or an unexpected file: say so, do not hide it
            for key, label, paper, *_ in lines:
                say("ERROR", label, paper, note=f"{type(e).__name__}: {e}")
            continue
        for key, label, paper, *tol in lines:
            v = vals.get(key)
            if isinstance(v, Skip) or v is None:
                say("SKIPPED (no data)", label, paper, note=v.reason if isinstance(v, Skip) else "not computed")
                continue
            note = ""
            if isinstance(v, tuple):
                v, note = v
            ok, text = compare(paper, v, tol[0] if tol else None)
            say("OK" if ok else "MISMATCH", label, paper, text, note)

    print("\nNot recomputable from any data we have")
    for label, paper, why in NOT_HERE:
        say("SKIPPED (no data)", label, paper, note=why)
    print(f"\n{count['OK']} OK, {count['MISMATCH']} MISMATCH, {count['SKIPPED (no data)']} SKIPPED (no data), "
          f"{count['ERROR']} ERROR")
    return 1 if count["MISMATCH"] or count["ERROR"] else 0


if __name__ == "__main__":
    sys.exit(main())
