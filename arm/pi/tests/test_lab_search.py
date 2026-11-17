"""Lab mode's /search and /relocate (--lab-search): off by default, every value checked, the strategy files saved and
handed over, the study's switches, and a real HTTP POST round trip. The moves themselves are faked."""
import json
import os
import tempfile
import threading
import time
import urllib.error
import urllib.request

import pytest

from armlab.errors import ArmError
from armlab.modes import lab as L
from armlab.state import S
from test_lab import TOKEN, FakeMover, _lab


class FakeRunner:
    def __init__(self, fail=None):
        self.fail, self.calls = fail, []

    def search(self, spec, b):
        self.calls.append(("search", spec, b))
        if self.fail:
            raise self.fail
        return {"strategy": spec, "found": True, "total_s": 12.0, "looks": [{"base": -29.0, "found": True}]}

    def relocate(self, x, y):
        self.calls.append(("relocate", x, y))
        if self.fail:
            raise self.fail
        return {"target": [x, y], "landed": [x + 5, y, 50.8], "off_mm": 5.0}


def lab_with(runner, mover=None, data=None):
    lab = _lab()
    lab.mover, lab.runner = mover or FakeMover(), runner
    return lab


@pytest.fixture
def data(monkeypatch):
    d = tempfile.mkdtemp()
    monkeypatch.setattr(S, "data_dir", d)
    return d


def test_off_unless_asked_for():
    lab = _lab()
    assert lab.handle("/search?strategy=patch", TOKEN)[0] == 503
    assert lab.handle("/relocate?x=250&y=-100", TOKEN)[0] == 503
    assert lab.handle("/search", TOKEN, {"files": {"search_strategy.py": "x"}})[0] == 503


def test_search_values(data):
    r = FakeRunner()
    lab = lab_with(r)
    assert lab.handle("/search", TOKEN)[0] == 400
    assert lab.handle("/search?strategy=mine", TOKEN)[0] == 400
    assert lab.handle("/search?strategy=patch&start_base=500", TOKEN)[0] == 400
    assert lab.handle("/search?strategy=patch&start_base=left", TOKEN)[0] == 400
    assert lab.handle("/search?strategy=patch&speed=99", TOKEN)[0] == 400
    st, rep = lab.handle("/search?strategy=original&start_base=-5", TOKEN)
    assert st == 200 and rep["found"] and r.calls == [("search", "original", -5.0)] and lab.counts["search"] == 1


def test_posted_strategy_is_saved_and_handed_over(data):
    r = FakeRunner()
    lab = lab_with(r)
    files = {"search_strategy.py": "from helper import f\ndef next_look(h, i):\n    return f(h)\n",
             "helper.py": "def f(h):\n    return None\n"}
    st, rep = lab.handle("/search", TOKEN, {"files": files, "start_base": 3})
    assert st == 200
    _, folder, b = r.calls[0]
    assert b == 3.0 and folder.startswith(os.path.join(data, "lab_strategies"))
    assert open(os.path.join(folder, "helper.py")).read() == files["helper.py"]
    rows = [json.loads(l) for f in os.listdir(lab.log_dir) for l in open(os.path.join(lab.log_dir, f))]
    assert rows[-1]["files"] == ["helper.py", "search_strategy.py"]
    for bad in ({"files": {"other.py": "x"}}, {"files": {"../search_strategy.py": "x", "search_strategy.py": "y"}},
                {"files": {"search_strategy.py": "x"}, "extra": 1}, {"files": "nope"},
                {"files": {f"m{i}.py": "x" for i in range(11)} | {"search_strategy.py": "x"}},
                {"files": {"search_strategy.py": "x" * 300_000}}):
        assert lab.handle("/search", TOKEN, bad)[0] == 400
    assert lab.handle("/search", TOKEN, "the body must be JSON")[0] == 400
    assert lab.handle("/relocate?x=1&y=2", TOKEN, {"files": {}})[0] == 405


def test_relocate_values_and_refusals(data):
    r = FakeRunner()
    lab = lab_with(r)
    assert lab.handle("/relocate?x=250", TOKEN)[0] == 400
    assert lab.handle("/relocate?x=a&y=1", TOKEN)[0] == 400
    assert lab.handle("/relocate?x=nan&y=1", TOKEN)[0] == 400
    assert lab.handle("/relocate?x=250&y=-100", TOKEN)[0] == 200 and r.calls == [("relocate", 250.0, -100.0)]
    lab = lab_with(FakeRunner(fail=ArmError("relocate refused: outside")))
    st, rep = lab.handle("/relocate?x=900&y=0", TOKEN)
    assert st == 409 and "outside" in rep["error"]
    lab = lab_with(FakeRunner(), mover=FakeMover(why="resting: 10 min of moving used"))
    st, rep = lab.handle("/relocate?x=250&y=-100", TOKEN)
    assert st == 409 and "resting" in rep["error"] and lab.runner.calls == []
    st, rep = lab.handle("/search?strategy=patch", TOKEN)
    assert st == 409 and lab.runner.calls == []


def test_study_args_and_state(data, monkeypatch):
    a = L.study_args("relocate", ["--to", "250.0,-100.0"], 30.0)
    assert a.mode == "relocate" and a.to == "250.0,-100.0" and a.locator == "untagged" and a.hunt == "off"
    assert a.no_blind and a.no_watch and a.hand_rel and a.height_stop and a.grasp_depth == 10.0
    assert a.table_margin == 15.0 and a.hover_clear == 0.0 and a.speed == 30.0 and a.data == data
    monkeypatch.setattr(S, "locator", "tag")
    monkeypatch.setattr(S, "hand_rel", False, raising=False)
    with L.study_state(a):
        assert S.locator == "untagged" and S.hand_rel and S.table_margin_mm == 15.0
    assert S.locator == "tag" and not S.hand_rel


def test_lab_search_needs_motion(monkeypatch):
    import types
    from armlab import world
    monkeypatch.setattr(L, "load_token", lambda p: TOKEN)
    monkeypatch.setattr(world, "World", lambda p: None)
    with pytest.raises(ArmError, match="lab-motion"):
        L.mode_lab(types.SimpleNamespace(lab_token=None, lab_minutes=1, lab_motion=False, lab_search=True,
                                         lab_port=0, speed=30.0))


def test_http_post_round_trip(data):
    lab = lab_with(FakeRunner())
    srv = L.serve(lab, "127.0.0.1", 0)
    port = srv.server_address[1]
    t = threading.Thread(target=lambda: [srv.handle_request() for _ in range(2)], daemon=True)
    t.start()
    body = json.dumps({"files": {"search_strategy.py": "def next_look(h, i):\n    return None\n"}}).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{port}/search", data=body, method="POST",
                                 headers={"X-Lab-Token": TOKEN, "Content-Type": "application/json"})
    d = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert d["found"] and lab.runner.calls[0][0] == "search"
    req = urllib.request.Request(f"http://127.0.0.1:{port}/search", data=b"not json", method="POST",
                                 headers={"X-Lab-Token": TOKEN})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req, timeout=5)
    assert e.value.code == 400
    t.join(5)
    srv.server_close()
