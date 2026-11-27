"""Human-designed still-look order for the known blind-corner search problem."""

# The order prioritizes the difficult coverage regions before spending looks
# on the remaining angles. The robot still checks home and the initial pose
# before this sequence begins.
_LOOK_ORDER = (
    18.0,
    44.0,
    -26.0,
    -34.0,
    62.0,
    36.0,
    -10.0,
    68.0,
    60.0,
    34.0,
    16.0,
)


def next_look(history, info):
    """Return the next base angle, or None after the planned looks are used."""
    index = len(history)
    if index >= len(_LOOK_ORDER):
        return None
    return _LOOK_ORDER[index]
