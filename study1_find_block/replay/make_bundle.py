#!/usr/bin/env python3
"""
Build the offline replay bundle: everything needed to rerun the agent's find_block on the saved answer-spot photos
and score it, without the arm.

    python study1_find_block/replay/make_bundle.py --data <copy of the Pi's untagged_study_data> --agent <find_block.py> --out <folder>

The bundle (data stays out of git: the zip goes on the repo's Releases page):
    answers/            every answer spot: one .jpg per camera, pose.json, answer.json (the truth), manifest.json
    world.json          the world model the agent and the arm used
    agent/find_block.py the agent's frozen code (commit a7a593a; md5 checked)
    pi_answers.json     what find_block returned on the Pi itself, for comparison
    MD5SUMS.txt
and <out>.zip next to it.
"""
import argparse
import hashlib
import os
import shutil

FROZEN_MD5 = "20e86b5be7b0a4acf6ef9018ca3dc67a"      # find_block.py at a7a593a, as deployed on the Pi


def md5(path):
    return hashlib.md5(open(path, "rb").read()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="a copy of the Pi's ~/untagged_study_data")
    ap.add_argument("--agent", required=True, help="the agent's find_block.py")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    if md5(a.agent) != FROZEN_MD5:
        raise SystemExit(f"{a.agent} is not the frozen find_block.py (md5 {md5(a.agent)}, want {FROZEN_MD5})")
    if os.path.exists(a.out):
        raise SystemExit(f"{a.out} exists: pick a new folder")
    shutil.copytree(os.path.join(a.data, "answers"), os.path.join(a.out, "answers"))
    shutil.copy2(os.path.join(a.data, "world.json"), a.out)
    shutil.copy2(os.path.join(a.data, "pi_answers.json"), a.out)
    os.makedirs(os.path.join(a.out, "agent"))
    shutil.copy2(a.agent, os.path.join(a.out, "agent", "find_block.py"))
    rows = []
    for root, _, files in os.walk(a.out):
        for f in sorted(files):
            p = os.path.join(root, f)
            rows.append(f"{md5(p)}  {os.path.relpath(p, a.out).replace(os.sep, '/')}")
    open(os.path.join(a.out, "MD5SUMS.txt"), "w", newline="\n").write("\n".join(sorted(rows, key=lambda r: r[34:])) + "\n")
    z = shutil.make_archive(a.out, "zip", os.path.dirname(os.path.abspath(a.out)), os.path.basename(a.out))
    print(f"bundle: {a.out} ({len(rows)} files)\nzip:    {z} ({os.path.getsize(z) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
