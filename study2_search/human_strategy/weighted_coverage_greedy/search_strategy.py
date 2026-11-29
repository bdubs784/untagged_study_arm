"""Human-designed greedy search using the supplied spot-visibility intervals.

At each step, choose the base angle that finds the greatest remaining spot
weight per second of turning and looking. Spot weight is proportional to
radius, matching the area weighting used by the visibility data.
"""

from spots_data import SPOTS

LOOK_SECONDS = 2.3
TURN_SECONDS_PER_DEGREE = 0.075
EDGE_MARGIN_DEG = 1.0

_SPOTS = []
for _radius, _bearing, _low, _high in SPOTS:
    _low += EDGE_MARGIN_DEG
    _high -= EDGE_MARGIN_DEG
    if _low > _high:
        _low = _high = (_low + _high) / 2.0
    _SPOTS.append((_low, _high, float(_radius)))


def _was_seen(low, high, angles):
    return any(low <= angle <= high for angle in angles)


def next_look(history, info):
    """Return the next base angle, or None when the supplied spots are covered."""
    low_limit, high_limit = info["base_range"]
    start = float(info["start_base"])
    looked = [start] + [float(item["base"]) for item in history]

    remaining = [spot for spot in _SPOTS
                 if spot[1] >= low_limit and spot[0] <= high_limit
                 and not _was_seen(spot[0], spot[1], looked)]
    if not remaining:
        return None

    current = looked[-1]
    best_angle = None
    best_score = -1.0
    best_weight = -1.0
    best_cost = float("inf")

    candidates = set(float(angle) for angle in range(int(low_limit), int(high_limit) + 1))
    for spot_low, spot_high, _weight in remaining:
        candidates.add(max(float(low_limit), spot_low))
        candidates.add(min(float(high_limit), spot_high))
        candidates.add(max(float(low_limit), min(float(high_limit), (spot_low + spot_high) / 2.0)))

    for angle in candidates:
        weight = sum(spot[2] for spot in remaining
                     if spot[0] <= angle <= spot[1])
        if weight <= 0.0:
            continue
        cost = LOOK_SECONDS + TURN_SECONDS_PER_DEGREE * abs(angle - current)
        score = weight / cost
        if (score > best_score
                or (score == best_score and weight > best_weight)
                or (score == best_score and weight == best_weight and cost < best_cost)):
            best_angle = float(angle)
            best_score = score
            best_weight = weight
            best_cost = cost

    return best_angle
