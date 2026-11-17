"""--locator and the switches that go with it (modes/grasp.py). The flag off must change nothing."""
import os
import tempfile

import numpy as np
import pytest

from armlab.errors import ArmError
from armlab.state import S
from test_world import make_finger_world


def _sighting(w, joints, base, yaw=17.0):
    from armlab import cube as cubemod
    true = np.array([360.0, 10.0, w.table_height(360.0, 10.0) + cubemod.CUBE_MM, np.radians(yaw)])
    X = cubemod._corners(true)
    return [("torre", 7, w.project("torre", X, joints, base))]


def _boom(*a, **k):
    raise AssertionError("must not be called with --locator tag")


@pytest.fixture
def tag_only(monkeypatch):
    """--locator tag, and anything only the untagged path may touch blows up."""
    from armlab.modes import grasp as G
    monkeypatch.setattr(S, "locator", "tag")
    for name in ("camera_image", "load_agent", "_pause_cams"):
        monkeypatch.setattr(G, name, _boom)
    return G


def test_flag_off_locate_block_is_exactly_cube_locate(tag_only):
    from armlab import cube as cubemod
    G = tag_only
    w = make_finger_world()
    a = [120.0, 70.0, 60.0, 42.0, 80.0, 10.0]
    seen = _sighting(w, a[:4], a[5])
    for dq in (None, np.array([0.5, -0.3, 0.2, 0.0, 0.1])):
        want = cubemod.locate(w, seen, a[:4], a[5], base_offset=0.3, grip=a[4], dq=dq)
        got = G.locate_block(w, seen, a, 0.3, dq, cams=("torre",), hover=True)
        assert set(got) == set(want)
        for k in want:
            if isinstance(want[k], np.ndarray):
                assert np.array_equal(got[k], want[k])
            else:
                assert got[k] == want[k]
    assert G.locate_block(w, [], a, 0.0, None) is None


def test_flag_off_find_cube_and_hand_rel_never_touch_the_agent(tag_only, monkeypatch):
    G = tag_only
    w = make_finger_world()
    a = [120.0, 70.0, 60.0, 42.0, 80.0, 10.0]
    seen = _sighting(w, a[:4], a[5])
    monkeypatch.setattr(G, "arm_angles", lambda: a)
    monkeypatch.setattr(G, "sightings_now", lambda: seen)
    monkeypatch.setattr(w, "fit_base_offset", lambda *x: (0.0, 1.0))
    for block in (True, False):                          # block=False still locates with the flag off
        assert G.find_cube(w, block=block)[3] is not None
    monkeypatch.setattr(S, "hand_rel", True, raising=False)
    assert G.hand_rel(w, a, 0.0, seen) is None           # the gripper camera doesn't see it: as before


def test_flag_off_close_seen_is_gripper_sees(tag_only):
    G = tag_only
    for seen in ([], [("torre", 7, None)], [("gripper", 7, None)], [("gripper", 9, None)]):
        assert G.close_seen({"cams": {"gripper": 2.0}}, seen) == G.gripper_sees(seen)


def test_hunt_off_and_no_blind_in_look_close(monkeypatch):
    from armlab.cube import BlockFilter
    from armlab.modes import grasp as G
    hunted = []
    monkeypatch.setattr(G, "look_up_close", lambda w, cube: (None, np.zeros(5)))
    monkeypatch.setattr(G, "back_off_look", lambda *a: None)
    monkeypatch.setattr(G, "hunt_for_tag", lambda *a, **k: hunted.append(1))

    def sure():
        f = BlockFilter()
        f.see({"xyz": np.array([300.0, 0.0, 50.0]), "yaw_deg": 0.0, "cams": {"torre": 1.0}})   # +-2 mm: sure
        return f
    monkeypatch.setattr(S, "hunt_wrist", "both")
    monkeypatch.setattr(S, "no_blind", False)
    near, _ = G.look_close(None, None, None, {}, {}, sure(), 20.0)
    assert hunted == [1] and near is not None            # as before: hunted, then went on the filter
    monkeypatch.setattr(S, "hunt_wrist", "off")
    G.look_close(None, None, None, {}, {}, sure(), 20.0)
    assert hunted == [1]                                 # --hunt off: no hunt
    monkeypatch.setattr(S, "no_blind", True)
    near, _ = G.look_close(None, None, None, {}, {}, sure(), 20.0)
    assert near is None                                  # --no-blind: not on the filter, however sure


def test_no_watch(monkeypatch):
    from armlab.modes import grasp as G
    for hand_rel, no_watch, want in ((False, False, False), (True, False, True), (True, True, False)):
        monkeypatch.setattr(S, "hand_rel", hand_rel, raising=False)
        monkeypatch.setattr(S, "no_watch", no_watch)
        assert G.watch_in() == want


def test_height_off():
    from armlab.cube import CUBE_MM
    from armlab.modes import grasp as G
    assert G.height_off({"above_table_mm": CUBE_MM + 11.9}) is None
    assert G.height_off({"above_table_mm": CUBE_MM - 12.1}) is not None


def _agent_dir(src):
    d = tempfile.mkdtemp()
    open(os.path.join(d, "find_block.py"), "w").write(src)
    return d


def test_agent_scan_refuses_banned_words_and_compiled_files(monkeypatch):
    from armlab.modes import grasp as G
    monkeypatch.setattr(G, "_AGENT", {})
    clean = _agent_dir("def find_block(images, pose, world):\n    return None\n")
    assert G.agent_scan(clean) == [] and callable(G.load_agent(clean))
    for bad in ("import socket", "x = Eval('1')", "from urllib import request  # http", "import importlib",
                "subprocess.run(['ls'])", "cv2.VideoCapture(0)", "__import__('os')", "exec('1')"):
        d = _agent_dir("def find_block(images, pose, world):\n    return None\n" + bad + "\n")
        with pytest.raises(ArmError):
            G.load_agent(d)
    d = _agent_dir("def find_block(images, pose, world):\n    return None\n")
    os.makedirs(os.path.join(d, "sub"))
    open(os.path.join(d, "sub", "helper.py"), "w").write("import socket\n")      # helpers are scanned too
    with pytest.raises(ArmError):
        G.load_agent(d)
    d = _agent_dir("def find_block(images, pose, world):\n    return None\n")
    open(os.path.join(d, "helper.pyc"), "wb").write(b"\0")
    with pytest.raises(ArmError):
        G.load_agent(d)
    with pytest.raises(ArmError):
        G.load_agent(tempfile.mkdtemp())                 # no find_block.py


def test_untagged_needs_every_switch(monkeypatch):
    from armlab.modes import grasp as G
    monkeypatch.setattr(G, "load_agent", lambda *a: None)
    monkeypatch.setattr(S, "locator", "untagged")
    on = dict(hunt_wrist="off", no_blind=True, no_watch=True, hand_rel=True, height_stop=True, pause_hover=False)
    for k, v in on.items():
        monkeypatch.setattr(S, k, v, raising=False)
    G.untagged_ready()
    for k, bad in (("hunt_wrist", "both"), ("no_blind", False), ("no_watch", False), ("hand_rel", False),
                   ("height_stop", False), ("pause_hover", True)):
        monkeypatch.setattr(S, k, bad, raising=False)
        with pytest.raises(ArmError):
            G.untagged_ready()
        monkeypatch.setattr(S, k, on[k])
    monkeypatch.setattr(S, "locator", "tag")
    monkeypatch.setattr(S, "hunt_wrist", "both")
    G.untagged_ready()                                   # the flag off asks for nothing


@pytest.fixture
def untagged(monkeypatch):
    """--locator untagged with a stand-in find_block and cameras."""
    from armlab.modes import grasp as G
    monkeypatch.setattr(S, "locator", "untagged")
    state = {"answer": None, "pauses": [], "calls": []}

    def fn(images, pose, world):
        state["calls"].append((sorted(images), pose))
        a = state["answer"]
        if isinstance(a, Exception):
            raise a
        return a
    monkeypatch.setattr(G, "load_agent", lambda *a: fn)
    monkeypatch.setattr(G, "camera_image", lambda cam, after: None if cam in state.get("stale", ()) else np.zeros((4, 4, 3), np.uint8))
    monkeypatch.setattr(G, "_pause_cams", lambda cams, secs=60.0: state["pauses"].append(tuple(cams)))
    G.AGENT_CALLS.clear()
    return G, state


def test_untagged_fills_the_block_and_checks_the_answer(untagged):
    G, st = untagged
    w = make_finger_world()
    a = [120.0, 70.0, 60.0, 42.0, 80.0, 10.0]
    top = w.table_height(300.0, 5.0) + 50.0
    st["answer"] = {"xyz": [300.0, 5.0, top], "yaw_deg": 12.0, "cams": ["torre", "gripper"]}
    c = G.locate_block(w, [], a, 0.4, np.array([1.0, 0.0, 0.0, 0.0, 0.0]))
    assert np.allclose(c["xyz"], [300.0, 5.0, top]) and abs(c["above_table_mm"] - 50.0) < 1e-9
    assert c["px"] == 2.0 and c["cams"] == {"torre": 2.0, "gripper": 2.0} and c["tops"] == {}
    imgs, pose = st["calls"][-1]
    assert imgs == sorted(w.cams) and pose["base_offset"] == 0.4 and pose["slack"] == [1.0, 0.0, 0.0, 0.0, 0.0]
    assert pose["joints"] == a[:4] and pose["grip"] == a[4] and pose["base"] == a[5]
    for bad in ({"xyz": [1, 2], "yaw_deg": 0.0, "cams": ["torre"]},              # not 3 numbers
                {"xyz": [300, 5, np.nan], "yaw_deg": 0.0, "cams": ["torre"]},
                {"xyz": [300, 5, top], "yaw_deg": 60.0, "cams": ["torre"]},        # not folded
                {"xyz": [300, 5, top], "yaw_deg": 0.0, "cams": []},
                {"xyz": [300, 5, top], "yaw_deg": 0.0, "cams": ["webcam"]},        # a camera it wasn't given
                {"yaw_deg": 0.0}, "nonsense", None, RuntimeError("boom")):
        st["answer"] = bad
        assert G.locate_block(w, [], a, 0.0, None) is None
    assert len(G.AGENT_CALLS) == 10 and all("why" in r for r in G.AGENT_CALLS)


def test_untagged_only_fresh_pictures_and_the_gripper_pause(untagged):
    G, st = untagged
    w = make_finger_world()
    a = [120.0, 70.0, 60.0, 42.0, 80.0, 10.0]
    st["answer"] = {"xyz": [300.0, 5.0, 50.0], "yaw_deg": 0.0, "cams": ["gripper"]}
    st["stale"] = ("torre",)
    G.locate_block(w, [], a, 0.0, None, hover=True)
    assert st["calls"][-1][0] == ["gripper"]             # the stale camera's picture is left out
    assert st["pauses"] == [("gripper",), ()]           # paused while it ran at the hover, then resumed
    G.locate_block(w, [], a, 0.0, None)                  # not at the hover: no pause
    assert st["pauses"] == [("gripper",), ()]
    st["answer"] = RuntimeError("boom")
    G.locate_block(w, [], a, 0.0, None, hover=True)
    assert st["pauses"][-1] == ()                        # resumed even when it raised
    st["stale"] = ("torre", "gripper")
    n = len(st["calls"])
    assert G.locate_block(w, [], a, 0.0, None) is None and len(st["calls"]) == n   # nothing fresh: not called


def test_untagged_close_look_needs_the_gripper_in_its_cams(untagged):
    G, st = untagged
    assert not G.close_seen({"cams": {"torre": 2.0}}, [("gripper", 7, None)])     # a tag sighting doesn't count
    assert G.close_seen({"cams": {"gripper": 2.0}}, [])
    assert not G.close_seen(None, [])


def test_untagged_hand_rel_is_gripper_only_without_slack(untagged, monkeypatch):
    G, st = untagged
    w = make_finger_world()
    a = [120.0, 70.0, 60.0, 42.0, 80.0, 10.0]
    monkeypatch.setattr(S, "hand_rel", True, raising=False)
    st["answer"] = {"xyz": [300.0, 5.0, 50.0], "yaw_deg": 0.0, "cams": ["gripper"]}
    c = G.hand_rel(w, a, 0.0, [])                        # no tag sightings at all: still asks find_block
    assert c is not None and c["close"] and st["calls"][-1][0] == ["gripper"] and st["calls"][-1][1]["slack"] is None


def test_untagged_search_looks_with_find_block_at_the_stops_only(monkeypatch):
    """--locator untagged: the same search poses and still stops, find_block (base cameras: the gripper is paused)
    at each; no moving sweeps, which only watch for tag 7."""
    import types
    from armlab import hardware
    from armlab.modes import grasp as G
    from armlab.modes import survey
    base = {"b": 0.0, "goal": 0.0}

    def base_angle():
        b = base["b"]
        base["b"] += max(-1.0, min(1.0, base["goal"] - b))
        return b
    calls, looks = [], []

    def http_json(url, tries=3):
        if "/setall" in url:
            base["goal"] = float(url.split(",,,,,")[1].split("&")[0])
        calls.append(url)
        return {"ok": 1}

    def find_cube(w, cams=None, dq=None, block=True):
        looks.append((base["b"], cams))
        return None, 0.0, 1.0, ({"xyz": np.zeros(3)} if base["b"] < -10 else None), []
    monkeypatch.setattr(S, "locator", "untagged")
    monkeypatch.setattr(hardware, "base_angle", base_angle)
    monkeypatch.setattr(hardware, "http_json", http_json)
    monkeypatch.setattr(hardware, "arm_stop", lambda: base.update(goal=base["b"]) or True)
    monkeypatch.setattr(G, "arm_angles", lambda: [100.0, 60.0, 60.0, 42.0, 80.0, base["b"]])
    monkeypatch.setattr(G, "sightings_now", lambda: [])
    monkeypatch.setattr(G, "wait_fresh", lambda after, secs=1.2, cams=None: None)
    monkeypatch.setattr(G, "move_to", lambda q, zone, speed=None, slow_finish=False: calls.append(("arm", list(q))))
    monkeypatch.setattr(G, "move_base", lambda t, fb=True, closed=None, settle=True: base.update(b=t, goal=t))
    monkeypatch.setattr(survey, "set_hand", lambda roll=None, grip=None, secs=0.8, wait=True: None)
    monkeypatch.setattr(G.time, "sleep", lambda s: None)
    monkeypatch.setattr(G, "find_cube", find_cube)
    monkeypatch.setattr(S, "base_speed_cmd", True)
    monkeypatch.setattr(G, "search_stops", lambda w: [30.0, -15.0])
    monkeypatch.setattr(G, "LAST_BLOCK", {})
    zone = types.SimpleNamespace(contains=lambda q: True, path_ok=lambda a, b: True)
    check = types.SimpleNamespace(gaps=lambda q, b: (100.0, 110.0))
    assert G.search(None, zone, check, 10.0) is not None
    assert looks[0][1] is None                                   # at the search pose, before the pause: every camera
    assert [c for _, c in looks[1:]] == [G.BASE_CAMS]            # the nearer stop (-15) first, and it's there
    sweeps = [float(c.split(",,,,,")[1].split("&")[0]) for c in calls if isinstance(c, str) and "/setall" in c]
    assert sweeps == [-15.0]
    monkeypatch.setattr(G, "find_cube", lambda w, cams=None, dq=None, block=True: (None, 0.0, 1.0, None, []))
    base.update(b=0.0, goal=0.0)
    calls.clear()
    assert G.search(None, zone, check, 10.0) is None
    sweeps = [float(c.split(",,,,,")[1].split("&")[0]) for c in calls if isinstance(c, str) and "/setall" in c]
    assert sweeps[:2] == [-15.0, 30.0]                           # the stops first, then still looks over the whole range
    looked = sorted(set(sweeps) | {0.0})
    lo, hi = G.BASE_RANGE if hasattr(G, "BASE_RANGE") else __import__("armlab.grasp", fromlist=["x"]).BASE_RANGE
    assert looked[0] <= lo + G.UNTAGGED_STEP_DEG and looked[-1] >= hi - G.UNTAGGED_STEP_DEG
    assert max(np.diff(looked)) <= G.UNTAGGED_STEP_DEG + 1e-6    # no gap wider than one step
    assert len(sweeps) == len(set(sweeps))                       # each angle looked from once
