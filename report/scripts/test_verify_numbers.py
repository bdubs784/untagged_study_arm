"""verify_numbers.py must import and run with no data at all (CI has none): every line it cannot check is SKIPPED."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verify_numbers as vn  # noqa: E402


def test_compare_uses_the_papers_precision():
    assert vn.compare("19.9", 19.94)[0]
    assert not vn.compare("19.9", 20.0)[0]
    assert vn.compare("0.007", 0.0066)[0]
    assert vn.compare("0.016", 0.015625)[0]
    assert vn.compare("-23", -23.2)[0]
    assert vn.compare("17/24", "17/24")[0]
    assert not vn.compare("17/24", "18/24")[0]


def test_about_numbers_use_a_tolerance():
    assert vn.compare("37", 37.48, tol=1.0)[0]
    assert not vn.compare("37", 39.0, tol=1.0)[0]


def test_runs_without_the_data(tmp_path, capsys):
    missing = str(tmp_path / "not_here")
    code = vn.main(["--data", missing, "--replay", missing, "--transcripts", missing])
    out = capsys.readouterr().out
    assert code == 0
    assert "SKIPPED (no data)" in out
    assert " 0 MISMATCH, " in out and out.rstrip().endswith("0 ERROR")
