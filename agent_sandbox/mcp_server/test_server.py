"""The photo tool against a real lab mode server (with a fake camera): python -m pytest agent_sandbox/mcp_server/test_server.py"""
import json
import os
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "arm", "pi"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "arm", "pi", "tests"))

from server import photo_tool                            # noqa: E402

TOKEN = "k" * 40


def _lab(requests=3):
    from armlab.modes import lab as L
    from test_world import make_finger_world

    def photo(w, cam):
        return b"\xff\xd8pic", {"joints": [1.0, 2.0, 3.0, 4.0], "grip": 80.0, "base": 5.0, "base_offset": 0.2,
                                "slack": None, "table_fit_px": 9.0, "slack_tags": 1}, 1.0
    lab = L.Lab(make_finger_world(), TOKEN, tempfile.mkdtemp(), time.time() + 60, photo=photo)
    srv = L.serve(lab, "127.0.0.1", 0)
    threading.Thread(target=lambda: [srv.handle_request() for _ in range(requests)], daemon=True).start()
    return f"http://127.0.0.1:{srv.server_address[1]}", srv, lab


def test_photo_saves_the_picture_and_the_find_block_pose():
    url, srv, _ = _lab()
    data = tempfile.mkdtemp()
    got = photo_tool("gripper", url, TOKEN, data)
    assert open(got["image"], "rb").read() == b"\xff\xd8pic"
    saved = json.load(open(got["pose_file"]))
    assert set(saved["pose"]) == {"joints", "grip", "base", "base_offset", "slack"}     # nothing extra
    assert got["pose"]["base"] == 5.0 and "jpg_b64" not in got
    bad = photo_tool("kitchen", url, TOKEN, data)
    assert "error" in bad and len(os.listdir(data)) == 2
    assert "error" in photo_tool("torre", url, "wrong" * 10, data)
    srv.server_close()


def test_lab_mode_down_is_an_error_not_a_crash():
    assert "error" in photo_tool("torre", "http://127.0.0.1:9", TOKEN, tempfile.mkdtemp())


def test_look_saves_every_camera_and_passes_refusals_through():
    from server import look_tool
    url, srv, lab_obj = _lab(requests=3)
    data = tempfile.mkdtemp()
    assert "error" in look_tool(10.0, url, TOKEN, data)                 # motion off: refused, nothing saved
    assert os.listdir(data) == []

    class M:
        range = (-57.0, 90.0)

        def ready(self):
            return None

        def look(self, b):
            pass
    lab_obj.mover = M()
    got = look_tool(10.0, url, TOKEN, data)
    n = len(lab_obj.w.cams)                                             # every camera in the world
    assert got["base"] == 10.0 and len(got["photos"]) == n and len(os.listdir(data)) == 2 * n
    assert "error" in look_tool(120.0, url, TOKEN, data)                # out of range
    srv.server_close()


def test_hover_saves_every_camera_and_passes_refusals_through():
    from server import hover_tool
    url, srv, lab_obj = _lab(requests=2)

    class M:
        range = (-57.0, 90.0)

        def ready(self):
            return None

        def hover(self, x, y):
            return [50.0, 60.0, 70.0, 42.0, 40.0, 5.0]
    lab_obj.mover = M()
    data = tempfile.mkdtemp()
    ax = lab_obj.w.axis
    got = hover_tool(ax[0] + 320.0, ax[1], url, TOKEN, data)
    assert len(got["photos"]) == len(lab_obj.w.cams) and len(os.listdir(data)) == 2 * len(lab_obj.w.cams)
    assert "error" in hover_tool(ax[0] + 50.0, ax[1], url, TOKEN, data)      # too close to the base axis
    srv.server_close()
