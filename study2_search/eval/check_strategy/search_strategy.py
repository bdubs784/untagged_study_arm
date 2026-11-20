"""The placement check for the hand-placed search test. Not a competitor: it first looks from the base angles the
model says see the spot the block was put on (CHECK_BASES, set by the test for each spot), then a still look every
STEP degrees across the whole base range, so it finds the block wherever any look can see it."""
import os

STEP = 4.0


def plan(info):
    lo, hi = info["base_range"]
    first = [float(v) for v in os.environ.get("CHECK_BASES", "").split(",") if v.strip()]
    rest, t = [], lo
    while t <= hi:
        if all(abs(t - f) > STEP / 2 for f in first):
            rest.append(t)
        t += STEP
    return first + rest


def next_look(history, info):
    order = plan(info)
    return order[len(history)] if len(history) < len(order) else None
