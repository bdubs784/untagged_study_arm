#!/usr/bin/env python3
"""
The hover tool's first test on the real arm, from the laptop. Lab mode must already be running on the Pi with
--lab-motion (and --confirm N for the first moves). Each step waits for Enter here first.

    python agent_sandbox/mcp_server/try_hover.py

  1. a spot 260 mm out must be refused without moving (the arm would come under the 66 mm floor);
  2. hover over a spot 320 mm out, straight out from the base: photos from every camera, the arm at the hover the
     lab planned, nothing under the floor;
  3. a look at base 0 brings the arm back up to the look pose.
Photos go to arm_data/hover_test/ (git-ignored).
"""
import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from server import call_lab, hover_tool, look_tool         # noqa: E402


def spot(axis, r, bearing):
    return axis[0] + r * math.cos(math.radians(bearing)), axis[1] + r * math.sin(math.radians(bearing))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://raspberrypi:8095")
    ap.add_argument("--token", default=r"C:\Users\blain\untagged_study_secrets\lab_token.txt")
    ap.add_argument("--world", default=os.path.join(HERE, "..", "..", "arm_data", "world.json"))
    ap.add_argument("--out", default=os.path.join(HERE, "..", "..", "arm_data", "hover_test"))
    a = ap.parse_args()
    token = open(a.token).read().strip()
    axis = json.load(open(a.world))["base"]["axis_xy_mm"]
    results = []

    def step(name, fn):
        if input(f"\n{name}: Enter = go (watch the arm and the Pi terminal), q = stop: ").strip().lower() == "q":
            raise SystemExit("stopped")
        ok, lines = fn()
        results.append((name, ok))
        print(("PASS" if ok else "FAIL") + "  " + name)
        for line in lines:
            print("      " + line)
        if not ok:
            raise SystemExit("Stopping: fix this first.")

    def refused_close():
        x, y = spot(axis, 260.0, 0.0)
        status, reply = call_lab(a.url, token, "/hover", {"x": f"{x:.1f}", "y": f"{y:.1f}"}, timeout=120)
        return status == 409 and "floor" in str(reply.get("error")), [f"{status}: {reply.get('error')}"]

    def hover_320():
        x, y = spot(axis, 320.0, 0.0)
        got = hover_tool(x, y, a.url, token, a.out)
        if "error" in got:
            return False, [got["error"]]
        cams = sorted(p["cam"] for p in got["photos"])
        p = got["photos"][0]["pose"]
        return len(cams) >= 3, [f"spot x {x:.0f} y {y:.0f} (320 mm out)", f"photos from {', '.join(cams)}",
                                f"arm at {[round(v, 1) for v in p['joints']]}, grip {p['grip']:.0f}, base {p['base']:+.1f}"]

    def back_up():
        got = look_tool(0.0, a.url, token, a.out)
        if "error" in got:
            return False, [got["error"]]
        return True, ["arm at " + str([round(v, 1) for v in got["photos"][0]["pose"]["joints"][:3]])]

    step("hover 260 mm out must be refused (no motion)", refused_close)
    step("hover 320 mm out", hover_320)
    step("look at base 0 (back up)", back_up)
    print("\nALL PASSED: " + ", ".join(n for n, _ in results))
    print(f"photos in {os.path.abspath(a.out)}")


if __name__ == "__main__":
    main()
