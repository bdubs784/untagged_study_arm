"""
Make vendor/ for the experiment agent's repo: copies the world model and the lens calibrations in, and writes an md5
manifest so we can check nothing changed before plugging the agent's code into the arm.

    python make_vendor.py --arm ../arm --world PATH/TO/world.json --calib-dir PATH/TO/calib/files --out PATH/TO/agent/repo

world.json lives in ~/arm_data on the Pi. The lens calibrations are the ~/calib_<camera>.json files.
"""
import argparse
import glob
import hashlib
import json
import os
import shutil


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", required=True, help="the arm/ folder of the setup repo")
    ap.add_argument("--world", required=True, help="world.json")
    ap.add_argument("--calib-dir", required=True, help="folder holding calib_<camera>.json")
    ap.add_argument("--out", required=True, help="the experiment agent's repo")
    a = ap.parse_args()

    vendor = os.path.join(a.out, "vendor")
    os.makedirs(vendor, exist_ok=True)
    files = [os.path.join(a.arm, "pi", "armlab", "world.py"), a.world]
    files += sorted(glob.glob(os.path.join(a.calib_dir, "calib_*.json")))
    if len(files) < 3:
        raise SystemExit("no calib_*.json files found; world.py falls back to them, so they are needed")

    manifest = {}
    for src in files:
        dst = os.path.join(vendor, os.path.basename(src))
        shutil.copy2(src, dst)
        manifest[os.path.basename(src)] = md5(dst)
        print(f"copied {src}")
    with open(os.path.join(vendor, "MANIFEST.json"), "w") as f:
        json.dump(manifest, f, indent=1)
    print(f"wrote {len(manifest)} files and MANIFEST.json to {vendor}")
    print("note: world.py reads lens calibrations from ~/calib_<camera>.json if world.json has none;")
    print("      check that the agent's sandbox can see them, or copy them to that home folder too")


if __name__ == "__main__":
    main()
