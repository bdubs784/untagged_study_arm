"""run_search and relocate (SEARCH_TOOLS=1) against a real lab mode server whose moves are faked:
python -m pytest agent_sandbox/mcp_server/test_search_tools.py"""
import json
import os
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "arm", "pi"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "arm", "pi", "tests"))

from server import relocate_tool, run_search_tool, strategy_files   # noqa: E402

TOKEN = "k" * 40


class FakeMover:
    range = (-57.0, 90.0)

    def ready(self):
        return None


class FakeRunner:
    def __init__(self):
        self.calls = []

    def search(self, spec, b):
        self.calls.append(("search", spec, b))
        if os.path.isdir(spec):
            from armlab.modes import grasp as G
            fn = G.load_search(spec)                      # the real load: banned-word scan and next_look
            return {"strategy": "agent", "found": fn([], {}) is None, "looks": []}
        return {"strategy": spec, "found": True, "looks": [{"base": -29.0, "found": True}]}

    def relocate(self, x, y):
        self.calls.append(("relocate", x, y))
        return {"target": [x, y], "landed": [x + 4.0, y, 50.8], "off_mm": 4.0}


def _lab(requests):
    from armlab.modes import lab as L
    from armlab.state import S
    from test_world import make_finger_world
    S.data_dir = tempfile.mkdtemp()
    lab = L.Lab(make_finger_world(), TOKEN, tempfile.mkdtemp(), time.time() + 60, mover=FakeMover(),
                runner=FakeRunner())
    srv = L.serve(lab, "127.0.0.1", 0)
    threading.Thread(target=lambda: [srv.handle_request() for _ in range(requests)], daemon=True).start()
    return f"http://127.0.0.1:{srv.server_address[1]}", srv, lab


def test_builtin_search_and_relocate_save_their_records():
    url, srv, lab = _lab(2)
    data = tempfile.mkdtemp()
    got = run_search_tool("patch", -5, url, TOKEN, data, tempfile.mkdtemp())
    assert got["found"] and lab.runner.calls[0] == ("search", "patch", -5.0)
    assert json.load(open(got["record_file"]))["strategy"] == "patch"
    got = relocate_tool(250, -100, url, TOKEN, data)
    assert got["off_mm"] == 4.0 and os.path.exists(got["record_file"])
    srv.server_close()


def test_mine_posts_the_agents_files_and_lab_loads_them():
    url, srv, lab = _lab(2)
    code = tempfile.mkdtemp()
    open(os.path.join(code, "search_strategy.py"), "w").write(
        "from helper import nothing\n\ndef next_look(history, info):\n    return nothing()\n")
    open(os.path.join(code, "helper.py"), "w").write("def nothing():\n    return None\n")
    open(os.path.join(code, "notes.md"), "w").write("not sent")
    assert set(strategy_files(code)) == {"search_strategy.py", "helper.py"}
    got = run_search_tool("mine", 0, url, TOKEN, tempfile.mkdtemp(), code)
    assert got.get("found") is True, got
    open(os.path.join(code, "helper.py"), "w").write("import socket\ndef nothing():\n    return None\n")
    got = run_search_tool("mine", 0, url, TOKEN, tempfile.mkdtemp(), code)
    assert "error" in got and "refused" in got["error"]
    srv.server_close()


def test_local_refusals_need_no_lab():
    assert "error" in run_search_tool("best", 0, "http://127.0.0.1:9", TOKEN, tempfile.mkdtemp(), tempfile.mkdtemp())
    assert "no search_strategy.py" in run_search_tool("mine", 0, "http://127.0.0.1:9", TOKEN, tempfile.mkdtemp(),
                                                      tempfile.mkdtemp())["error"]
    assert "not reachable" in relocate_tool(250, 0, "http://127.0.0.1:9", TOKEN, tempfile.mkdtemp())["error"]
