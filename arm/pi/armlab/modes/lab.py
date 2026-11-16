"""
lab: the one door the experiment agent's tools come through. The laptop's MCP server calls it with a token; nothing
else on the network can use it. Started by Blaine, it holds the arm lock (armlab/lock.py) for as long as it runs and
stops by itself when its time is up.

    python3 arm.py lab --data $HOME/untagged_study_data                 (--lab-minutes 60, --lab-port 8095)

Requests (header X-Lab-Token: <the token>):
    GET /photo?cam=<camera>     one raw picture from that camera, captured after the request came in, and the pose
                                the agent's find_block will be given with it. No motion.

The token lives in ~/untagged_study_lab_token.txt (--lab-token), never in a repo. Make it once:
    python3 -c "import secrets; print(secrets.token_hex(32))" > ~/untagged_study_lab_token.txt && chmod 600 ~/untagged_study_lab_token.txt

Every request, refused or not, is logged to <data>/lab_log/<date>.jsonl (the study counts the agent's photos).
"""
import base64
import hmac
import json
import os
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

from ..errors import ArmError
from ..state import S

TOKEN_FILE = os.path.expanduser("~/untagged_study_lab_token.txt")
PORT = 8095
MINUTES = 60.0
MIN_TOKEN_CHARS = 32


def load_token(path):
    try:
        tok = open(path).read().strip()
    except OSError:
        tok = ""
    if len(tok) < MIN_TOKEN_CHARS:
        raise ArmError(f"No lab token in {path} (needs {MIN_TOKEN_CHARS}+ characters). Make one:\n"
                       f"   python3 -c \"import secrets; print(secrets.token_hex(32))\" > {path} && chmod 600 {path}")
    return tok


def pose_now(w):
    """The pose find_block gets: joints, grip, base, the base offset from the table tags, the slack from the arm tags."""
    from ..hardware import arm_angles
    from .grasp import SLACK_GP_MIN_TAGS, arm_slack
    from .where import sightings_now
    q = arm_angles()
    seen = sightings_now()
    off, fit = w.fit_base_offset(seen, q[:4], q[5])
    dq, _, n = arm_slack(w, q, off, seen)
    return {"joints": [float(v) for v in q[:4]], "grip": float(q[4]), "base": float(q[5]), "base_offset": float(off),
            "slack": [float(v) for v in dq] if n >= SLACK_GP_MIN_TAGS else None,
            "table_fit_px": float(fit), "slack_tags": int(n)}


def take_photo(w, cam):
    """(jpeg bytes, pose, capture time) for one camera, from a frame captured after this call began."""
    from ..hardware import http_json
    from .grasp import wait_fresh
    after = time.time()
    wait_fresh(after, cams=(cam,))
    info = http_json(S.cam_url + "/tags", tries=1).get(cam)
    if not isinstance(info, dict) or not info.get("t_cap", 0.0) > after:
        raise ArmError(f"no fresh picture from {cam}")
    jpg = urllib.request.urlopen(S.cam_url + f"/raw/{cam}", timeout=5.0).read()
    return jpg, pose_now(w), float(info["t_cap"])


class Lab:
    """What the server does, apart from HTTP: check the request, act, log it."""

    def __init__(self, w, token, log_dir, deadline, photo=take_photo):
        self.w, self.token, self.log_dir, self.deadline, self.photo = w, token, log_dir, deadline, photo
        self.counts = {"photo": 0, "refused": 0}

    def log(self, row):
        os.makedirs(self.log_dir, exist_ok=True)
        with open(os.path.join(self.log_dir, time.strftime("%Y%m%d") + ".jsonl"), "a") as f:
            f.write(json.dumps(row) + "\n")

    def handle(self, path, token):
        """(status, reply dict) for one GET."""
        u = urllib.parse.urlparse(path)
        q = urllib.parse.parse_qs(u.query)
        row = {"t": round(time.time(), 2), "path": u.path, "query": {k: v[0] for k, v in q.items()}}
        if not token or not hmac.compare_digest(token, self.token):
            status, reply = 403, {"error": "bad or missing token"}
        elif time.time() > self.deadline:
            status, reply = 503, {"error": "lab time is up"}
        elif u.path == "/photo":
            cam = q.get("cam", [""])[0]
            if set(q) - {"cam"} or len(q.get("cam", [])) != 1 or cam not in self.w.cams:
                status, reply = 400, {"error": f"cam must be one of {sorted(self.w.cams)}, nothing else"}
            else:
                try:
                    jpg, pose, t_cap = self.photo(self.w, cam)
                    self.counts["photo"] += 1
                    status, reply = 200, {"cam": cam, "pose": pose, "t_cap": t_cap,
                                          "jpg_b64": base64.b64encode(jpg).decode("ascii")}
                except Exception as e:
                    status, reply = 500, {"error": f"{type(e).__name__}: {e}"}
        else:
            status, reply = 404, {"error": "only /photo for now"}
        if status != 200:
            self.counts["refused"] += 1
        row.update(status=status, error=reply.get("error"))
        self.log(row)
        return status, reply


def serve(lab, host, port):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            status, reply = lab.handle(self.path, self.headers.get("X-Lab-Token"))
            body = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    srv = HTTPServer((host, port), Handler)               # one request at a time
    srv.timeout = 1.0
    return srv


def mode_lab(args):
    from ..world import World
    token = load_token(os.path.expanduser(getattr(args, "lab_token", None) or TOKEN_FILE))
    w = World(os.path.join(S.data_dir, "world.json"))
    minutes = float(getattr(args, "lab_minutes", None) or MINUTES)
    deadline = time.time() + minutes * 60.0
    lab = Lab(w, token, os.path.join(S.data_dir, "lab_log"), deadline)
    port = int(getattr(args, "lab_port", None) or PORT)
    srv = serve(lab, "0.0.0.0", port)
    print(f"Lab mode on port {port} for {minutes:.0f} min: /photo only (no motion). Ctrl+C stops it.")
    last = 0.0
    try:
        while time.time() < deadline:
            srv.handle_request()
            if time.time() - last > 300:
                last = time.time()
                print(f"   {max(0.0, deadline - time.time()) / 60:.0f} min left; photos {lab.counts['photo']}, "
                      f"refused {lab.counts['refused']}")
    finally:
        srv.server_close()
    print(f"Lab time is up: photos {lab.counts['photo']}, refused {lab.counts['refused']}.")
