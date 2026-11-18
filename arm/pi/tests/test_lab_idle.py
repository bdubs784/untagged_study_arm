"""Lab mode takes the arm home by itself after IDLE_HOME_S with no move, unless it's home or resting."""
import types

from armlab import hardware
from armlab.modes import grasp as MG
from armlab.modes import lab as L


def mover(monkeypatch, pose, ready=None):
    m = L.Mover.__new__(L.Mover)
    m.zone = types.SimpleNamespace(home=[5.8, 75.0, 60.0])
    m.speed, m.moving_s, m.last_move, m.parked = 20.0, 0.0, None, False
    calls = []
    monkeypatch.setattr(hardware, "arm_angles", lambda: list(pose) + [100.0, 55.0, 0.0])
    monkeypatch.setattr(m, "ready", lambda: ready)
    monkeypatch.setattr(m, "_up", lambda: calls.append("up"))
    monkeypatch.setattr(MG, "go_home", lambda zone, b0, speed: calls.append(("home", b0)))
    return m, calls


def test_goes_home_after_a_minute_once(monkeypatch):
    m, calls = mover(monkeypatch, [62.0, 88.0, 38.0])                   # left at a hover
    m.last_move = 1000.0
    assert not m.park_if_idle(now=1000.0 + L.IDLE_HOME_S - 1)
    assert m.park_if_idle(now=1000.0 + L.IDLE_HOME_S + 1)
    assert calls == ["up", ("home", 0.0)] and m.parked
    assert not m.park_if_idle(now=1000.0 + 500)                          # once, until the next move
    m._timed(lambda: None)
    assert not m.parked


def test_not_when_home_never_moved_or_resting(monkeypatch):
    m, calls = mover(monkeypatch, [5.8, 75.0, 60.0])                     # already home
    assert not m.park_if_idle(now=10.0)                                  # never moved
    m.last_move = 0.0
    assert not m.park_if_idle(now=1000.0) and m.parked and not calls
    m, calls = mover(monkeypatch, [62.0, 88.0, 38.0], ready="resting: 10 min of moving used")
    m.last_move = 0.0
    assert not m.park_if_idle(now=1000.0) and not calls and not m.parked  # tries again once the rest is over
