"""searchtest: home -> look -> search with the chosen strategy -> home, a run file, no grab (all faked)."""
import json
import os
import types

import numpy as np
import pytest

from armlab.errors import ArmError
from armlab.state import S


@pytest.fixture
def fake(monkeypatch, tmp_path):
    from armlab.modes import grasp as G
    from armlab.modes import searchtest as T
    from armlab import grasp as _g, motion, safety, tablecheck
    from armlab.modes import survey
    st = {"pose": [5.8, 75.0, 60.0, 42.0, 80.0, 0.0], "home_calls": [], "searched": 0, "home_sees": False,
          "search_finds": True}
    w = types.SimpleNamespace(axis=np.array([0.0, 0.0, 0.0]))
    monkeypatch.setattr(S, "locator", "untagged")
    monkeypatch.setattr(S, "data_dir", str(tmp_path))
    monkeypatch.setattr(G, "SEARCH_STRATEGY", None)            # search_ready sets these: put them back afterwards
    monkeypatch.setattr(G, "SEARCH_FAIR", False)
    monkeypatch.setattr(G, "untagged_ready", lambda: None)
    monkeypatch.setattr(tablecheck, "load", lambda: types.SimpleNamespace(w=w))
    monkeypatch.setattr(safety, "Zone", lambda margin: types.SimpleNamespace(home=[5.8, 75.0, 60.0]))
    monkeypatch.setattr(_g, "set_limits", lambda zone: ([0] * 3, [0] * 3))
    monkeypatch.setattr(motion, "check_ready", lambda zone: None)
    monkeypatch.setattr(motion, "base_ready", lambda zone: None)
    monkeypatch.setattr(T, "arm_angles", lambda: list(st["pose"]))
    monkeypatch.setattr(survey, "set_hand", lambda *a, **k: None)
    monkeypatch.setattr(G, "wait_fresh", lambda after, secs=1.2, cams=None: None)
    monkeypatch.setattr(G, "go_home", lambda zone, b0, speed, **k: st["home_calls"].append(b0)
                        or st.update(pose=[5.8, 75.0, 60.0, 42.0, 80.0, b0]))

    def find_cube(w, cams=None, dq=None, block=True):
        hit = st["home_sees"]
        return None, 0.0, 1.0, ({"xyz": np.array([300.0, 0.0, 50.8]), "yaw_deg": 2.0} if hit else None), []

    def search(w, zone, check, speed):
        st["searched"] += 1
        G.SEARCH_LOG[:] = [{"base": -29.0, "found": False, "t": 1.0}, {"base": 17.0, "found": True, "t": 3.0}]
        return {"xyz": np.array([250.0, -90.0, 50.8]), "yaw_deg": -4.0} if st["search_finds"] else None
    monkeypatch.setattr(G, "find_cube", find_cube)
    monkeypatch.setattr(G, "search", search)
    args = types.SimpleNamespace(margin=20, speed=30.0, search="original", start_base=None, label="spot 3")
    return T, G, st, args, tmp_path


def read_run(tmp_path):
    files = os.listdir(os.path.join(tmp_path, "search_runs"))
    assert len(files) == 1
    return json.load(open(os.path.join(tmp_path, "search_runs", files[0])))


def test_found_from_home_does_not_search(fake):
    T, G, st, args, tmp = fake
    st["home_sees"] = True
    rec = T.mode_searchtest(args)
    assert rec["found"] and rec["from_home"] and st["searched"] == 0 and st["home_calls"] == []
    run = read_run(tmp)
    assert run["strategy"] == "original" and run["n_looks"] == 1 and run["label"] == "spot 3"


def test_search_then_back_home(fake):
    T, G, st, args, tmp = fake
    rec = T.mode_searchtest(args)
    assert st["searched"] == 1 and st["home_calls"] == [0.0]
    run = read_run(tmp)
    assert run["found"] and not run["from_home"] and run["n_looks"] == 4 and run["xyz"][:2] == [250.0, -90.0]
    assert [lk["base"] for lk in run["looks"]] == [-29.0, 17.0]


def test_not_found_is_recorded_and_still_goes_home(fake):
    T, G, st, args, tmp = fake
    st["search_finds"] = False
    rec = T.mode_searchtest(args)
    assert not rec["found"] and st["home_calls"] == [0.0] and not read_run(tmp)["found"]


def test_starts_from_home_at_the_start_base(fake):
    T, G, st, args, tmp = fake
    st["home_sees"] = True
    st["pose"] = [36.6, 75.0, 60.0, 42.0, 80.0, 30.0]          # up high, base turned
    args.start_base = -5.0
    T.mode_searchtest(args)
    assert st["home_calls"] == [-5.0]                           # went home with the base at -5 first


def test_refuses_odd_start_pose_and_the_tag_locator(fake, monkeypatch):
    T, G, st, args, tmp = fake
    st["pose"] = [80.0, 40.0, 90.0, 42.0, 80.0, 0.0]
    with pytest.raises(ArmError, match="starts from home"):
        T.mode_searchtest(args)
    monkeypatch.setattr(S, "locator", "tag")
    with pytest.raises(ArmError, match="untagged"):
        T.mode_searchtest(args)
