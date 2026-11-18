"""The placement check for the hand-placed search test. Not a competitor: a still look every STEP degrees across the whole
base range, so the check finds the block wherever any look can see it (and is not any strategy's own list)."""
STEP = 4.0


def next_look(history, info):
    lo, hi = info["base_range"]
    t = lo + STEP * len(history)
    return t if t <= hi else None
