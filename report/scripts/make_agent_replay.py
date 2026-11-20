#!/usr/bin/env python3
"""
A RECONSTRUCTED timelapse of an agent session with no screen recording: a terminal drawn from the session's own
transcript (its messages and tool calls, in order, at their real times) on the left, and on the right the photos it
had the arm take, swapped in when they were taken. Labelled as a reconstruction on every frame. Animated WebP.

    python report/scripts/make_agent_replay.py --transcript <session .jsonl> --photos <its data/ folder> \
        --out docs/media/find_block_agent_replay.webp [--title "..."]

Times: the transcript is UTC; the photo names are the Pi's local time (UTC-7).
"""
import argparse
import datetime as dt
import glob
import json
import os
import subprocess
import textwrap

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SPEED, FPS, H = 80.0, 5.0, 540
TW, COLS = 470, 58                      # terminal panel width (px) and characters per line
BG, FG, DIM, ACC, OK = (24, 24, 27), (225, 225, 220), (140, 140, 135), (233, 140, 90), (120, 200, 150)
MONO = "C:/Windows/Fonts/consola.ttf"
BOLD = "C:/Windows/Fonts/arialbd.ttf"


def one_line(name, inp):
    """A tool call as Claude Code shows it, in one line."""
    if name.startswith("mcp__arm__"):
        n = name[10:]
        args = ", ".join(f"{k}={v}" for k, v in inp.items())
        return f"{n}({args})"
    if name == "Bash":
        cmd = str(inp.get("command", "")).strip().splitlines()[0] if inp.get("command") else ""
        return f"Bash({cmd})"
    if name in ("Read", "Write", "Edit"):
        return f"{name}({os.path.relpath(str(inp.get('file_path', '')), '/home/blaine/untagged_agent')})"
    return name


def events(transcript):
    """[(utc time, kind, text)]: kind 'say' (its own words), 'tool', or 'arm' (an arm tool)."""
    out = []
    for line in open(transcript, encoding="utf-8"):
        d = json.loads(line)
        m = d.get("message") or {}
        if d.get("type") != "assistant" or not isinstance(m.get("content"), list):
            continue
        t = dt.datetime.fromisoformat(d["timestamp"][:19])
        for b in m["content"]:
            if b.get("type") == "text" and b["text"].strip():
                out.append((t, "say", " ".join(b["text"].split())))
            elif b.get("type") == "tool_use":
                out.append((t, "arm" if b["name"].startswith("mcp__arm__") else "tool",
                            one_line(b["name"], b.get("input") or {})))
    return out


def photo_sets(folder, utc_offset_h=-7):
    sets = {}
    for p in sorted(glob.glob(os.path.join(folder, "*.jpg"))):
        n = os.path.basename(p)
        sets.setdefault(n[:15], {})[n.rsplit("_", 1)[1][:-4]] = p
    return [(dt.datetime.strptime(k, "%Y%m%d_%H%M%S") - dt.timedelta(hours=utc_offset_h), v)
            for k, v in sorted(sets.items())]


def terminal(lines, font, small):
    img = Image.new("RGB", (TW, H), BG)
    d = ImageDraw.Draw(img)
    y = H - 34
    for kind, txt in reversed(lines):
        wrapped = textwrap.wrap(txt, COLS, max_lines=4, placeholder="...") or [""]
        h = 15 * len(wrapped) + 7
        if y - h < 30:
            break
        y -= h
        mark, col = {"say": ("●", FG), "tool": ("-", DIM), "arm": (">", ACC)}[kind]
        d.text((8, y), mark, font=font, fill=col if kind != "say" else OK)
        for i, w in enumerate(wrapped):
            d.text((24, y + 15 * i), w, font=font, fill=col)
    d.rectangle([0, 0, TW, 26], fill=(40, 40, 44))
    d.text((8, 6), "Claude Code  ·  ~/untagged_agent", font=small, fill=DIM)
    return img


def fit(path, w, h, crop_left=0.0, blur_top=0.0):
    """A photo cut to (w, h): the left edge cropped and the top blurred where the room (and people) show."""
    from PIL import ImageFilter
    if not path:
        return Image.new("RGB", (w, h), (0, 0, 0))
    im = Image.open(path).convert("RGB")
    im = im.crop((int(im.width * crop_left), 0, im.width, im.height)).resize((w, h), Image.LANCZOS)
    if blur_top:
        band = im.crop((0, 0, w, int(h * blur_top))).filter(ImageFilter.GaussianBlur(14))
        im.paste(band, (0, 0))
    return im


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--transcript", required=True)
    ap.add_argument("--photos", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="find_block agent, Nov 16")
    a = ap.parse_args()
    ev = events(a.transcript)
    ph = photo_sets(a.photos)
    t0, t1 = ev[0][0], ev[-1][0]
    font, small = ImageFont.truetype(MONO, 12), ImageFont.truetype(MONO, 11)
    label, big = ImageFont.truetype(BOLD, 15), ImageFont.truetype(BOLD, 17)
    W1, H1, W2, H2 = 576, 324, 288, 216
    n = int((t1 - t0).total_seconds() / SPEED * FPS) + int(FPS * 2)
    frames = []
    for k in range(n):
        now = t0 + dt.timedelta(seconds=k * SPEED / FPS)
        lines = [(kind, txt) for t, kind, txt in ev if t <= now][-40:]
        left = terminal(lines, font, small)
        right = Image.new("RGB", (W1, H), (0, 0, 0))
        past = [p for p in ph if p[0] <= now]
        if past:
            cams = past[-1][1]
            right.paste(fit(cams.get("webcam"), W1, H1, crop_left=0.15, blur_top=0.35), (0, 0))
            right.paste(fit(cams.get("torre"), W2, H2), (0, H1))
            right.paste(fit(cams.get("gripper"), W2, H2), (W2, H1))
        frame = Image.new("RGB", (TW + W1, H))
        frame.paste(left, (0, 0))
        frame.paste(right, (TW, 0))
        d = ImageDraw.Draw(frame)
        if past:
            d.text((TW + 10, 8), f"its photo set {len(past)} of {len(ph)}", font=big, fill=(255, 255, 255),
                   stroke_width=3, stroke_fill=(0, 0, 0))
        mins = (now - t0).total_seconds() / 60
        d.rectangle([0, H - 30, TW + W1, H], fill=(0, 0, 0))
        d.text((10, H - 24), f"{a.title}  ·  minute {mins:4.1f}  ·  80x  ·  RECONSTRUCTED from the session log "
                             f"(no screen recording)", font=label, fill=(255, 255, 255))
        frames.append(np.asarray(frame))
    h, w = frames[0].shape[:2]
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libwebp", "-quality", "38", "-compression_level", "6",
                            "-loop", "0", a.out], stdin=subprocess.PIPE)
    for f in frames:
        enc.stdin.write(f.tobytes())
    enc.stdin.close()
    enc.wait()
    print(f"{len(frames)} frames, {len(frames) / FPS:.0f} s, {len(ev)} events, {len(ph)} photo sets -> {a.out} "
          f"({os.path.getsize(a.out) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
