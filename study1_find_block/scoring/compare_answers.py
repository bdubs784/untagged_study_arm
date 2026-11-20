#!/usr/bin/env python3
"""
Did the agent's find_block give the same answers on the Pi as in WSL? The Pi's cv2 may be a mix of two pip packages
(opencv-python 5.0.0.93 and opencv-python-headless 4.13.0.92 share one cv2 folder), so before plug-in day run
run_agent.py on the same saved photos in both places and compare.

    python study1_find_block/scoring/compare_answers.py wsl_answers.json pi_answers.json

Same means: both found nothing, or both found a block within --mm (0.5) and --deg (0.5) of each other, with the
same cameras. Exit status 1 if any spot differs.
"""
import argparse
import json
import sys

import numpy as np


def fold(d):
    return (d + 45.0) % 90.0 - 45.0


def compare(a, b, mm=0.5, deg=0.5):
    """(same, text) for one spot's two replies (find_block's answer or None)."""
    if a is None or b is None:
        return a is None and b is None, ("both found nothing" if a is None and b is None
                                         else f"only {'the Pi' if a is None else 'WSL'} found a block")
    d = float(np.linalg.norm(np.asarray(a["xyz"], float) - np.asarray(b["xyz"], float)))
    t = abs(fold(float(a["yaw_deg"]) - float(b["yaw_deg"])))
    same_cams = sorted(a.get("cams") or []) == sorted(b.get("cams") or [])
    ok = d <= mm and t <= deg and same_cams
    return ok, f"{d:.2f} mm, {t:.2f} deg apart" + ("" if same_cams else f", cams {a.get('cams')} vs {b.get('cams')}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("wsl")
    ap.add_argument("pi")
    ap.add_argument("--mm", type=float, default=0.5)
    ap.add_argument("--deg", type=float, default=0.5)
    a = ap.parse_args()
    wsl, pi = json.load(open(a.wsl)), json.load(open(a.pi))
    bad = 0
    for k in sorted(set(wsl) | set(pi)):
        if k not in wsl or k not in pi:
            print(f"{k}: only in {'WSL' if k in wsl else 'the Pi'}'s run")
            bad += 1
            continue
        ok, text = compare(wsl[k].get("answer"), pi[k].get("answer"), a.mm, a.deg)
        t = f"   (WSL {wsl[k].get('s', 0):.2f} s, Pi {pi[k].get('s', 0):.2f} s)"
        print(f"{k}: {'same' if ok else 'DIFFERENT'} -- {text}{t}")
        bad += not ok
    print(f"\n{len(set(wsl) | set(pi)) - bad} of {len(set(wsl) | set(pi))} spots the same"
          + ("" if not bad else ": the Pi's cv2 doesn't behave like WSL's for this code. Don't plug it in yet."))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
