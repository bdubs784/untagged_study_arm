"""The pluggable untagged search (--search): built-in strategies, an outside strategy's limits, loading it."""
import types

import numpy as np
import pytest

from armlab.errors import ArmError
from armlab.state import S


@pytest.fixture
def arm(monkeypatch):
    """A fake arm for search(): the base turns 1 deg per read toward its goal; find_cube says what `seen` says."""
    from armlab import hardware
    from armlab.modes import grasp as G
    from armlab.modes import survey
    st = {"b": 0.0, "goal": 0.0, "looks": [], "sweeps": [], "seen": lambda b: False}

    def base_angle():
        b = st["b"]
        st["b"] += max(-1.0, min(1.0, st["goal"] - b))
        return b

    def http_json(url, tries=3):
        if "/setall" in url:
            st["goal"] = float(url.split(",,,,,")[1].split("&")[0])
            st["sweeps"].append(st["goal"])
        return {"ok": 1}

    def find_cube(w, cams=None, dq=None, block=True):
        st["looks"].append((st["b"], cams))
        hit = st["seen"](st["b"])
        return None, 0.0, 1.0, ({"xyz": np.array([300.0, 10.0, 50.8]), "yaw_deg": 3.0, "cams": ["torre"]}
                                if hit else None), []
    monkeypatch.setattr(S, "locator", "untagged")
    monkeypatch.setattr(S, "base_speed_cmd", True)
    monkeypatch.setattr(hardware, "base_angle", base_angle)
    monkeypatch.setattr(hardware, "http_json", http_json)
    monkeypatch.setattr(hardware, "arm_stop", lambda: st.update(goal=st["b"]) or True)
    monkeypatch.setattr(G, "arm_angles", lambda: [100.0, 60.0, 60.0, 42.0, 80.0, st["b"]])
    monkeypatch.setattr(G, "sightings_now", lambda: [])
    monkeypatch.setattr(G, "wait_fresh", lambda after, secs=1.2, cams=None: None)
    monkeypatch.setattr(G, "move_to", lambda q, zone, speed=None, slow_finish=False: None)
    monkeypatch.setattr(G, "move_base", lambda t, fb=True, closed=None, settle=True: st.update(b=t, goal=t))
    monkeypatch.setattr(survey, "set_hand", lambda roll=None, grip=None, secs=0.8, wait=True: None)
    monkeypatch.setattr(G.time, "sleep", lambda s: None)
    monkeypatch.setattr(G, "find_cube", find_cube)
    monkeypatch.setattr(G, "search_stops", lambda w: [30.0, -15.0])
    monkeypatch.setattr(G, "LAST_BLOCK", {})
    monkeypatch.setattr(G, "SEARCH_STRATEGY", None)
    monkeypatch.setattr(G, "SEARCH_FAIR", False)
    st["zone"] = types.SimpleNamespace(contains=lambda q: True, path_ok=lambda a, b: True)
    st["check"] = types.SimpleNamespace(gaps=lambda q, b: (100.0, 110.0))
    return G, st


def test_builtin_plans():
    from armlab.modes import grasp as G
    from armlab.grasp import BASE_RANGE
    G.search_stops, saved = (lambda w: [30.0, -15.0]), G.search_stops
    try:
        assert G.untagged_plan(None, 0.0, "original") == [-15.0, 30.0]          # nearer end first, stops only
        patch = G.untagged_plan(None, 0.0, "patch")
        assert patch[:2] == [-15.0, 30.0]
        looked = sorted(set(patch) | {0.0})
        assert looked[0] <= BASE_RANGE[0] + G.UNTAGGED_STEP_DEG and looked[-1] >= BASE_RANGE[1] - G.UNTAGGED_STEP_DEG
        assert max(np.diff(looked)) <= G.UNTAGGED_STEP_DEG + 1e-6
        with pytest.raises(ArmError):
            G.untagged_plan(None, 0.0, "nonsense")
    finally:
        G.search_stops = saved


def test_original_never_looks_past_the_stops(arm):
    G, st = arm
    G.SEARCH_STRATEGY = "original"
    assert G.search(None, st["zone"], st["check"], 10.0) is None
    assert st["sweeps"] == [-15.0, 30.0]
    assert [h["base"] for h in G.SEARCH_LOG] == [-15.0, 30.0]


def test_outside_strategy_is_clamped_capped_and_logged(arm, monkeypatch):
    G, st = arm
    from armlab.grasp import BASE_RANGE
    asked = []

    def next_look(history, info):
        asked.append((len(history), info["base_range"], info["original"]))
        return 500.0 if not history else -500.0              # far outside the range both ways
    G.SEARCH_STRATEGY = next_look
    monkeypatch.setattr(G, "SEARCH_MAX_LOOKS", 3)
    assert G.search(None, st["zone"], st["check"], 10.0) is None
    assert st["sweeps"] == [BASE_RANGE[1], BASE_RANGE[0], BASE_RANGE[0]]       # clamped to the range
    assert len(G.SEARCH_LOG) == 3                                               # capped
    assert asked[0] == (0, tuple(float(v) for v in BASE_RANGE), [-15.0, 30.0])


def test_outside_strategy_finds_and_gets_the_history(arm):
    G, st = arm
    st["seen"] = lambda b: b > 40
    seen_hist = []

    def next_look(history, info):
        seen_hist.append([h["base"] for h in history])
        return 20.0 * (len(history) + 1)
    G.SEARCH_STRATEGY = next_look
    got = G.search(None, st["zone"], st["check"], 10.0)
    assert got is not None
    assert [h["base"] for h in G.SEARCH_LOG] == [20.0, 40.0, 60.0]
    assert G.SEARCH_LOG[-1]["found"] and G.SEARCH_LOG[-1]["cams"] == ["torre"]
    assert seen_hist == [[], [20.0], [20.0, 40.0]]


def test_outside_strategy_errors_and_bad_answers_end_the_search(arm):
    G, st = arm

    def broken(history, info):
        raise ValueError("oops")
    G.SEARCH_STRATEGY = broken
    assert G.search(None, st["zone"], st["check"], 10.0) is None
    assert "oops" in G.SEARCH_LOG[-1]["error"] and st["sweeps"] == []
    G.SEARCH_STRATEGY = lambda h, i: "left"
    assert G.search(None, st["zone"], st["check"], 10.0) is None
    G.SEARCH_STRATEGY = lambda h, i: float("nan")
    assert G.search(None, st["zone"], st["check"], 10.0) is None
    assert st["sweeps"] == []


def test_fair_search_skips_the_last_seen_look(arm, monkeypatch):
    G, st = arm
    monkeypatch.setattr(G, "LAST_BLOCK", {"xyz": [300.0, 100.0, 50.8]})
    monkeypatch.setattr(G, "aim_base_at", lambda w, xyz: 70.0)
    G.SEARCH_STRATEGY = "original"
    G.search(None, st["zone"], st["check"], 10.0)
    assert 70.0 in [b for b, _ in st["looks"]]                 # not fair: it looks where it was last seen first
    G.SEARCH_FAIR = True
    st["looks"].clear()
    G.search(None, st["zone"], st["check"], 10.0)
    assert all(abs(b - 70.0) > 0.5 for b, _ in st["looks"])


def test_load_search(tmp_path):
    from armlab.modes import grasp as G
    assert G.load_search("patch") == "patch" and G.load_search(None) is None and G.load_search("original") == "original"
    good = tmp_path / "good"
    good.mkdir()
    (good / "search_strategy.py").write_text("def next_look(history, info):\n    return None\n")
    assert callable(G.load_search(str(good)))
    bad = tmp_path / "bad"
    bad.mkdir()
    (bad / "search_strategy.py").write_text("import socket\ndef next_look(h, i):\n    return 0\n")
    with pytest.raises(ArmError, match="refused"):
        G.load_search(str(bad))
    none = tmp_path / "none"
    none.mkdir()
    (none / "search_strategy.py").write_text("x = 1\n")
    with pytest.raises(ArmError, match="no next_look"):
        G.load_search(str(none))
    with pytest.raises(ArmError, match="no "):
        G.load_search(str(tmp_path / "missing"))


def test_search_ready(monkeypatch):
    from armlab.modes import grasp as G
    monkeypatch.setattr(G, "SEARCH_STRATEGY", None)
    monkeypatch.setattr(G, "SEARCH_FAIR", False)
    monkeypatch.setattr(S, "locator", "tag")
    with pytest.raises(ArmError, match="untagged"):
        G.search_ready(types.SimpleNamespace(search="original"))
    G.search_ready(types.SimpleNamespace(search=None))
    assert G.SEARCH_STRATEGY is None and G.SEARCH_FAIR is False
    monkeypatch.setattr(S, "locator", "untagged")
    G.search_ready(types.SimpleNamespace(search="original"))
    assert G.SEARCH_STRATEGY == "original" and G.SEARCH_FAIR is True and G.search_name() == "original"
    G.search_ready(types.SimpleNamespace(search=None))
    assert G.search_name() == "patch"


def test_a_new_version_imports_its_own_helpers(tmp_path):
    from armlab.modes import grasp as G
    for v in (1, 2):
        d = tmp_path / f"v{v}"
        d.mkdir()
        (d / "helper.py").write_text(f"VALUE = {v}\n")
        (d / "search_strategy.py").write_text("import helper\ndef next_look(h, i):\n    return helper.VALUE\n")
        assert G.load_search(str(d))([], {}) == v


def test_a_tag_glimpse_does_not_cut_a_search_turn_short(arm, monkeypatch):
    G, st = arm
    monkeypatch.setattr(G, "sightings_now", lambda: [("webcam", 7, None)] if st["b"] > 5 else [])
    G.SEARCH_STRATEGY = lambda h, i: 20.0 if not h else None
    G.search(None, st["zone"], st["check"], 10.0)
    assert G.SEARCH_LOG[0]["base"] == 20.0 and G.SEARCH_LOG[0]["base_actual"] == 20.0
