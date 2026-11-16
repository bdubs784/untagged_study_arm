"""
lab: the one door the experiment agent's tools come through. The laptop's MCP server calls it with a token; nothing
else on the network can use it. Started by Blaine, it holds the arm lock (armlab/lock.py) for as long as it runs and
stops by itself when its time is up.

    python3 arm.py lab --data $HOME/untagged_study_data                 photo only (--lab-minutes 60, --lab-port 8095)
    python3 arm.py lab --lab-motion --data $HOME/untagged_study_data    photo and look

Requests (header X-Lab-Token: <the token>):
    GET /photo?cam=<camera>     one raw picture from that camera, captured after the request came in, and the pose
                                the agent's find_block will be given with it. No motion.
    GET /look?base=<deg>        (only with --lab-motion) the arm up to the look pose (grasp's SEARCH_POSE) if it isn't
                                there, the base to <deg> inside the range grasp uses, then one picture from every camera.
                                Refused while the shoulder is over 55 C or has no reading, and after 10 minutes of
                                moving until it has rested 4. --confirm N asks for Enter on this terminal before each of
                                the first N arm moves.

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

import numpy as np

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


FINGER_MIN_MM = 50.0              # the fingertips never lower than this above the table (HANDOFF section 7)
SHOULDER_MAX_C = 55.0             # no move above this shoulder temperature (survey's --shoulder-hot)
MOVE_BUDGET_S = 600.0             # at most 10 minutes of moving...
REST_S = 240.0                    # ...then this long without moving before the next move
SWEEP_STEP_DEG = 2.0


class Mover:
    """Every motion lab mode makes, behind the arm's own checked moves. Before each one: the shoulder temperature,
    the moving-time budget, and the requested values. At start: the look pose clear of the table by SEARCH_CLEAR_MM
    with the fingertips FINGER_MIN_MM up, at every base angle it may be asked for."""

    def __init__(self, speed):
        from ..config import ROLL_SLIDER
        from ..grasp import BASE_RANGE
        from ..motion import base_ready, check_ready
        from ..safety import Zone
        from ..tablecheck import load
        from .grasp import SEARCH_CLEAR_MM, SEARCH_POSE, TRAVEL_GRIP
        S.exact_table = True                               # as grasp: the exact table check, table margin 15
        if S.table_margin_mm is None:
            S.table_margin_mm = 15.0
        self.check = load()
        self.zone = Zone(40.0)
        self.speed = speed
        self.pose = list(SEARCH_POSE)
        self.level = (ROLL_SLIDER, TRAVEL_GRIP)
        self.range = self._base_range(BASE_RANGE)
        check_ready(self.zone)
        base_ready(self.zone)
        q5 = self.pose + list(self.level)
        w = self.check.w
        for b in np.arange(self.range[0], self.range[1] + 1e-6, SWEEP_STEP_DEG):
            gap = self.check.gaps(q5, float(b))[0]
            tip = w.tip(q5[:4], float(b), grip=self.level[1])
            up = float(tip[2] - w.table_height(tip[0], tip[1]))
            if gap < SEARCH_CLEAR_MM or up < FINGER_MIN_MM:
                raise ArmError(f"the look pose is not clear at base {b:+.0f}: {gap:.0f} mm to the table (needs "
                               f"{SEARCH_CLEAR_MM:.0f}), fingertips {up:.0f} mm up (needs {FINGER_MIN_MM:.0f})")
        self.moving_s, self.last_move = 0.0, None

    @staticmethod
    def _base_range(grasp_range):
        """The base angles grasp uses: scan.json's, inside BASE_RANGE."""
        lo, hi = grasp_range
        try:
            sc = json.load(open(os.path.join(S.data_dir, "scan.json")))
            lo, hi = max(lo, float(sc["base_lo"])), min(hi, float(sc["base_hi"]))
        except (OSError, ValueError, KeyError):
            pass
        return float(lo), float(hi)

    def ready(self):
        """None if a move may start now, else why not."""
        from .survey import shoulder_temp
        now = time.time()
        if self.last_move is not None and now - self.last_move >= REST_S:
            self.moving_s = 0.0                            # rested long enough: a fresh budget
        if self.moving_s >= MOVE_BUDGET_S:
            left = REST_S - (now - (self.last_move or now))
            return f"resting: {MOVE_BUDGET_S / 60:.0f} min of moving used, {max(0.0, left):.0f} s of rest left"
        t = shoulder_temp()
        if t is None:
            return "no shoulder temperature reading: not moving without one"
        if t > SHOULDER_MAX_C:
            return f"the shoulder is {t:.1f} C (limit {SHOULDER_MAX_C:.0f}): resting"
        return None

    def look(self, base):
        """Up to the look pose (if not there), then the base to `base`. Every move checked."""
        from ..hardware import arm_angles
        from ..motion import move_base, travel
        from .survey import set_hand
        t0 = time.time()
        try:
            now = arm_angles()
            if max(abs(now[i] - self.pose[i]) for i in range(3)) > 1.0:
                set_hand(*self.level)
                travel(self.pose, self.zone, self.speed)
            move_base(float(base), closed=False)
        finally:
            self.moving_s += time.time() - t0
            self.last_move = time.time()


class Lab:
    """What the server does, apart from HTTP: check the request, act, log it."""

    def __init__(self, w, token, log_dir, deadline, photo=take_photo, mover=None):
        self.w, self.token, self.log_dir, self.deadline, self.photo = w, token, log_dir, deadline, photo
        self.mover = mover
        self.counts = {"photo": 0, "look": 0, "refused": 0}

    def photos(self):
        """One fresh picture from every camera, with its pose."""
        out = []
        for cam in sorted(self.w.cams):
            jpg, pose, t_cap = self.photo(self.w, cam)
            out.append({"cam": cam, "pose": pose, "t_cap": t_cap, "jpg_b64": base64.b64encode(jpg).decode("ascii")})
        return out

    def do_look(self, q):
        if self.mover is None:
            return 503, {"error": "motion is off in this lab session"}
        vals = q.get("base", [])
        if set(q) - {"base"} or len(vals) != 1:
            return 400, {"error": "look takes one value: base"}
        try:
            b = float(vals[0])
        except ValueError:
            return 400, {"error": "base must be a number"}
        lo, hi = self.mover.range
        if not (np.isfinite(b) and lo <= b <= hi):
            return 400, {"error": f"base must be within {lo:+.0f} to {hi:+.0f} deg"}
        why = self.mover.ready()
        if why:
            return 409, {"error": why}
        try:
            self.mover.look(b)
            shots = self.photos()
        except Exception as e:
            return 500, {"error": f"{type(e).__name__}: {e}"}
        self.counts["look"] += 1
        return 200, {"base": b, "photos": shots}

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
        elif u.path == "/look":
            status, reply = self.do_look(q)
        else:
            status, reply = 404, {"error": "only /photo and /look"}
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
    mover = Mover(args.speed) if getattr(args, "lab_motion", False) else None
    lab = Lab(w, token, os.path.join(S.data_dir, "lab_log"), deadline, mover=mover)
    port = int(getattr(args, "lab_port", None) or PORT)
    srv = serve(lab, "0.0.0.0", port)
    what = (f"/photo and /look (base {mover.range[0]:+.0f} to {mover.range[1]:+.0f})" if mover else "/photo only (no motion)")
    print(f"Lab mode on port {port} for {minutes:.0f} min: {what}. Ctrl+C stops it.")
    last = 0.0
    try:
        while time.time() < deadline:
            srv.handle_request()
            if time.time() - last > 300:
                last = time.time()
                print(f"   {max(0.0, deadline - time.time()) / 60:.0f} min left; photos {lab.counts['photo']}, "
                      f"looks {lab.counts['look']}, refused {lab.counts['refused']}")
    finally:
        srv.server_close()
    print(f"Lab time is up: photos {lab.counts['photo']}, refused {lab.counts['refused']}.")
