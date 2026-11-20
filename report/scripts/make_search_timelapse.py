#!/usr/bin/env python3
"""
A timelapse of the search agent's session for the README: its terminal (the screen recording) on the left, and on the
right the photos its last look took, swapped in at the moment the look happened, with the clock and what the arm was
doing (look, search, relocate) from the session transcript. Writes an animated WebP.

    python report/scripts/make_search_timelapse.py --video search_agent_working.mp4 --session <search_agent_session_nov17> \
        --out docs/media/search_agent_timelapse.webp

The recording was restarted once, so its clock is tied to the session by anchors read off the agent's status line
("Swooping... (34m 26s)" = time since its turn began, 19:54:13): (video s, session s) pairs below, linear between,
with the jump at the restart.
"""
import argparse
import datetime as dt
import glob
import json
import os
import subprocess

import cv2
import numpy as np

TURN0 = dt.datetime(2026, 11, 17, 19, 54, 13)               # the agent's turn began (its status line counts from here)
# (video s, session s) read off the status line. The recording was restarted at video 29:56: 173 s are missing there.
ANCHORS = [(0.0, -26.0), (400.0, 374.0), (1000.0, 941.0), (1050.0, 990.0), (1500.0, 1433.0), (1780.0, 1713.0),
           (1795.9, 1728.9), (1796.0, 1902.0), (1960.0, 2066.0), (2700.0, 2798.0)]
SPEED, FPS = 80.0, 6.0
H = 540


def wall(tv):
    v, s = zip(*ANCHORS)
    return TURN0 + dt.timedelta(seconds=float(np.interp(tv, v, s, right=s[-1] + (tv - v[-1]))))


def looks(data):
    """[(time, {cam: path}, base)] for every look/hover/photo the agent took, oldest first."""
    sets = {}
    for p in sorted(glob.glob(os.path.join(data, "*.jpg"))):
        n = os.path.basename(p)
        stamp, cam = n[:15], n.rsplit("_", 1)[1][:-4]
        sets.setdefault(stamp, {})[cam] = p
    out = []
    for stamp, cams in sorted(sets.items()):
        j = cams[next(iter(cams))][:-4] + ".json"
        base = json.load(open(j))["pose"]["base"] if os.path.exists(j) else None
        out.append((dt.datetime.strptime(stamp, "%Y%m%d_%H%M%S"), cams, base))
    return out


def actions(transcript):
    """[(time, label)] for the arm tool calls, local time."""
    out = []
    for line in open(transcript, encoding="utf-8"):
        d = json.loads(line)
        m = d.get("message") or {}
        if d.get("type") != "assistant" or not isinstance(m.get("content"), list):
            continue
        t = dt.datetime.fromisoformat(d["timestamp"][:19]) - dt.timedelta(hours=7)
        for b in m["content"]:
            if b.get("type") == "tool_use" and b["name"].startswith("mcp__arm__"):
                n, i = b["name"][10:], b.get("input") or {}
                lab = {"run_search": f"search: {'its own' if i.get('strategy') == 'mine' else i.get('strategy')}",
                       "relocate": "relocate the block", "look": f"look, base {i.get('base_angle', 0):+.0f}",
                       "hover": "hover", "photo": "photo"}.get(n, n)
                out.append((t, lab))
    return out


def text(img, s, org, scale=0.6, color=(255, 255, 255)):
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(img, s, org, cv2.FONT_HERSHEY_SIMPLEX, scale, color, 1, cv2.LINE_AA)


def fit(path, w, h, crop_left=0.0):
    img = cv2.imread(path) if path else None
    if img is None:
        return np.zeros((h, w, 3), np.uint8)
    img = img[:, int(img.shape[1] * crop_left):]          # the webcam's left edge sees the room: keep it out
    return cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--video", required=True)
    ap.add_argument("--session", required=True, help="the backup folder: agent_repo/ and claude_session/")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    L = looks(os.path.join(a.session, "agent_repo", "data"))
    tr = sorted(glob.glob(os.path.join(a.session, "claude_session", "*.jsonl")), key=os.path.getmtime)[-1]
    A = actions(tr)
    sw, sh = 900, 1080                                      # the terminal window in the 1920x1080 recording
    tw = int(sw * H / sh)
    cmd = ["ffmpeg", "-v", "error", "-i", a.video, "-vf",
           f"fps={FPS / SPEED},crop={sw}:{sh}:510:0,scale={tw}:{H}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    term = np.frombuffer(raw, np.uint8).reshape(-1, H, tw, 3)
    W1, H1 = 576, 324
    W2, H2 = 288, 216
    frames = []
    for k, t_img in enumerate(term):
        now = wall(k * SPEED / FPS)
        past = [x for x in L if x[0] <= now]
        right = np.zeros((H, W1, 3), np.uint8)
        if past:
            t0, cams, base = past[-1]
            right[:H1] = fit(cams.get("webcam"), W1, H1, crop_left=0.15)
            right[H1:, :W2] = fit(cams.get("torre"), W2, H2)
            right[H1:, W2:] = fit(cams.get("gripper"), W2, H2)
            if now - t0 > dt.timedelta(minutes=3):
                right = (right * 0.35).astype(np.uint8)
                text(right, "(no photos saved during searches", (10, H1 + 60), 0.6, (200, 200, 200))
                text(right, " and relocates: oops)", (10, H1 + 85), 0.6, (200, 200, 200))
            text(right, f"its look {len(past)} of {len(L)}" + (f", base {base:+.0f}" if base is not None else ""),
                 (10, 26))
            for name, org in (("webcam", (10, H1 - 10)), ("torre", (10, H - 10)), ("gripper", (W2 + 10, H - 10))):
                text(right, name, org, 0.5)
        recent = [lab for t, lab in A if dt.timedelta(0) <= now - t <= dt.timedelta(seconds=40)]
        if recent:
            text(right, "arm: " + recent[-1], (10, H1 // 2), 0.8, (120, 230, 255))
        frame = np.hstack([t_img, right])
        text(frame, f"{now:%H:%M}  search agent, 80x speed", (10, H - 12), 0.6)
        frames.append(frame)
    h, w = frames[0].shape[:2]
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libwebp", "-quality", "45", "-compression_level", "6",
                            "-loop", "0", a.out], stdin=subprocess.PIPE)
    for f in frames:
        enc.stdin.write(f.tobytes())
    enc.stdin.close()
    enc.wait()
    print(f"{len(frames)} frames, {len(frames) / FPS:.0f} s, {len(L)} looks -> {a.out} "
          f"({os.path.getsize(a.out) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
