"""Tests for search_analysis.py: sign_test(), load() and tex_table().

Run from the repo root:  python -m pytest report/scripts
"""
import json

import pytest

import search_analysis as sa

STRATS = ("original", "patch", "agent")


@pytest.fixture(autouse=True)
def _reset_preview(monkeypatch):
    """load() sets the module-level PREVIEW flag; keep tests independent of each other."""
    monkeypatch.setattr(sa, "PREVIEW", False)


# --------------------------------------------------------------------------- sign_test

def test_sign_test_empty_and_all_ties():
    assert sa.sign_test([]) == 1.0
    assert sa.sign_test([0, 0, 0]) == 1.0


def test_sign_test_single_difference_is_not_significant():
    assert sa.sign_test([1.5]) == 1.0


def test_sign_test_all_one_direction():
    # n=10, k=0 -> 2 * 1 / 2**10
    assert sa.sign_test([1.0] * 10) == pytest.approx(2 / 1024)
    assert sa.sign_test([-1.0] * 10) == pytest.approx(2 / 1024)


def test_sign_test_even_split_caps_at_one():
    assert sa.sign_test([1] * 5 + [-1] * 5) == 1.0


def test_sign_test_nine_to_one():
    # n=10, k=1 -> 2 * (1 + 10) / 1024
    assert sa.sign_test([1] * 9 + [-1]) == pytest.approx(22 / 1024)


def test_sign_test_ties_are_dropped():
    # 8 positive, 2 negative, 5 ties behaves like n=10, k=2 -> 2 * (1 + 10 + 45) / 1024
    diffs = [1] * 8 + [-1] * 2 + [0] * 5
    assert sa.sign_test(diffs) == pytest.approx(112 / 1024)
    assert sa.sign_test(diffs) == sa.sign_test([1] * 8 + [-1] * 2)


def test_sign_test_is_symmetric():
    assert sa.sign_test([1] * 2 + [-1] * 8) == sa.sign_test([1] * 8 + [-1] * 2)


# --------------------------------------------------------------------------- load

def _write_jsonl(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    return str(path)


def _write_spots(path, spots):
    path.write_text(json.dumps({"spots": [{"spot": s, "bearing_deg": b} for s, b in spots]}))
    return str(path)


def _row(spot, what, found=True, correct=True, s=10.0, looks=2):
    return {"spot": spot, "what": what, "found": found, "correct": correct, "total_s": s, "n_looks": looks}


@pytest.fixture
def small_run(tmp_path):
    spots = _write_spots(tmp_path / "spots.json",
                         [("T01", 0), ("T02", 6), ("T03", 12), ("T04", 18), ("T05", 24)])
    no_correct = _row("T01", "original")
    del no_correct["correct"]                                   # found, "correct" field absent
    rows = [
        # T01: a normal placement, then all three strategies find it
        {"spot": "T01", "what": "place", "rc": 0, "landed": [211.0, 211.0, -201.3], "off_mm": 25.1},
        no_correct,
        _row("T01", "patch"),
        _row("T01", "agent"),
        # T02: original "found" a block but the wrong one -> a miss
        {"spot": "T02", "what": "place", "rc": 0, "landed": [190.2, -61.5, -202.4], "off_mm": 27.5},
        _row("T02", "original", found=True, correct=False),
        _row("T02", "patch"),
        _row("T02", "agent"),
        # T03: original did not find anything (not a wrong block)
        _row("T03", "original", found=False, correct=None, s=37.0, looks=7),
        _row("T03", "patch", s=54.9, looks=14),
        _row("T03", "agent", s=35.2, looks=7),
        # T04: skipped at placement, no strategy rows
        {"spot": "T04", "what": "place", "skipped": True},
        # T05: no "original" run
        _row("T05", "patch"),
        _row("T05", "agent"),
    ]
    results = _write_jsonl(tmp_path / "results.jsonl", rows)
    return results, spots


def test_load_wrong_block_counts_as_miss(small_run):
    table, _, _, _ = sa.load(*small_run)
    wrong = table["T02"]["original"]
    assert wrong["ok"] is False
    assert wrong["wrong"] is True


def test_load_not_found_is_a_miss_but_not_wrong(small_run):
    table, _, _, _ = sa.load(*small_run)
    assert table["T03"]["original"]["ok"] is False
    assert table["T03"]["original"]["wrong"] is False


def test_load_found_without_correct_field_counts_as_success(small_run):
    table, _, _, _ = sa.load(*small_run)
    assert table["T01"]["original"]["ok"] is True
    assert table["T01"]["original"]["wrong"] is False


def test_load_keeps_time_and_looks(small_run):
    table, _, _, _ = sa.load(*small_run)
    assert table["T03"]["patch"]["s"] == 54.9
    assert table["T03"]["patch"]["looks"] == 14


def test_load_place_rows_are_not_searches(small_run):
    table, _, _, _ = sa.load(*small_run)
    assert set(table["T01"]) == set(STRATS)
    assert set(table["T02"]) == set(STRATS)


def test_load_skipped_spot_is_left_out_and_reported(small_run, capsys):
    table, _, done, _ = sa.load(*small_run)
    assert "T04" not in table
    assert "T04" not in done
    out = capsys.readouterr().out
    assert "skipped at placement" in out
    assert "1 spot(s): T04" in out


def test_load_spot_missing_a_strategy_is_not_in_paired_comparison(small_run):
    table, sp, done, present = sa.load(*small_run)
    assert "T05" in table                       # its rows were read...
    assert "T05" not in done                    # ...but it has no "original", so it is not compared
    assert done == ["T01", "T02", "T03"]
    assert present == STRATS
    assert set(sp) == {"T01", "T02", "T03", "T04", "T05"}


def test_load_strategy_never_run_is_not_required(tmp_path):
    spots = _write_spots(tmp_path / "spots.json", [("T01", 0), ("T02", 6)])
    rows = [_row(s, st) for s in ("T01", "T02") for st in ("original", "patch")]
    table, _, done, present = sa.load(_write_jsonl(tmp_path / "r.jsonl", rows), spots)
    assert present == ("original", "patch")
    assert done == ["T01", "T02"]


def test_load_preview_flag(tmp_path):
    spots = _write_spots(tmp_path / "spots.json", [("T01", 0)])
    rows = [dict(_row("T01", st), preview=True) for st in STRATS]
    sa.load(_write_jsonl(tmp_path / "preview.jsonl", rows), spots)
    assert sa.PREVIEW is True
    sa.load(_write_jsonl(tmp_path / "real.jsonl", [_row("T01", st) for st in STRATS]), spots)
    assert sa.PREVIEW is False


# --------------------------------------------------------------------------- tex_table

def _table(found, n=24, secs=10.0, looks=2):
    """n spots; strategy st is found on its first found[st] spots."""
    done = [f"T{i + 1:02d}" for i in range(n)]
    table = {}
    for i, s in enumerate(done):
        table[s] = {}
        for st, k in found.items():
            ok = i < k
            table[s][st] = {"ok": ok, "s": secs if ok else 37.0, "looks": looks if ok else 7, "wrong": False}
    return table, done


def _rows(tex):
    return [l for l in tex.splitlines() if l and not l.startswith("%")]


def test_tex_table_one_row_per_strategy_with_found_count():
    table, done = _table({"original": 17, "patch": 24, "agent": 24})
    tex = sa.tex_table(table, done, STRATS)
    rows = _rows(tex)
    assert len(rows) == 3
    assert rows[0].startswith("Original stops & 17/24 &")
    assert rows[1].startswith("Patch (every 6\\textdegree) & 24/24 &")
    assert rows[2].startswith("Agent's strategy & 24/24 &")
    assert all(r.endswith("\\\\") for r in rows)


def test_tex_table_mean_seconds_and_median_looks_cell():
    table, done = _table({"original": 17, "patch": 24, "agent": 24}, secs=10.0, looks=2)
    rows = _rows(sa.tex_table(table, done, STRATS))
    assert "10.0 / 2" in rows[0]


def test_tex_table_nothing_found_shows_dashes():
    table, done = _table({"original": 0, "patch": 24, "agent": 24})
    rows = _rows(sa.tex_table(table, done, STRATS))
    assert rows[0].startswith("Original stops & 0/24 &")
    assert "--" in rows[0].split("&")[-1]


def test_tex_table_mcnemar_comment_compares_against_patch():
    table, done = _table({"original": 17, "patch": 24, "agent": 24})
    tex = sa.tex_table(table, done, STRATS)
    comment = [l for l in tex.splitlines() if l.startswith("% paired McNemar")]
    assert len(comment) == 1
    assert "original vs patch" in comment[0]
    assert "agent vs patch" in comment[0]


def test_tex_table_only_requested_strategies():
    table, done = _table({"original": 17, "patch": 24})
    rows = _rows(sa.tex_table(table, done, ("original", "patch")))
    assert len(rows) == 2


def test_tex_table_preview_adds_banner_row(monkeypatch):
    table, done = _table({"original": 17, "patch": 24, "agent": 24})
    monkeypatch.setattr(sa, "PREVIEW", True)
    rows = _rows(sa.tex_table(table, done, STRATS))
    assert len(rows) == 4
    assert "SIMULATED PREVIEW" in rows[0]
