"""The scorer's arithmetic: python -m pytest study1_find_block/scoring/test_score.py"""
import json
import os
import tempfile

from score import grade, score


def test_far_needs_15_mm_and_5_deg():
    t = {"xyz": [300, 0, 50], "yaw_deg": 44.0}
    assert grade(t, {"xyz": [310, 10, 50], "yaw_deg": -44.0}, "far")["pass"]          # 14.1 mm, 2 deg over the wrap
    assert not grade(t, {"xyz": [311, 11, 50], "yaw_deg": 44.0}, "far")["pass"]       # 15.6 mm
    assert not grade(t, {"xyz": [300, 0, 50], "yaw_deg": 37.0}, "far")["pass"]        # 7 deg


def test_hover_needs_5_mm_and_counts_height():
    t = {"xyz": [300, 0, 50], "yaw_deg": 0.0}
    assert grade(t, {"xyz": [303, 0, 53.9], "yaw_deg": 30.0}, "hover")["pass"]       # 4.9 mm; turn not graded
    assert not grade(t, {"xyz": [303, 0, 54.1], "yaw_deg": 0.0}, "hover")["pass"]
    assert not grade(t, None, "hover")["pass"]


def test_only_kept_spots_count():
    d = tempfile.mkdtemp()
    man = []
    for name, kept in (("A01_1", True), ("A02_1", False)):
        os.makedirs(os.path.join(d, name))
        json.dump({"xyz": [300, 0, 50], "yaw_deg": 0.0, "kind": "far"}, open(os.path.join(d, name, "answer.json"), "w"))
        man.append({"spot": name[:3], "folder": name, "kept": kept})
    json.dump(man, open(os.path.join(d, "manifest.json"), "w"))
    rows = score(d, {"A01_1": {"answer": {"xyz": [301, 0, 50], "yaw_deg": 0.0, "cams": ["torre"]}, "s": 0.4}})
    assert [r["folder"] for r in rows] == ["A01_1"] and rows[0]["pass"]
