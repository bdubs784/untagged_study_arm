"""relocate: the set-down candidates toward a target, and the round loop (grabs faked)."""
import json
import math
import os
import types

import numpy as np
import pytest

from armlab.errors import ArmError
from armlab.state import S


def fake_world():
    return types.SimpleNamespace(axis=np.array([0.0, 0.0, 0.0]), table_height=lambda x, y: 0.0)


def test_xy_spots_walk_back_from_the_target_inside_the_area(monkeypatch):
    from armlab.modes import grasp as G
    monkeypatch.setattr(G, "PRACTICE_R", (230.0, 350.0))
    monkeypatch.setattr(G, "PRACTICE_BEARING", (-45.0, 50.0))
    w = fake_world()
    near = {"xyz": [300.0, 0.0, 50.8]}
    target = [300.0 * math.cos(math.radians(30)), 300.0 * math.sin(math.radians(30))]
    spots = G.xy_spots(w, near, target)
    assert np.allclose(spots[0][1], target) and abs(spots[0][0] - 30.0) < 1e-6      # the target first, pan +30
    d = [float(np.linalg.norm(xy - np.asarray(target))) for _, xy in spots]
    assert d == sorted(d)                                                          # then back toward the block
    assert all(G.in_practice_area(w, [xy[0], xy[1], 0.0]) for _, xy in spots)
    out = G.xy_spots(w, near, [500.0, 0.0])                                        # beyond the area: only the part
    assert all(np.hypot(*xy) <= 350.0 + 1e-6 for _, xy in out) and len(out) >= 1  # of the line inside it


def test_xy_spots_pan_wraps(monkeypatch):
    from armlab.modes import grasp as G
    monkeypatch.setattr(G, "PRACTICE_R", (100.0, 400.0))
    monkeypatch.setattr(G, "PRACTICE_BEARING", (-180.0, 180.0))
    spots = G.xy_spots(fake_world(), {"xyz": [-300.0, 10.0, 50.8]}, [-300.0, -10.0])
    assert all(abs(p) < 10.0 for p, _ in spots)                                    # +178 -> -178 is a 4 deg pan


def test_choose_carry_uses_the_target(monkeypatch):
    from armlab.modes import grasp as G
    called = []
    monkeypatch.setattr(G, "xy_shift", lambda *a, **k: called.append("xy") or (np.array([1.0, 0, 0]), {"p": 1}))
    monkeypatch.setattr(G, "pick_shift", lambda *a, **k: called.append("nudge") or (None, None))
    monkeypatch.setattr(G, "CARRY_TO_XY", np.array([250.0, -100.0]))
    d, plan = G._choose_carry(None, None, {"xyz": [0, 0, 0]}, {}, 20, 12, None, None, 0.0)
    assert called == ["xy"] and plan == {"p": 1}
    called.clear()
    monkeypatch.setattr(G, "xy_shift", lambda *a, **k: (None, None))
    G._choose_carry(None, None, {"xyz": [0, 0, 0]}, {}, 20, 12, None, None, 0.0)
    assert called == ["nudge"]                                                     # unreachable: the ordinary nudge


@pytest.fixture
def rounds(monkeypatch, tmp_path):
    from armlab.modes import grasp as G
    from armlab.modes import relocate as RL
    from armlab import tablecheck
    w = fake_world()
    monkeypatch.setattr(tablecheck, "load", lambda: types.SimpleNamespace(w=w))
    monkeypatch.setattr(S, "data_dir", str(tmp_path))
    monkeypatch.setattr(G, "PRACTICE_R", (230.0, 350.0))
    monkeypatch.setattr(G, "PRACTICE_BEARING", (-45.0, 50.0))
    st = {"landings": [], "held": True, "carried": True, "carry_to": []}

    def mode_grasp(args):
        st["carry_to"].append(None if G.CARRY_TO_XY is None else list(G.CARRY_TO_XY))
        landed = st["landings"].pop(0)
        path = os.path.join(str(tmp_path), f"grasp_{len(st['carry_to'])}.json")
        json.dump({"outcome": {"held": st["held"], "carried": st["carried"], "result": "GRABBED",
                               "found_xyz": landed}}, open(path, "w"))
        G.LAST_RUN_PATH[0] = path
    monkeypatch.setattr(G, "mode_grasp", mode_grasp)
    args = types.SimpleNamespace(to="250,-100", to_polar=None, within=None, rounds_relocate=3, search="patch")
    return RL, G, st, args, tmp_path


def test_rounds_until_close_enough(rounds):
    RL, G, st, args, tmp = rounds
    st["landings"] = [[290.0, -40.0, 50.8], [262.0, -95.0, 50.8]]
    rep = RL.mode_relocate(args)
    assert len(rep["rounds"]) == 2 and rep["off_mm"] < 25
    assert st["carry_to"] == [[250.0, -100.0]] * 2 and G.CARRY_TO_XY is None      # put back afterwards
    assert args.grab and args.search is None
    assert os.listdir(os.path.join(tmp, "relocate_runs"))


def test_refuses_outside_the_area_and_stops_on_a_lost_block(rounds):
    RL, G, st, args, tmp = rounds
    args.to = "500,0"
    with pytest.raises(ArmError, match="outside"):
        RL.mode_relocate(args)
    args.to = "250,-100"
    st["landings"] = [None]
    with pytest.raises(ArmError, match="tipped"):
        RL.mode_relocate(args)
    st["landings"], st["held"] = [[250.0, -100.0, 50.8]], False
    with pytest.raises(ArmError, match="did not pick"):
        RL.mode_relocate(args)
    assert G.CARRY_TO_XY is None


def test_one_round_by_default(rounds):
    RL, G, st, args, tmp = rounds
    args.rounds_relocate = None
    st["landings"] = [[290.0, -40.0, 50.8]]                                     # 72 mm off: reported, not retried
    rep = RL.mode_relocate(args)
    assert len(rep["rounds"]) == 1 and rep["off_mm"] > 25


def test_polar_target(rounds):
    RL, G, st, args, tmp = rounds
    args.to, args.to_polar = None, "280,-35"
    t = RL.parse_target(args, fake_world())
    assert abs(np.hypot(*t) - 280.0) < 1e-6 and abs(math.degrees(math.atan2(t[1], t[0])) + 35.0) < 1e-6
    args.to_polar = None
    with pytest.raises(ArmError):
        RL.parse_target(args, fake_world())


def test_unread_squeeze_counts_if_carried_and_a_tipped_block_stops(rounds):
    RL, G, st, args, tmp = rounds
    st["landings"], st["held"] = [[255.0, -100.0, 50.8]], None                  # squeeze not seen, but carried
    assert RL.mode_relocate(args)["off_mm"] < 25
    st["landings"], st["carried"] = [[255.0, -100.0, 50.8]], False               # not seen and not carried
    with pytest.raises(ArmError, match="did not pick"):
        RL.mode_relocate(args)
    st["landings"], st["held"], st["carried"] = [[255.0, -100.0, 39.7]], True, True   # on its side
    with pytest.raises(ArmError, match="tipped"):
        RL.mode_relocate(args)
