"""Offline: original, patch and mine on the visibility model (spots_data.py, no margin), every spot of the area
weighted by area, starting from start_base. Time per look A + B * turn as in search_strategy."""
import sys
import time

import search_strategy as S
from spots_data import SPOTS

INFO = {"base_range": (-57.0, 90.0), "max_looks": 40, "max_s": 240.0,
        "original": [-29.0, 17.0, 23.0, 70.0, 76.0],
        "patch": [-29.0, 17.0, 23.0, 70.0, 76.0, 81.0, 87.0, 63.0, 57.0, 51.0, 45.0, 39.0, 33.0, 27.0, 21.0, 15.0,
                  9.0, 3.0, -3.0, -9.0, -15.0, -21.0, -27.0, -33.0, -45.0, -51.0, -57.0]}


def run(strategy, lo, hi, start):
    """seconds from the start look until the find, or None."""
    if lo <= start <= hi:
        return 0.0
    hist, t, pos = [], 0.0, start
    seq = INFO[strategy] if strategy != "mine" else None
    while len(hist) < 38 and t < 240:
        if seq is not None:
            if len(hist) >= len(seq):
                return None
            b = seq[len(hist)]
        else:
            b = S.next_look(hist, dict(INFO, start_base=start))
            if b is None:
                return None
        b = min(max(b, -57.0), 90.0)
        t += S.A + S.B * abs(b - pos)
        pos = b
        f = lo <= b <= hi
        hist.append({"base": b, "found": f, "t": t})
        if f:
            return t
    return None


def main(start=0.0):
    for name in ("original", "patch", "mine"):
        tot = wsum = 0.0
        miss = 0
        n0 = 0
        worst = 0.0
        t0 = time.time()
        for r, th, lo, hi in SPOTS:
            if lo <= start <= hi:
                n0 += 1
                continue
            t = run(name, lo, hi, start)
            if t is None:
                miss += 1
                continue
            tot += r * t
            wsum += r
            worst = max(worst, t)
        print(f"{name:8s} start {start:5.1f}: seen at start {n0}, missed {miss}, mean {tot / wsum:5.1f} s,"
              f" worst {worst:5.1f} s  ({time.time() - t0:.1f} s cpu)")


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 0.0)
