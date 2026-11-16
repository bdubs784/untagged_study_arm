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
    GET /hover?x=<mm>&y=<mm>    (only with --lab-motion) grasp's own hover for a block at (x, y) turned 0 deg (the
                                study's settings), reached by grasp's own checked route, then one picture from every
                                camera. Refused unless every part of the arm stays 66 mm above the table the whole
                                way (blocks may be anywhere): on the Nov 15 table model, hovers from about 300 to 360 mm out.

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
HOVER_FLOOR_MM = 66.0             # every part of the arm stays this high everywhere lab mode takes it (a 51 mm block
                                  # + 15), except rising from home: lab mode doesn't know where the blocks are
HOVER_REACH_MM = (200.0, 420.0)   # hover spots this far from the base axis; the planner refuses most outside it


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
        from .. import grasp as G
        from . import grasp as MG
        MG.HOVER_CLEAR_MM = 0.0                            # the study's --hover-clear 0, so hovers are grasp's own
        G.set_limits(self.zone)                            # the planner's joint range, as mode_grasp sets it
        check_ready(self.zone)
        base_ready(self.zone)
        w = self.check.w
        for b in np.arange(self.range[0], self.range[1] + 1e-6, SWEEP_STEP_DEG):
            for name, pose in (("look pose", self.pose), ("high pose", list(MG.HIGH_POSE))):
                q5 = list(pose) + list(self.level)
                gap, low = self.check.gaps(q5, float(b))[:2]
                tip = w.tip(q5[:4], float(b), grip=self.level[1])
                up = float(tip[2] - w.table_height(tip[0], tip[1]))
                if gap < SEARCH_CLEAR_MM or up < FINGER_MIN_MM or low < HOVER_FLOOR_MM:
                    raise ArmError(f"the {name} is not clear at base {b:+.0f}: {gap:.0f} mm to the table (needs "
                                   f"{SEARCH_CLEAR_MM:.0f}), fingertips {up:.0f} mm up (needs {FINGER_MIN_MM:.0f}), "
                                   f"lowest point {low:.0f} mm (needs {HOVER_FLOOR_MM:.0f})")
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

    def _lowest_on(self, a, b, hand, base):
        """The lowest any part of the arm gets above the table (mm) on the straight joint move a -> b."""
        from .grasp import arm_path
        return min(self.check.gaps(list(q) + list(hand), base)[1] for q in arm_path(list(a[:3]), list(b[:3])))

    def _floor_ok(self, a, b, hand, base, what):
        """Every point of the move keeps the whole arm HOVER_FLOOR_MM up, or, for the first move up from a pose
        that is already lower (home), never goes below where it started."""
        start = self.check.gaps(list(a[:3]) + list(hand), base)[1]
        need = min(HOVER_FLOOR_MM, start - 1.0)
        low = self._lowest_on(a, b, hand, base)
        if low < need:
            raise ArmError(f"refused: {what} takes the arm down to {low:.0f} mm above the table "
                           f"(the floor is {HOVER_FLOOR_MM:.0f} mm: blocks may be anywhere)")

    def _up(self):
        """From wherever the arm is, straight up to grasp's HIGH_POSE (never by way of home)."""
        from ..hardware import arm_angles
        from ..motion import move_to
        from .grasp import HIGH_POSE
        from .survey import set_hand
        now = arm_angles()
        if max(abs(now[i] - HIGH_POSE[i]) for i in range(3)) <= 1.0:
            return
        self._floor_ok(now, HIGH_POSE, self.level, now[5], "the move up")
        set_hand(*self.level)
        move_to(list(HIGH_POSE), self.zone, self.speed)

    def _timed(self, fn, *a):
        t0 = time.time()
        try:
            return fn(*a)
        finally:
            self.moving_s += time.time() - t0
            self.last_move = time.time()

    def look(self, base):
        """Up to the look pose (if not there), then the base to `base`. Every move checked."""
        self._timed(self._look, base)

    def _look(self, base):
        from ..hardware import arm_angles
        from ..motion import move_base, move_to
        from .grasp import HIGH_POSE
        now = arm_angles()
        if max(abs(now[i] - self.pose[i]) for i in range(3)) > 1.0:
            self._up()
            self._floor_ok(HIGH_POSE, self.pose, self.level, arm_angles()[5], "the move to the look pose")
            move_to(self.pose, self.zone, self.speed)
        move_base(float(base), closed=False)

    def plan_hover(self, x, y):
        """grasp's own plan for a block at (x, y), turned 0 deg, with the study's settings (grasp depth 10, table
        margin 15, hover clearance 0): the same hover the grab would use. (plan, cube) or ArmError."""
        from .. import grasp as G
        from ..cube import CUBE_MM
        from . import grasp as MG
        w = self.check.w
        cube = {"xyz": np.array([x, y, w.table_height(x, y) + CUBE_MM]), "yaw_deg": 0.0}

        def accept(pp):                                    # mode_grasp's hover_clear_of_block
            h = pp["hover"]
            poses = [list(h[:3]) + [self.level[0], MG.HOVER_GRIP], list(h[:3]) + [h[3], h[4]]]
            return min(MG.cube_gap(self.check, cube, q, h[5]) for q in poses) >= MG.HOVER_CLEAR_MM
        p = G.plan_seeded(w, self.check, cube, 15.0, MG.plan_table(), accept=accept, grasp_margin=12.0, depth=10.0)
        if p is None:
            p = G.plan_best(w, self.check, cube, 15.0, grasp_margin=12.0, accept=accept,
                            hover_floor=MG.HOVER_CLEAR_MM, depth=10.0)
        if "why" in p:
            raise ArmError("no hover for that spot: " + str(p["why"][0])[:150])
        return p, cube

    def hover_checks(self, p):
        """The floor at the hover itself (hand wide, then turned) and on the way across from HIGH_POSE."""
        from . import grasp as MG
        h = p["hover"]
        self._floor_ok(MG.HIGH_POSE, h[:3], (self.level[0], MG.HOVER_GRIP), h[5], "the move across to the hover")
        for hand in ((self.level[0], MG.HOVER_GRIP), (h[3], h[4])):
            low = self.check.gaps(list(h[:3]) + list(hand), h[5])[1]
            if low < HOVER_FLOOR_MM:
                raise ArmError(f"refused: at that hover the arm is {low:.0f} mm above the table (the floor is "
                               f"{HOVER_FLOOR_MM:.0f} mm: blocks may be anywhere). Spots near the ends of the reach (under ~300 or over ~360 mm out) hover lower.")

    def hover(self, x, y):
        """Plan grasp's hover for (x, y), check the floor all the way, then go there by grasp's own checked route."""
        from . import grasp as MG
        p, cube = self.plan_hover(x, y)
        self.hover_checks(p)
        self._timed(self._hover, p, cube)
        return p["hover"]

    def _hover(self, p, cube):
        from . import grasp as MG
        self._up()
        MG.go_to_hover(self.zone, self.check, cube, p, self.speed)


class Lab:
    """What the server does, apart from HTTP: check the request, act, log it."""

    def __init__(self, w, token, log_dir, deadline, photo=take_photo, mover=None):
        self.w, self.token, self.log_dir, self.deadline, self.photo = w, token, log_dir, deadline, photo
        self.mover = mover
        self.counts = {"photo": 0, "look": 0, "hover": 0, "refused": 0}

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

    def do_hover(self, q):
        if self.mover is None:
            return 503, {"error": "motion is off in this lab session"}
        if set(q) - {"x", "y"} or len(q.get("x", [])) != 1 or len(q.get("y", [])) != 1:
            return 400, {"error": "hover takes two values: x and y (table mm)"}
        try:
            x, y = float(q["x"][0]), float(q["y"][0])
        except ValueError:
            return 400, {"error": "x and y must be numbers"}
        if not (np.isfinite(x) and np.isfinite(y)):
            return 400, {"error": "x and y must be numbers"}
        r = float(np.hypot(x - self.w.axis[0], y - self.w.axis[1]))
        if not HOVER_REACH_MM[0] <= r <= HOVER_REACH_MM[1]:
            return 400, {"error": f"that spot is {r:.0f} mm from the base axis: hover spots are "
                                  f"{HOVER_REACH_MM[0]:.0f}-{HOVER_REACH_MM[1]:.0f} mm out"}
        why = self.mover.ready()
        if why:
            return 409, {"error": why}
        try:
            h = self.mover.hover(x, y)
        except ArmError as e:
            return 409, {"error": str(e)}
        except Exception as e:
            return 500, {"error": f"{type(e).__name__}: {e}"}
        try:
            shots = self.photos()
        except Exception as e:
            return 500, {"error": f"{type(e).__name__}: {e}"}
        self.counts["hover"] += 1
        return 200, {"x": x, "y": y, "hover": [float(v) for v in h], "photos": shots}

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
        elif u.path == "/hover":
            status, reply = self.do_hover(q)
        else:
            status, reply = 404, {"error": "only /photo, /look and /hover"}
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
    what = (f"/photo, /look (base {mover.range[0]:+.0f} to {mover.range[1]:+.0f}) and /hover" if mover
            else "/photo only (no motion)")
    print(f"Lab mode on port {port} for {minutes:.0f} min: {what}. Ctrl+C stops it.")
    last = 0.0
    try:
        while time.time() < deadline:
            srv.handle_request()
            if time.time() - last > 300:
                last = time.time()
                print(f"   {max(0.0, deadline - time.time()) / 60:.0f} min left; photos {lab.counts['photo']}, "
                      f"looks {lab.counts['look']}, hovers {lab.counts['hover']}, refused {lab.counts['refused']}")
    finally:
        srv.server_close()
    print(f"Lab time is up: photos {lab.counts['photo']}, refused {lab.counts['refused']}.")
