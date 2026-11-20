"""Offline: search for a fixed look sequence (from a given start base) that covers every spot and minimises the
expected time to the find, by simulated annealing from the greedy plan. Moves: shift one look, insert one, delete
one, swap two, move one to another place. Only the first MAX_LOOKS looks / MAX_S seconds count, as on the arm.

    python3 optimize.py [start_base] [iterations] [restarts]
"""
import random
import sys

import numpy as np

import search_strategy as S

MAX_LOOKS = 38          # 40 minus the home look and the start-base look
MAX_S = 230.0           # a little under 240 s for the home look and the way up


class Ensemble:
    """The same model with every spot's window shifted by each of SHIFTS deg (a systematic base error or a
    visibility edge a little off); the cost is the mean over them, so a sequence must not depend on exact edges."""
    SHIFTS = (-2, -1, 0, 1, 2)

    def __init__(self, start, spots=None):
        spots = S._SPOTS if spots is None else spots
        self.ms = [Model(start, [(lo + d, hi + d, w) for lo, hi, w in spots]) for d in self.SHIFTS]

    def cost(self, seq, miss_pen=400.0):
        cs = [m.cost(seq, miss_pen) for m in self.ms]
        return sum(c[0] for c in cs) / len(cs), max(c[1] for c in cs)


class Model:
    def __init__(self, start, spots=None):
        spots = S._SPOTS if spots is None else spots
        sp = [s for s in spots if not (s[0] <= start <= s[1])]
        self.lo = np.array([s[0] for s in sp])
        self.hi = np.array([s[1] for s in sp])
        self.w = np.array([s[2] for s in sp], float)
        self.w /= self.w.sum()
        self.start = start
        self.bases = np.arange(-57, 91)
        self.cov = (self.lo[None, :] <= self.bases[:, None]) & (self.bases[:, None] <= self.hi[None, :])

    def cost(self, seq, miss_pen=400.0):
        t, pos = 0.0, self.start
        left = np.ones(len(self.w), bool)
        tot = 0.0
        for k, b in enumerate(seq):
            if k >= MAX_LOOKS:
                break
            t += S.A + S.B * abs(b - pos)
            if t > MAX_S:
                break
            pos = b
            c = self.cov[b + 57] & left
            if c.any():
                tot += t * self.w[c].sum()
                left &= ~c
        return tot + miss_pen * self.w[left].sum(), float(self.w[left].sum())


def anneal(m, seq, iters, rnd, T0=1.0):
    cur = list(seq)
    cur_c = m.cost(cur)[0]
    best, best_c = list(cur), cur_c
    for it in range(iters):
        T = T0 * (1 - it / iters) ** 2 + 1e-3
        s = list(cur)
        x = rnd.random()
        n = len(s)
        if x < 0.35 and n:
            i = rnd.randrange(n)
            s[i] = max(-57, min(90, s[i] + rnd.choice((-4, -3, -2, -1, 1, 2, 3, 4))))
        elif x < 0.5:
            s.insert(rnd.randrange(n + 1), rnd.randrange(S.NEED_LO, S.NEED_HI + 1))
        elif x < 0.65 and n > 1:
            del s[rnd.randrange(n)]
        elif x < 0.8 and n > 1:
            i, j = rnd.randrange(n), rnd.randrange(n)
            s[i], s[j] = s[j], s[i]
        elif n > 1:
            v = s.pop(rnd.randrange(n))
            s.insert(rnd.randrange(n), v)
        c = m.cost(s)[0]
        if c <= cur_c or rnd.random() < np.exp(-(c - cur_c) / T):
            cur, cur_c = s, c
            if c < best_c:
                best, best_c = list(s), c
    return best, best_c


def main(start=0.0, iters=40000, restarts=4):
    m = Ensemble(start)
    g = S.plan(start, [start], -57, 90)
    print("greedy", g, [round(v, 2) for v in m.cost(g)])
    best, best_c = None, None
    for k in range(restarts):
        rnd = random.Random(k)
        seq, c = anneal(m, g, iters, rnd)
        print("restart", k, round(c, 2), m.cost(seq)[1], len(seq))
        if best is None or c < best_c:
            best, best_c = seq, c
    # drop looks after the last one that finds anything new (they are the fallback's job)
    while best and m.cost(best[:-1])[0] <= best_c + 1e-9:
        best = best[:-1]
    print("best", best, [round(v, 3) for v in m.cost(best)])
    return best


if __name__ == "__main__":
    a = sys.argv[1:]
    main(float(a[0]) if a else 0.0, int(a[1]) if len(a) > 1 else 40000, int(a[2]) if len(a) > 2 else 4)
