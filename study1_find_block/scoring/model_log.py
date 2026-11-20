#!/usr/bin/env python3
"""
Which model answered each turn of the experiment agent's sessions, for the report.

    python study1_find_block/scoring/model_log.py <session .jsonl files or a folder of them>

The transcripts are in WSL at ~/.claude/projects/-home-blaine-untagged-agent/*.jsonl (copy them out after the run).
Each assistant reply records the model that answered (message.model) and the one asked for (requestedModel); a turn
where they differ is a switch (for example a safeguards flag answered by another model). Prints the count per model
and every switch with its time.
"""
import collections
import glob
import json
import os
import sys


def turns(path):
    """(time, request id, model that answered, model requested) per assistant reply, one row per request."""
    seen = {}
    for line in open(path, encoding="utf-8"):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get("type") != "assistant":
            continue
        rid = d.get("requestId") or d.get("uuid")
        if rid in seen:
            continue
        seen[rid] = (d.get("timestamp", ""), rid, (d.get("message") or {}).get("model"), d.get("requestedModel"))
    return sorted(seen.values(), key=lambda r: r[0])


def main():
    files = []
    for p in sys.argv[1:] or ["."]:
        files += sorted(glob.glob(os.path.join(p, "*.jsonl"))) if os.path.isdir(p) else [p]
    total = collections.Counter()
    for f in files:
        rows = turns(f)
        if not rows:
            continue
        count = collections.Counter(r[2] for r in rows)
        total.update(count)
        print(f"{os.path.basename(f)}: {len(rows)} replies, " + ", ".join(f"{m} {n}" for m, n in count.most_common()))
        for t, rid, got, want in rows:
            if want and got and got != want:
                print(f"   SWITCH {t}: asked {want}, answered by {got}  ({rid})")
    print("\nall sessions: " + ", ".join(f"{m} {n}" for m, n in total.most_common()))


if __name__ == "__main__":
    main()
