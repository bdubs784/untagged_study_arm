#!/usr/bin/env python3
"""
Reproduce the go/no-go accuracy result offline, from the replay bundle (see make_bundle.py and README.md).

    python study1_find_block/replay/replay.py <bundle folder>

  1. Runs the agent's find_block on every answer spot's plain photos (study1_find_block/scoring/run_agent.py; the agent's code goes
     through the same banned-word scan the arm uses). It never sees answer.json.
  2. Scores the answers against the lid-measured truth (study1_find_block/scoring/score.py) with the measured 4.5 mm lid offset:
     once with the limits used (2 mm / 1.5 deg agreement), once with the original 1 mm / 1 deg.
  3. Compares this machine's answers with the ones find_block gave on the Pi (study1_find_block/scoring/compare_answers.py).
"""
import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCORING = os.path.join(HERE, "..", "scoring")


def run(args):
    print("\n$ " + " ".join(os.path.basename(x) if x.endswith(".py") else x for x in args), flush=True)
    return subprocess.run([sys.executable] + args).returncode


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("bundle")
    ap.add_argument("--offset-mm", type=float, default=4.5)
    a = ap.parse_args()
    b = os.path.abspath(a.bundle)
    out = os.path.join(b, "replay_answers.json")
    if run([os.path.join(SCORING, "run_agent.py"), os.path.join(b, "answers"), os.path.join(b, "agent"),
            os.path.join(b, "world.json"), "--out", out]):
        raise SystemExit("run_agent.py failed")
    run([os.path.join(SCORING, "score.py"), os.path.join(b, "answers"), out, "--offset-mm", str(a.offset_mm)])
    run([os.path.join(SCORING, "score.py"), os.path.join(b, "answers"), out, "--offset-mm", str(a.offset_mm),
         "--agree", "1", "1"])
    same = run([os.path.join(SCORING, "compare_answers.py"), out, os.path.join(b, "pi_answers.json")])
    print("\nthis machine's answers " + ("match" if same == 0 else "differ from") + " the Pi's")


if __name__ == "__main__":
    main()
