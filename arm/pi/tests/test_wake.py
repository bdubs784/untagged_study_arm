"""wake switches the servos on, then the base."""
from types import SimpleNamespace


def _run(monkeypatch, on):
    from armlab.modes import relax as R
    sent = []
    joints = [{"on": v} for v in on]
    monkeypatch.setattr(R, "rest_pose", lambda: [5.8, 75.0, 60.0, 42.0, 80.0])
    monkeypatch.setattr(R, "arm_state", lambda: joints)
    monkeypatch.setattr(R, "arm_angles", lambda: [5.8, 75.0, 60.0, 42.0, 80.0, 0.0])
    monkeypatch.setattr(R, "http_json", lambda url, *a, **k: sent.append(url) or {})
    monkeypatch.setattr(R.time, "sleep", lambda s: None)
    R.mode_wake(SimpleNamespace(home=False, margin=40.0))
    return [u.split("/power?")[1] for u in sent if "/power?" in u]


def test_wake_turns_the_base_on_after_the_servos(monkeypatch):
    assert _run(monkeypatch, [False] * 6) == [f"j={j}&on=1" for j in range(6)]


def test_wake_turns_the_base_on_when_only_the_base_is_off(monkeypatch):
    assert _run(monkeypatch, [True] * 5 + [False]) == ["j=5&on=1"]


def test_wake_leaves_an_on_base_alone(monkeypatch):
    assert _run(monkeypatch, [True] * 6) == []
