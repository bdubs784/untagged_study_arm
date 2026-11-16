#!/usr/bin/env python3
"""
Every look the arm has recorded, through the old block finder and through the --locator wrapper with the flag off:
they must agree exactly. Proves the flag off finds the same block from the same pictures.

    python replay_locate.py <arm_data dir> [grasp_*.json files or folders; default <arm_data>/grasp_runs]

Each recorded look (a run file's outcome.looks_raw, or a show round's looks_raw) is located twice per slack
setting -- no slack, and the slack fitted from that look's own arm tags -- with cube.locate and with
modes.grasp.locate_block (--locator tag). Exit status 1 if any pair differs.
"""
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pi"))


def looks_in(d):
    """The recorded looks in one saved file, wherever it keeps them."""
    out = list((d.get("outcome") or {}).get("looks_raw") or [])
    out += list(d.get("looks_raw") or [])
    for r in d.get("rounds") or []:
        out += list(r.get("looks_raw") or [])
    return out


def same(a, b):
    if a is None or b is None:
        return a is None and b is None
    if set(a) != set(b):
        return False
    for k in a:
        x, y = a[k], b[k]
        if isinstance(x, np.ndarray) or isinstance(y, np.ndarray):
            if not np.array_equal(np.asarray(x), np.asarray(y)):
                return False
        elif x != y and not (isinstance(x, float) and isinstance(y, float) and np.isnan(x) and np.isnan(y)):
            return False
    return True


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    data_dir = os.path.abspath(sys.argv[1])
    from armlab.state import S
    S.data_dir = data_dir
    S.locator = "tag"
    from armlab.cube import locate
    from armlab.modes import grasp as MG
    from armlab.tablecheck import load
    w = load().w

    files = []
    for sp in (sys.argv[2:] or [os.path.join(data_dir, "grasp_runs")]):
        files += sorted(glob.glob(os.path.join(sp, "*.json"))) if os.path.isdir(sp) else [sp]
    n_looks = n_found = n_bad = 0
    for f in files:
        try:
            d = json.load(open(f))
        except Exception as e:
            print(f"  skipped {os.path.basename(f)}: {e}")
            continue
        for look in looks_in(d):
            a = [float(v) for v in look["joints"]]
            seen = [(c, int(t), np.asarray(px, float)) for c, t, px in look["seen"]]
            off, _ = w.fit_base_offset(seen, a[:4], a[5])
            dq, _, _ = MG.arm_slack(w, a, off, seen)
            n_looks += 1
            for slack in (None, dq):
                old = locate(w, seen, a[:4], a[5], base_offset=off, grip=a[4], dq=slack)
                new = MG.locate_block(w, seen, a, off, slack)
                n_found += old is not None
                if not same(old, new):
                    n_bad += 1
                    print(f"  DIFFERENT: {os.path.basename(f)} t={look.get('t')} "
                          f"{'with' if slack is not None else 'without'} slack")
    print(f"{n_looks} looks from {len(files)} files, {2 * n_looks} locates ({n_found} found the block): "
          + ("all identical" if n_bad == 0 else f"{n_bad} DIFFERENT"))
    sys.exit(1 if n_bad else 0)


if __name__ == "__main__":
    main()
