"""The answer spot's arithmetic: python -m pytest study1_find_block/groundtruth/test_answer_spot.py"""
import numpy as np

from answer_spot import agree, answer, combine, fold


def r(x, y, z, yaw, top=54.0, cams=("torre",), px=1.0):
    return {"xyz": np.array([x, y, z]), "yaw_deg": yaw, "above_table_mm": top, "cams": {c: px for c in cams},
            "px": px, "top_corrected": True}


def test_fold_and_combine_across_the_45_degree_wrap():
    assert fold(46.0) == -44.0 and fold(-46.0) == 44.0
    c = combine([r(300, 0, 54, 44.6), r(300.2, 0, 54, -44.8), r(299.8, 0, 54, 44.9)])
    assert abs(c["xyz"][0] - 300.0) < 1e-9 and abs(abs(c["yaw_deg"]) - 44.9) < 1e-9


def test_agree_needs_sideways_height_and_turn():
    a = combine([r(300, 0, 54, 10.0)])
    assert agree(a, combine([r(300.6, 0.6, 54.5, 10.8)]))[0]           # 0.85 mm, 0.5 mm, 0.8 deg
    assert not agree(a, combine([r(301.1, 0, 54, 10.0)]))[0]
    assert not agree(a, combine([r(300, 0, 55.2, 10.0)]))[0]
    assert not agree(a, combine([r(300, 0, 54, 11.2)]))[0]
    assert agree(combine([r(300, 0, 54, 44.8)]), combine([r(300, 0, 54, -44.6)]))[0]   # 0.6 deg across the wrap


def test_answer_is_the_mean_lowered_by_the_offset():
    a, b = combine([r(300, 10, 56, 44.8, top=55.0)]), combine([r(301, 10, 56.4, -44.6, top=55.4)])
    ans = answer(a, b, 3.0)
    assert np.allclose(ans["xyz"], [300.5, 10, 53.2]) and abs(ans["above_table_mm"] - 52.2) < 1e-9
    assert abs(abs(ans["yaw_deg"]) - 44.9) < 1e-9
