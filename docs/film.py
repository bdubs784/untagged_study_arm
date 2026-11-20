#!/usr/bin/env python3
"""
Film the arm's own cameras while a command runs: the tower camera, the webcam and the gripper camera side by side, with
the time, into one MP4. Only reads pictures from the camera server (/raw/<cam>); never talks to the arm.

    (on the Pi, in ~/untagged_study_arm)
    python3 film.py --name tagged_grab -- python3 arm.py grasp --grab $G
    python3 film.py --name untagged_grab -- python3 arm.py grasp --grab $G --locator untagged

Writes ~/untagged_study_data/films/<name>_<time>.mp4 (and keeps going until the command ends; Ctrl+C stops both).
A few frames a second (--fps) so the camera server and the grab's own looks aren't slowed down.
"""
import argparse
import os
import subprocess
import sys
import threading
import time
import urllib.request

import cv2
import numpy as np

CAMS = ("torre", "webcam", "gripper")
TILE_H = 360


def grab(url, cam):
    try:
        data = urllib.request.urlopen(f"{url}/raw/{cam}", timeout=2.0).read()
        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    except Exception:
        img = None
    if img is None:
        img = np.zeros((TILE_H, TILE_H * 4 // 3, 3), np.uint8)
        cv2.putText(img, f"{cam}: no picture", (20, TILE_H // 2), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (200, 200, 200), 2)
    h, w = img.shape[:2]
    img = cv2.resize(img, (int(w * TILE_H / h), TILE_H), interpolation=cv2.INTER_AREA)
    cv2.putText(img, cam, (12, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 4)
    cv2.putText(img, cam, (12, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
    return img


def record(url, path, fps, stop):
    """Keeps the video on real time: a grab that takes longer than a frame is written as many times as the frames it
    covered, so second N of the video is second N of the run (the old version drifted when grabs were slow)."""
    writer, t0, n, shots = None, time.time(), 0, 0
    while not stop.is_set():
        t = time.time()
        frame = np.hstack([grab(url, c) for c in CAMS])
        stamp = f"{t - t0:5.1f} s  {time.strftime('%H:%M:%S', time.localtime(t))}"
        cv2.putText(frame, stamp, (frame.shape[1] - 290, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 4)
        cv2.putText(frame, stamp, (frame.shape[1] - 290, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
        if writer is None:
            writer = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (frame.shape[1], frame.shape[0]))
        shots += 1
        while n < int((time.time() - t0) * fps) + 1:     # catch the video up to the clock
            writer.write(frame)
            n += 1
        time.sleep(max(0.0, 1.0 / fps - (time.time() - t)))
    if writer is not None:
        writer.release()
    took = time.time() - t0
    print(f"film: {shots} pictures, {n} frames = {n / fps:.0f} s of video for {took:.0f} s of run -> {path}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", default="film")
    ap.add_argument("--fps", type=float, default=4.0)
    ap.add_argument("--cam-url", default="http://localhost:8080")
    ap.add_argument("--out", default=os.path.expanduser("~/untagged_study_data/films"))
    ap.add_argument("cmd", nargs=argparse.REMAINDER, help="-- then the command to film")
    a = ap.parse_args()
    cmd = a.cmd[1:] if a.cmd[:1] == ["--"] else a.cmd
    if not cmd:
        sys.exit("give the command to film after --, e.g.  python3 film.py --name x -- python3 arm.py grasp --grab ...")
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, f"{a.name}_{time.strftime('%Y%m%d_%H%M%S')}.mp4")
    print(f"film: started {time.strftime('%H:%M:%S')} (clap or show the clock to the phone now to sync it)")
    stop = threading.Event()
    rec = threading.Thread(target=record, args=(a.cam_url, path, a.fps, stop), daemon=True)
    rec.start()
    time.sleep(1.0)                                   # a second of the scene before the arm moves
    child = subprocess.Popen(cmd)                     # Ctrl+C reaches it too: let it stop the arm its own way
    while True:
        try:
            rc = child.wait()
            break
        except KeyboardInterrupt:
            continue
    time.sleep(1.0)
    stop.set()
    rec.join(timeout=10)
    sys.exit(rc)


if __name__ == "__main__":
    main()
