"""The squeeze check: both finger tags as before; one tag alone when the camera can't see the other."""
import numpy as np

from test_world import make_finger_world


def _run(monkeypatch, before, after):
    from armlab.modes import grasp as G
    reads = iter([before, after])
    monkeypatch.setattr(G, "finger_tags", lambda w: next(reads))
    monkeypatch.setattr("armlab.modes.survey.set_hand", lambda **k: None)
    monkeypatch.setattr(G, "pause", lambda *a: None)
    monkeypatch.setattr(G, "wait_fresh", lambda *a, **k: None)
    G.SPACING.clear()
    return G.squeeze_check(make_finger_world())


def _finger_move(w, t):
    from armlab.grasp import GRIP_CLOSE
    from armlab.modes.grasp import SQUEEZE_TO
    side = "L" if t == 31 else "R"
    return w.finger_offset_side(side, SQUEEZE_TO) - w.finger_offset_side(side, GRIP_CLOSE)


def test_both_tags_use_the_spacing_as_before(monkeypatch):
    from armlab.modes.grasp import SQUEEZE_HELD
    a = {31: np.array([0.0, 30.0, 0.0]), 32: np.array([0.0, -30.0, 0.0])}
    held, closed, expect = _run(monkeypatch, a, {31: a[31] - [0, 0.3, 0], 32: a[32] + [0, 0.3, 0]})
    assert held is True and abs(closed - 0.6) < 1e-9
    held, closed, _ = _run(monkeypatch, a, {31: a[31] - [0, 0.6 * expect, 0], 32: a[32] + [0, 0.6 * expect, 0]})
    assert held is False and closed > SQUEEZE_HELD * expect


def test_one_tag_held_when_that_finger_did_not_move(monkeypatch):
    p = np.array([10.0, 30.0, 5.0])
    held, moved, expect = _run(monkeypatch, {31: p, 32: np.array([0.0, -30, 0])}, {31: p + [0.2, 0.1, 0.0]})
    assert held is True and moved < 0.3 and abs(expect - 2.8) < 2.0


def test_one_tag_empty_only_on_a_clear_move(monkeypatch):
    w = make_finger_world()
    p = np.array([10.0, 30.0, 5.0])
    d = _finger_move(w, 32)
    held, moved, _ = _run(monkeypatch, {32: p}, {32: p + d})               # moved like an empty finger
    assert held is False
    held, moved, expect = _run(monkeypatch, {32: p}, {32: p + 0.6 * d})    # in between: says nothing
    assert held is None and moved is not None


def test_no_tag_seen_both_times_says_nothing(monkeypatch):
    held, closed, _ = _run(monkeypatch, {31: np.zeros(3)}, {32: np.zeros(3)})
    assert held is None and closed is None
