"""Lab mode: the token, the request checks, the time limit, the log, and one real HTTP round trip."""
import base64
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
from test_world import make_finger_world

TOKEN = "t" * 40


def _lab(deadline_s=60.0):
    def photo(w, cam):
        return b"\xff\xd8fake", {"joints": [1.0, 2.0, 3.0, 4.0], "grip": 80.0, "base": 0.0, "base_offset": 0.1,
                                 "slack": None}, 123.0
    return L.Lab(make_finger_world(), TOKEN, tempfile.mkdtemp(), time.time() + deadline_s, photo=photo)


def test_token_is_required_and_compared_whole():
    lab = _lab()
    assert lab.handle("/photo?cam=torre", None)[0] == 403
    assert lab.handle("/photo?cam=torre", TOKEN[:-1])[0] == 403
    assert lab.handle("/photo?cam=torre", TOKEN)[0] == 200


def test_every_value_is_checked():
    lab = _lab()
    assert lab.handle("/photo?cam=kitchen", TOKEN)[0] == 400
    assert lab.handle("/photo", TOKEN)[0] == 400
    assert lab.handle("/photo?cam=torre&cam=gripper", TOKEN)[0] == 400
    assert lab.handle("/photo?cam=torre&base=90", TOKEN)[0] == 400
    assert lab.handle("/move?shoulder=10", TOKEN)[0] == 404             # anything else: no such request


def test_it_refuses_after_its_time_and_logs_everything():
    lab = _lab(deadline_s=-1.0)
    assert lab.handle("/photo?cam=torre", TOKEN)[0] == 503
    rows = [json.loads(l) for f in os.listdir(lab.log_dir) for l in open(os.path.join(lab.log_dir, f))]
    assert rows and rows[-1]["status"] == 503 and lab.counts["refused"] == 1


def test_a_short_token_file_is_refused():
    p = os.path.join(tempfile.mkdtemp(), "token.txt")
    open(p, "w").write("short")
    with pytest.raises(ArmError):
        L.load_token(p)
    open(p, "w").write(TOKEN + "\n")
    assert L.load_token(p) == TOKEN


def test_http_round_trip():
    lab = _lab()
    srv = L.serve(lab, "127.0.0.1", 0)
    port = srv.server_address[1]
    t = threading.Thread(target=lambda: [srv.handle_request() for _ in range(2)], daemon=True)
    t.start()
    req = urllib.request.Request(f"http://127.0.0.1:{port}/photo?cam=gripper", headers={"X-Lab-Token": TOKEN})
    d = json.loads(urllib.request.urlopen(req, timeout=5).read())
    assert d["cam"] == "gripper" and base64.b64decode(d["jpg_b64"]) == b"\xff\xd8fake" and d["pose"]["grip"] == 80.0
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(f"http://127.0.0.1:{port}/photo?cam=gripper", timeout=5)
    assert e.value.code == 403
    t.join(5)
    srv.server_close()


class FakeMover:
    range = (-57.0, 90.0)

    def __init__(self, why=None):
        self.why, self.moves = why, []

    def ready(self):
        return self.why

    def look(self, b):
        self.moves.append(b)


def test_look_checks_its_value_and_only_moves_when_ready():
    lab = _lab()
    assert lab.handle("/look?base=10", TOKEN)[0] == 503                  # no --lab-motion: no motion at all
    lab.mover = FakeMover()
    for bad in ("/look", "/look?base=x", "/look?base=nan", "/look?base=91", "/look?base=-58", "/look?base=1&base=2",
                "/look?base=10&shoulder=40"):
        assert lab.handle(bad, TOKEN)[0] == 400, bad
    assert lab.mover.moves == []
    status, reply = lab.handle("/look?base=12.5", TOKEN)
    assert status == 200 and lab.mover.moves == [12.5] and sorted(p["cam"] for p in reply["photos"]) == sorted(lab.w.cams)
    lab.mover = FakeMover(why="the shoulder is 60.0 C")
    status, reply = lab.handle("/look?base=0", TOKEN)
    assert status == 409 and "shoulder" in reply["error"] and lab.mover.moves == []


def test_mover_rests_after_its_budget_and_needs_a_temperature(monkeypatch):
    from armlab.modes import survey
    m = object.__new__(L.Mover)
    m.moving_s, m.last_move = 0.0, None
    monkeypatch.setattr(survey, "shoulder_temp", lambda: 30.0)
    assert m.ready() is None
    monkeypatch.setattr(survey, "shoulder_temp", lambda: None)
    assert "no shoulder temperature" in m.ready()
    monkeypatch.setattr(survey, "shoulder_temp", lambda: L.SHOULDER_MAX_C + 0.1)
    assert "shoulder" in m.ready()
    monkeypatch.setattr(survey, "shoulder_temp", lambda: 30.0)
    m.moving_s, m.last_move = L.MOVE_BUDGET_S, time.time()
    assert "resting" in m.ready()
    m.last_move = time.time() - L.REST_S - 1                             # rested: a fresh budget
    assert m.ready() is None and m.moving_s == 0.0


def test_hover_checks_its_values_and_passes_refusals_on():
    class M(FakeMover):
        def hover(self, x, y):
            self.moves.append((x, y))
            if x > 500:
                raise ArmError("refused: at that hover the arm is 60 mm above the table")
            return [50.0, 60.0, 70.0, 42.0, 40.0, 5.0]
    lab = _lab()
    assert lab.handle("/hover?x=300&y=0", TOKEN)[0] == 503               # no --lab-motion
    lab.mover = M()
    ax = lab.w.axis
    for bad in ("/hover", "/hover?x=300", "/hover?x=a&y=0", "/hover?x=300&y=0&z=10", "/hover?x=nan&y=0",
                f"/hover?x={ax[0] + 100}&y={ax[1]}", f"/hover?x={ax[0] + 450}&y={ax[1]}"):
        assert lab.handle(bad, TOKEN)[0] == 400, bad
    assert lab.mover.moves == []
    status, reply = lab.handle(f"/hover?x={ax[0] + 320}&y={ax[1]}", TOKEN)
    assert status == 200 and reply["hover"][0] == 50.0 and len(reply["photos"]) == len(lab.w.cams)
    lab.mover = M(why="resting")
    assert lab.handle(f"/hover?x={ax[0] + 320}&y={ax[1]}", TOKEN)[0] == 409 and lab.mover.moves == []


def test_floor_refuses_a_low_move_but_lets_the_arm_rise_from_home():
    m = object.__new__(L.Mover)

    class Check:                                                          # lowest point = the shoulder value
        def gaps(self, q, base):
            return 100.0, float(q[0])
    m.check = Check()
    m._floor_ok([70.0, 0, 0], [90.0, 0, 0], (42, 80), 0.0, "up")         # all above 66
    m._floor_ok([30.0, 0, 0], [90.0, 0, 0], (42, 80), 0.0, "up from home")   # starts low, only rises
    with pytest.raises(ArmError):
        m._floor_ok([90.0, 0, 0], [60.0, 0, 0], (42, 80), 0.0, "across")     # ends at 60
    with pytest.raises(ArmError):
        m._floor_ok([30.0, 0, 0], [20.0, 0, 0], (42, 80), 0.0, "down from home")
