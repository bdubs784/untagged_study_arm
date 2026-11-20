"""Search strategy: cover the area with as few still looks as possible, nearest weight first.

Each spot of the area (spots_data.py) is found by the webcam from one run of base angles [lo, hi] (measured: see
NOTES.md and sim.py). So a search is an interval-piercing problem. From where the arm is, every spot not yet covered
lies wholly to one side, and on each side the fewest looks that cover them all are placed greedily (going left: at
the largest lo still uncovered; going right: at the smallest hi). A small dynamic programme picks the order of left
and right looks that minimises the expected time to the find (spots weighted by area, a look costing A + B * turn).

Once every spot has been covered, the block was missed somewhere: the search keeps going with looks halfway between
earlier ones (biggest gap over the needed range first), until the time or look limit.
"""
from spots_data import SPOTS

A = 2.3          # s per look (settle, photos, finder)
B = 0.075        # s per degree turned
MARGIN = 1       # deg trimmed off each end of a spot's run: base pointing varies about +-1.2 deg

_SPOTS = []
for _r, _th, _lo, _hi in SPOTS:
    _lo2, _hi2 = _lo + MARGIN, _hi - MARGIN
    if _lo2 > _hi2:
        _lo2 = _hi2 = (_lo + _hi) // 2
    _SPOTS.append((_lo2, _hi2, float(_r)))          # weight: area-uniform -> proportional to r
NEED_LO = min(s[0] for s in _SPOTS)
NEED_HI = max(s[1] for s in _SPOTS)


def _covered(lo, hi, looked):
    for b in looked:
        if lo <= b <= hi:
            return True
    return False


def _sweep(spots, pos, direction):
    """Greedy piercing of spots (all on one side of pos). Returns [(base, weight covered)] in order."""
    out = []
    left = list(spots)
    while left:
        if direction < 0:
            b = max(s[0] for s in left)
        else:
            b = min(s[1] for s in left)
        hit = [s for s in left if s[0] <= b <= s[1]]
        left = [s for s in left if not (s[0] <= b <= s[1])]
        out.append((b, sum(s[2] for s in hit)))
    return out


def plan(pos, looked, lo_lim, hi_lim):
    """The planned looks from pos given the bases already looked at, or [] when everything is covered."""
    todo = [s for s in _SPOTS if not _covered(s[0], s[1], looked)]
    todo = [(max(lo, lo_lim), min(hi, hi_lim), w) for lo, hi, w in todo if hi >= lo_lim and lo <= hi_lim]
    if not todo:
        return []
    L = _sweep([s for s in todo if s[1] < pos], pos, -1)
    R = _sweep([s for s in todo if s[0] > pos], pos, +1)
    mid = [s for s in todo if s[0] <= pos <= s[1]]    # only if pos itself was never looked at
    if mid:
        L = [(pos, sum(s[2] for s in mid))] + L
    total = sum(s[2] for s in todo)
    cl = [0.0]
    for _, w in L:
        cl.append(cl[-1] + w)
    cr = [0.0]
    for _, w in R:
        cr.append(cr[-1] + w)
    nL, nR = len(L), len(R)
    # best[i][j][side]: expected remaining cost after i left and j right looks, standing at the last one on side
    INF = float("inf")
    best = [[[INF, INF] for _ in range(nR + 1)] for _ in range(nL + 1)]
    move = [[[None, None] for _ in range(nR + 1)] for _ in range(nL + 1)]

    def at(i, j, side):
        if side == 0:
            return L[i - 1][0] if i else pos
        return R[j - 1][0] if j else pos

    for i in range(nL, -1, -1):
        for j in range(nR, -1, -1):
            for side in (0, 1):
                if (side == 0 and i == 0 and j > 0) or (side == 1 and j == 0 and i > 0):
                    continue
                if i == nL and j == nR:
                    best[i][j][side] = 0.0
                    continue
                p = at(i, j, side)
                rem = total - cl[i] - cr[j]
                c = INF
                if i < nL:
                    v = (A + B * abs(L[i][0] - p)) * rem + best[i + 1][j][0]
                    if v < c:
                        c, move[i][j][side] = v, 0
                if j < nR:
                    v = (A + B * abs(R[j][0] - p)) * rem + best[i][j + 1][1]
                    if v < c:
                        c, move[i][j][side] = v, 1
                best[i][j][side] = c
    out = []
    i = j = 0
    side = 0
    while i < nL or j < nR:
        m = move[i][j][side]
        if m == 0:
            out.append(L[i][0])
            i += 1
        else:
            out.append(R[j][0])
            j += 1
        side = m
    return out


def _fill(pos, looked, lo_lim, hi_lim):
    """After a full pass: halfway into the biggest gap between looks over the needed range (nearest on ties)."""
    pts = sorted(set([max(NEED_LO, lo_lim) - 1, min(NEED_HI, hi_lim) + 1] +
                     [b for b in looked if NEED_LO <= b <= NEED_HI]))
    best = None
    for a, b in zip(pts, pts[1:]):
        if b - a < 2:
            continue
        m = (a + b) / 2.0
        key = (b - a, -abs(m - pos))
        if best is None or key > best[0]:
            best = (key, m)
    return None if best is None else round(best[1], 1)


# Per start base (the nearest key is used): the sequence optimize.py found (simulated annealing on the expected time to the find, averaged
# over every spot's window shifted -2..+2 deg so it does not hang on exact edges). Coarse first over the far, wide
# windows, then the near spots' narrow ones.
SEQ = {
    -45.0: [-20, 4, 28, 44, 58, 52, 16, 0, -7, 39, 36, 30, 21, 10, -30, -23, 23, 47, 41, 50, 54, 14, 7, -13, 8, 12,
           26, 13, 17, 19, 34, 56, 43, 15, 32, 20, 22, 60],
    -30.0: [-4, 16, 30, 47, 54, 40, 34, 24, 4, -18, -11, -23, 1, 10, 27, 36, 51, 57, 44, 38, 21, 42, 49, 59, 61,
           32, 15, 13, 7, 12, 19, 14, 17, 29, 18, 56, 20, 8],
    -15.0: [-1, 19, 33, 44, 55, 38, 7, -29, -22, -8, 10, 29, 23, 59, 57, 47, 50, 53, 40, 31, 36, 18, 4, 14, 26, 42,
           21, 17, 13, 61, 52, 15, 12, 35, 9, 16, 20, -3],
    0.0: [-24, 23, 44, 54, 36, 19, 13, -10, 7, 27, 30, 40, 47, 50, 58, 32, -17, -30, -5, 4, 14, 38, 52, 56, 60, 42,
           34, 26, 12, 10, 15, 16, 21, 17, 18, 28, 20, 62],
    15.0: [-3, -26, 34, 50, 57, 44, 30, 20, 8, -10, -19, 2, 5, 23, 26, 38, 40, 47, 55, 52, 59, 36, 42, 28, 14, 13,
           10, -30, -17, 16, 19, 12, 18, 17, 32, 61, 53, 6],
    30.0: [10, -11, -26, 42, 57, 50, 38, 23, 19, 13, 7, 1, -4, -18, 26, 28, 36, 44, 47, 55, 59, 53, 40, 34, 32, 18,
           15, 17, -30, 4, 14, 16, 60, 20, 12, -20, 9, 61],
    45.0: [21, 2, -24, -17, -10, 30, 40, 52, 58, 37, 12, -30, -3, 10, 16, 23, 26, 33, 48, 54, 50, 42, 39, 6, 8, 14,
           19, 20, 35, 60, 56, 31, 43, 28, 15, 13, 61, 17],
    60.0: [32, 6, -3, -27, -20, -10, 17, 25, 40, 44, 52, 54, 47, 36, 28, 22, 3, 13, 10, 8, 30, 38, 50, 56, 58, 42,
           34, 19, 12, 15, 14, 18, 16, 11, -17, -32, -1, 62],
    75.0: [51, 31, 13, 2, -14, -26, -19, -8, 23, 38, 42, 54, 49, 58, 19, 36, 46, 40, 29, 26, 17, 33, 7, -32, -3,
           11, 9, 4, 15, 56, 14, 20, 44, 16, 61, 18, 60, 53],
    90.0: [50, 29, 9, -10, -19, -26, -1, 14, 23, 41, 36, 33, 38, 47, 53, 57, 55, 43, 59, 19, 18, 26, 16, 3, 11, 31,
           45, -30, -6, 17, 13, 12, 7, 40, 15, -14, 28, 61],
}


def next_look(history, info):
    lo_lim, hi_lim = info["base_range"]
    start = float(info.get("start_base", 0.0))
    looked = [start] + [float(h["base"]) for h in history]
    pos = looked[-1]
    key = min(SEQ, key=lambda k: abs(k - start))
    seq = SEQ[key] if abs(key - start) <= 12.0 else None
    n = len(history)
    if seq is not None and n < len(seq) and all(abs(float(h["base"]) - b) < 0.6 for h, b in zip(history, seq)):
        return float(seq[n])
    p = plan(pos, looked, lo_lim, hi_lim)
    if p:
        return float(p[0])
    nxt = _fill(pos, looked, lo_lim, hi_lim)
    return start if nxt is None else nxt
