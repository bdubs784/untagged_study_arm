"""search_eval.py end to end against a fake arm.py (writes run files like the real modes): records, the
found-the-right-block check, stopping on a failure, and carrying on where it stopped.
    python -m pytest -q study2_search/eval/test_search_eval.py"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))

FAKE_ARM = r'''
import json, os, sys, time
argv = sys.argv[1:]
mode = argv[0]
data = argv[argv.index("--data") + 1]
cfg = json.load(open(os.path.join(data, "fake.json")))
stamp = time.strftime("%Y%m%d_%H%M%S") + str(time.time_ns() % 10**6)
if mode == "relocate":
    x, y = (float(v) for v in argv[argv.index("--to") + 1].split(","))
    os.makedirs(os.path.join(data, "relocate_runs"), exist_ok=True)
    json.dump({"target": [x, y], "landed": [x + 3, y, 50.8], "off_mm": 3.0},
              open(os.path.join(data, "relocate_runs", f"relocate_{stamp}.json"), "w"))
    sys.exit(0)
label = argv[argv.index("--label") + 1]
spot, strat = label.split()
if cfg.get("fail") == label:
    cfg["fail"] = None
    json.dump(cfg, open(os.path.join(data, "fake.json"), "w"))
    sys.exit(3)
found = strat != "original" or spot != "T02"
wrong = cfg.get("wrong") == label
os.makedirs(os.path.join(data, "search_runs"), exist_ok=True)
xyz = None
if found:
    r = [s for s in json.load(open(cfg["spots"]))["spots"] if s["spot"] == spot][0]
    xyz = [r["x"] + (200 if wrong else 5), r["y"], 50.8]
json.dump({"strategy": strat, "found": found, "from_home": False, "total_s": 10.0, "n_looks": 4, "xyz": xyz},
          open(os.path.join(data, "search_runs", f"search_{stamp}.json"), "w"))
'''


def setup(tmp):
    spots = {"seed": 7, "spots": [{"spot": f"T0{i}", "x": 250.0 + i, "y": -50.0 * i, "r_mm": 280, "bearing_deg": -10}
                                  for i in (1, 2)]}
    sp = os.path.join(tmp, "spots.json")
    json.dump(spots, open(sp, "w"))
    arm = os.path.join(tmp, "arm.py")
    open(arm, "w").write(FAKE_ARM)
    data = os.path.join(tmp, "data")
    os.makedirs(data)
    return sp, arm, data


def run(sp, arm, data, *extra):
    return subprocess.run([sys.executable, os.path.join(HERE, "search_eval.py"), "--spots", sp, "--arm", arm,
                           "--data", data, *extra], capture_output=True, text=True)


def rows(data):
    return [json.loads(l) for l in open(os.path.join(data, "search_eval", "results.jsonl"))]


def test_stops_on_failure_then_resumes_and_checks_the_block():
    tmp = tempfile.mkdtemp()
    sp, arm, data = setup(tmp)
    json.dump({"spots": sp, "fail": "T02 patch", "wrong": "T01 agent"}, open(os.path.join(data, "fake.json"), "w"))
    agent = os.path.join(tmp, "agent")
    os.makedirs(agent)
    r = run(sp, arm, data, "--agent", agent)
    assert r.returncode != 0 and "Stopped" in r.stderr
    first = rows(data)
    assert ("T01", "relocate") in [(x["spot"], x["what"]) for x in first]
    r = run(sp, arm, data, "--agent", agent)                     # carries on: no step done twice
    assert r.returncode == 0, r.stderr
    got = rows(data)
    keys = [(x["spot"], x["what"]) for x in got if x["rc"] == 0]
    assert len(keys) == len(set(keys)) == 8                      # 2 relocates + 2 x 3 searches
    by = {(x["spot"], x["what"]): x for x in got if x["rc"] == 0}
    assert by[("T01", "agent")]["found"] and by[("T01", "agent")]["correct"] is False     # found the wrong place
    assert by[("T01", "patch")]["correct"] is True
    assert by[("T02", "original")]["found"] is False and by[("T02", "original")]["correct"] is None
    assert sum(1 for x in got if x["what"] == "relocate" and x["spot"] == "T02") == 1


def test_baseline_only_needs_no_agent():
    tmp = tempfile.mkdtemp()
    sp, arm, data = setup(tmp)
    json.dump({"spots": sp}, open(os.path.join(data, "fake.json"), "w"))
    assert run(sp, arm, data).returncode != 0                    # agent asked for by default, none given
    r = run(sp, arm, data, "--strategies", "original,patch")
    assert r.returncode == 0, r.stderr
    assert sorted({x["what"] for x in rows(data)}) == ["original", "patch", "relocate"]


def test_hand_placement_checks_then_searches():
    tmp = tempfile.mkdtemp()
    sp, arm, data = setup(tmp)
    json.dump({"spots": sp}, open(os.path.join(data, "fake.json"), "w"))
    r = subprocess.run([sys.executable, os.path.join(HERE, "search_eval.py"), "--spots", sp, "--arm", arm, "--data", data,
                        "--strategies", "original,patch", "--hand"], input="\ns\n", capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    got = rows(data)
    assert not any(x["what"] == "relocate" for x in got)
    place = {x["spot"]: x for x in got if x["what"] == "place"}
    assert place["T01"]["off_mm"] == 5.0 and place["T02"]["skipped"]                # T01 checked, T02 skipped
    assert sorted(x["what"] for x in got if x["spot"] == "T01") == ["original", "patch", "place"]
    assert all(x["correct"] for x in got if x["spot"] == "T01" and x["what"] != "place")
    assert not any(x["spot"] == "T02" and x["what"] in ("original", "patch") for x in got)
