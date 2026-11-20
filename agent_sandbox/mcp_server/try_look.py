#!/usr/bin/env python3
"""
The look tool's first test on the real arm, from the laptop. Lab mode must already be running on the Pi with
--lab-motion. Each move waits for Enter here first (and --confirm on the Pi asks again there for arm moves).

    python agent_sandbox/mcp_server/try_look.py                    looks at base 0, +20, -20, then checks base 120 is refused

For each look it checks: a photo from every camera, the arm at the look pose (grasp's SEARCH_POSE, within 1 step),
the base where it was asked (within 1 deg by the count), and the table tags agreeing (base offset under 1.5 deg).
Photos go to arm_data/look_test/ (git-ignored), never the agent's folder.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from server import call_lab, look_tool                     # noqa: E402

LOOK_POSE = (51.0, 55.0, 96.0)                             # grasp.SEARCH_POSE
STEPS = (0.0, 20.0, -20.0)


def check(base, got):
    """Lines saying what was right and wrong about one look."""
    if "error" in got:
        return False, [f"refused or failed: {got['error']}"]
    ok, lines = True, []
    cams = sorted(p["cam"] for p in got["photos"])
    lines.append(f"photos from {', '.join(cams)}")
    if len(cams) < 3:
        ok = False
        lines.append("  ! expected 3 cameras")
    p = got["photos"][0]["pose"]
    j = p["joints"]
    if max(abs(j[i] - LOOK_POSE[i]) for i in range(3)) > 1.0:
        ok = False
        lines.append(f"  ! arm at {[round(v, 1) for v in j[:3]]}, not the look pose {list(LOOK_POSE)}")
    else:
        lines.append(f"arm at the look pose {[round(v, 1) for v in j[:3]]}")
    if abs(p["base"] - base) > 1.0:
        ok = False
        lines.append(f"  ! base count {p['base']:+.1f}, asked {base:+.1f}")
    else:
        lines.append(f"base count {p['base']:+.1f} (asked {base:+.1f})")
    offs = [ph["pose"]["base_offset"] for ph in got["photos"]]
    if max(abs(o) for o in offs) > 1.5:
        ok = False
        lines.append(f"  ! table tags put the base {max(offs, key=abs):+.2f} deg off the count")
    else:
        lines.append(f"table tags agree with the count to {max(abs(o) for o in offs):.2f} deg")
    lines.append("slack " + ("not measured (too few arm tags)" if p["slack"] is None
                             else " ".join(f"{v:+.1f}" for v in p["slack"][:3])))
    return ok, lines


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://raspberrypi:8095")
    ap.add_argument("--token", default=r"C:\Users\blain\untagged_study_secrets\lab_token.txt")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "..", "arm_data", "look_test"))
    a = ap.parse_args()
    token = open(a.token).read().strip()
    results = []
    for base in STEPS:
        if input(f"\nLook at base {base:+.0f}: Enter = go (watch the Pi terminal for its Enter prompt), q = stop: ") \
                .strip().lower() == "q":
            break
        got = look_tool(base, a.url, token, a.out)
        ok, lines = check(base, got)
        results.append((f"look {base:+.0f}", ok))
        print(("PASS" if ok else "FAIL") + f"  look at base {base:+.0f}")
        for line in lines:
            print("      " + line)
        if not ok:
            print("Stopping: fix this before the next look.")
            break
    else:
        status, reply = call_lab(a.url, token, "/look", {"base": "120"}, timeout=30)
        ok = status == 400
        results.append(("base 120 refused", ok))
        print(("PASS" if ok else "FAIL") + f"  base 120 refused ({status}: {reply.get('error')})")
    print("\n" + ("ALL PASSED" if results and all(ok for _, ok in results) else "NOT all passed")
          + ": " + ", ".join(f"{n} {'ok' if ok else 'FAILED'}" for n, ok in results))
    print(f"photos in {os.path.abspath(a.out)}")


if __name__ == "__main__":
    main()
