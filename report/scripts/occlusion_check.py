#!/usr/bin/env python3
"""Test whether find_block detections track camera-to-block clearance from the arm.

Run from any directory:
  python report/scripts/occlusion_check.py --data /path/to/search_agent_session_nov17/agent_repo/data

The script uses the frozen study1_find_block detector, the repo's world.json, the
per-camera pose JSON beside each photo, and the search-look manifest. Each base
camera is tested independently because each camera photo has its own pose fit.
"""
from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import os
import sys
import glob
from collections import defaultdict

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
ARM_PI = os.path.join(ROOT, "arm", "pi")
sys.path.insert(0, ARM_PI)
sys.path.insert(0, HERE)

from armlab.world import World
from armlab.cube import CUBE_MM
from blind_map import CAPSULES, seg_dist


def load_detector(path):
    spec = importlib.util.spec_from_file_location("frozen_find_block", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load detector: {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.find_block


def pose_clearance(world, camera, pose_doc, xy):
    """Minimum camera-to-block LOS distance outside the arm capsules, in mm."""
    pose = pose_doc.get("pose", pose_doc)
    joints = np.asarray(pose["joints"], dtype=float)
    base = float(pose["base"])
    base_offset = float(pose.get("base_offset") or 0.0)
    slack = pose.get("slack")
    dq = np.asarray(slack, dtype=float) if slack is not None else None
    kw = {"base_offset": base_offset}
    if dq is not None:
        kw["dq"] = dq

    R, t = world.camera_pose(camera, joints, base, **kw)
    camera_center = -np.asarray(R, float).T @ np.asarray(t, float)

    x, y = map(float, xy)
    target = np.array([[x, y, world.table_height(x, y) + CUBE_MM]], dtype=float)

    parts = dict(zip(("W", "U", "F", "H", "T", "G"),
                     world.parts(joints[:4], base, **kw)))
    points = {name: np.asarray(frame[1], dtype=float) for name, frame in parts.items()}
    gripper_R, gripper_o = parts["G"]
    points["TIP"] = (np.asarray(gripper_o, dtype=float)
                     + np.asarray(gripper_R, dtype=float) @ np.asarray(world.tip_in_G, dtype=float))

    distances = {}
    for start, end, radius in CAPSULES:
        centreline_distance = float(seg_dist(
            camera_center[None, :], target, points[start], points[end]
        )[0])
        distances[f"{start}-{end}"] = centreline_distance - float(radius)
    return min(distances.values()), distances


def find_one(data_dir, stamp, camera, suffix):
    matches = glob.glob(os.path.join(data_dir, f"{stamp}_*_{camera}.{suffix}"))
    if len(matches) != 1:
        raise FileNotFoundError(
            f"Expected exactly one {camera} {suffix} for {stamp}; found {len(matches)}"
        )
    return matches[0]


def markdown_results(rows, threshold, out_path):
    by_cam = defaultdict(list)
    for row in rows:
        by_cam[row["camera"]].append(row)

    lines = [
        "# Issue #8 — camera occlusion / line-of-sight clearance",
        "",
        "## Method",
        "",
        "Ran the frozen `study1_find_block/agent_code/find_block.py` separately on each "
        "tower (`torre`) and webcam image. Each run used that image's adjacent pose JSON "
        "and the corresponding camera key only. The detector result (`None` versus a "
        "block result) is the hit/miss label.",
        "",
        "Clearance is the minimum, over the three arm capsules (`U-F`, `F-H`, `H-TIP`), "
        "of the shortest distance between the camera-to-block-top line segment and the "
        "capsule centreline, minus the capsule radius. It therefore measures the gap "
        "outside the arm model: negative values mean the line segment intersects a "
        "capsule; zero is tangency. The target is the known block centre at "
        "`table_height(x, y) + CUBE_MM`. Camera pose and arm geometry both use the "
        "per-photo `base_offset` and `slack` values.",
        "",
        f"The proposed cutoff is **{threshold:.0f} mm**. There are {len(rows)} camera-look "
        "observations from 50 search looks (two base cameras per look).",
        "",
        "## Results",
        "",
        "| Camera | Detector hits | Misses | Below cutoff | Hits below | Hit rate below | Above/equal cutoff | Hits above | Hit rate above |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for cam in ("torre", "webcam"):
        r = by_cam[cam]
        hits = sum(x["detector_hit"] for x in r)
        misses = len(r) - hits
        low = [x for x in r if x["clearance_mm"] < threshold]
        high = [x for x in r if x["clearance_mm"] >= threshold]
        low_hits = sum(x["detector_hit"] for x in low)
        high_hits = sum(x["detector_hit"] for x in high)
        low_rate = f"{low_hits}/{len(low)} ({100*low_hits/len(low):.1f}%)" if low else "n/a"
        high_rate = f"{high_hits}/{len(high)} ({100*high_hits/len(high):.1f}%)" if high else "n/a"
        lines.append(
            f"| {cam} | {hits} | {misses} | {len(low)} | {low_hits} | {low_rate} | "
            f"{len(high)} | {high_hits} | {high_rate} |"
        )

    lines += ["", "### Clearance distributions", "",
              "| Camera | Outcome | n | Median clearance (mm) | Range (mm) |",
              "|---|---|---:|---:|---:|"]
    for cam in ("torre", "webcam"):
        r = by_cam[cam]
        for hit, label in ((True, "Hit"), (False, "Miss")):
            vals = [x["clearance_mm"] for x in r if x["detector_hit"] == hit]
            if vals:
                lines.append(f"| {cam} | {label} | {len(vals)} | {np.median(vals):.1f} | "
                             f"{min(vals):.1f} to {max(vals):.1f} |")
            else:
                lines.append(f"| {cam} | {label} | 0 | — | — |")

    # The observations revisit five known block locations; report their camera-level outcomes.
    lines += ["", "### Results by known block location", "",
              "These are repeated looks at the same five block locations, not 50 independent "
              "block placements. The counts below are descriptive; they should not be read "
              "as 50 independent trials.", "",
              "| Block XY (mm) | Camera | Looks | Hits | Below cutoff | Hits below |",
              "|---|---|---:|---:|---:|---:|"]
    spots = sorted({tuple(x["block_xy_mm"]) for x in rows})
    for spot in spots:
        for cam in ("torre", "webcam"):
            r = [x for x in by_cam[cam] if tuple(x["block_xy_mm"]) == spot]
            if not r:
                continue
            low = [x for x in r if x["clearance_mm"] < threshold]
            lines.append(f"| ({spot[0]:.1f}, {spot[1]:.1f}) | {cam} | {len(r)} | "
                         f"{sum(x['detector_hit'] for x in r)} | {len(low)} | "
                         f"{sum(x['detector_hit'] for x in low)} |")

    agreement = sum(bool(x["manifest_hit"]) == bool(x["detector_hit"]) for x in rows)
    lines += [
        "",
        "## Interpretation",
        "",
        f"The detector reproduced the `hit` labels in `looks.json` for **{agreement}/{len(rows)}** "
        "camera-look records. This is a useful consistency check, not an independent validation "
        "of the original labels.",
        "",
        "The proposed 32 mm explanation is **not a complete account of the observations**. "
        "The tower camera missed every one of its 50 looks, including looks at or above the "
        "cutoff. The webcam had a higher hit rate at or above 32 mm than below it, but it still "
        "had hits below the cutoff and misses above it. In particular, a clearance above 32 mm "
        "does not guarantee a detection, and a clearance below 32 mm does not guarantee a miss.",
        "",
        "The data revisit only five block locations across multiple base angles. Those repeated "
        "looks share the same physical locations and are not independent samples. Treat the "
        "per-camera proportions and the plot as descriptive evidence, not a general causal "
        "estimate. The result supports arm occlusion as one contributor for the webcam, but "
        "does not support the claim as a universal per-camera rule or as the sole explanation "
        "for missed detections.",
        "",
        "## Reproducing the analysis",
        "",
        "From the repository root, after extracting the search-session data archive, run:",
        "",
        "```bash",
        "python report/scripts/occlusion_check.py \\",
        "  --data /path/to/search_agent_session_nov17/agent_repo/data",
        "```",
        "",
        "The script defaults to the repository's `looks.json`, `untagged_replay_bundle/world.json`, "
        "and frozen `study1_find_block/agent_code/find_block.py`. It rewrites the figure, Markdown "
        "summary, and CSV in the same `report/` locations.",
        "",
        "## Files",
        "",
        "- `figures/occlusion_clearance.png` — hit/miss versus clearance, split by camera.",
        "- `results/occlusion_check.csv` — one row per camera-look, including clearance by arm segment.",
        "- `scripts/occlusion_check.py` — reproducible analysis.",
        "",
    ]
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def make_plot(rows, threshold, out_path):
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.4), sharex=True, sharey=True)
    colors = {True: "#25845b", False: "#b65b4a"}
    rng = np.random.default_rng(8)
    for ax, camera in zip(axes, ("torre", "webcam")):
        r = [x for x in rows if x["camera"] == camera]
        for hit in (False, True):
            vals = [x for x in r if x["detector_hit"] == hit]
            if vals:
                ybase = 1.0 if hit else 0.0
                jitter = rng.uniform(-0.17, 0.17, len(vals))
                ax.scatter([x["clearance_mm"] for x in vals],
                           ybase + jitter, s=43, alpha=0.82,
                           color=colors[hit], edgecolors="white", linewidths=0.45,
                           label="Hit" if hit else "Miss", zorder=3)
        ax.axvline(threshold, color="#343434", linestyle="--", linewidth=1.5,
                   label=f"{threshold:.0f} mm cutoff")
        ax.set_title(f"{camera}  ·  {sum(x['detector_hit'] for x in r)}/{len(r)} hits")
        ax.set_yticks([0, 1], ["Miss", "Hit"])
        ax.set_xlabel("Camera-to-block LOS clearance from arm (mm)")
        ax.grid(axis="x", color="#e5e5e5", linewidth=0.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(frameon=False, loc="best", fontsize=8)
    axes[0].set_ylabel("Frozen find_block result")
    axes[0].set_xlim(min(x["clearance_mm"] for x in rows) - 8,
                     max(x["clearance_mm"] for x in rows) + 8)
    fig.suptitle("Issue #8: detection outcome versus arm clearance", fontsize=14, y=1.02)
    fig.text(0.5, -0.01,
             "Clearance is measured outside the arm capsules; negative values indicate overlap. "
             "Each point is one camera image.",
             ha="center", fontsize=8.5, color="#555555")
    fig.tight_layout()
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    fig.savefig(out_path, dpi=190, bbox_inches="tight")
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", required=True,
                        help="Folder containing <stamp>_<ms>_<camera>.jpg and matching .json files")
    parser.add_argument("--looks", default=os.path.join(ROOT, "study2_search", "agent_code", "looks.json"))
    parser.add_argument("--world", default=os.path.join(ROOT, "untagged_replay_bundle", "world.json"))
    parser.add_argument("--detector", default=os.path.join(ROOT, "study1_find_block", "agent_code", "find_block.py"))
    parser.add_argument("--threshold", type=float, default=32.0)
    parser.add_argument("--figure", default=os.path.join(ROOT, "report", "figures", "occlusion_clearance.png"))
    parser.add_argument("--results", default=os.path.join(ROOT, "report", "results"))
    args = parser.parse_args()

    world = World(args.world)
    find_block = load_detector(args.detector)
    looks = json.load(open(args.looks, encoding="utf-8"))
    rows = []
    for rec in looks:
        camera = rec["cam"]
        if camera not in ("torre", "webcam"):
            continue
        image_path = find_one(args.data, rec["stamp"], camera, "jpg")
        pose_path = find_one(args.data, rec["stamp"], camera, "json")
        pose_doc = json.load(open(pose_path, encoding="utf-8"))
        image = cv2.imread(image_path)
        if image is None:
            raise RuntimeError(f"Could not read image: {image_path}")
        result = find_block({camera: image}, pose_doc["pose"], world)
        clearance, segment_clearances = pose_clearance(world, camera, pose_doc, rec["block"])
        rows.append({
            "stamp": rec["stamp"],
            "camera": camera,
            "base_deg": rec["base"],
            "block_xy_mm": rec["block"],
            "manifest_hit": bool(rec["hit"]),
            "detector_hit": result is not None,
            "detector_xyz": result["xyz"] if result is not None else None,
            "detector_cameras": result["cams"] if result is not None else [],
            "clearance_mm": clearance,
            "clearance_UF_mm": segment_clearances["U-F"],
            "clearance_FH_mm": segment_clearances["F-H"],
            "clearance_HTIP_mm": segment_clearances["H-TIP"],
            "image_file": os.path.basename(image_path),
            "pose_file": os.path.basename(pose_path),
        })

    os.makedirs(args.results, exist_ok=True)
    csv_path = os.path.join(args.results, "occlusion_check.csv")
    fields = ["stamp", "camera", "base_deg", "block_xy_mm", "manifest_hit", "detector_hit",
              "detector_xyz", "detector_cameras", "clearance_mm", "clearance_UF_mm",
              "clearance_FH_mm", "clearance_HTIP_mm", "image_file", "pose_file"]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            out = dict(row)
            for key in ("block_xy_mm", "detector_xyz", "detector_cameras"):
                out[key] = json.dumps(out[key])
            writer.writerow(out)

    make_plot(rows, args.threshold, args.figure)
    md_path = os.path.join(args.results, "occlusion_check.md")
    markdown_results(rows, args.threshold, md_path)
    agree = sum(r["manifest_hit"] == r["detector_hit"] for r in rows)
    print(f"Analysed {len(rows)} camera-look observations; detector/manifest agreement {agree}/{len(rows)}")
    for cam in ("torre", "webcam"):
        r = [x for x in rows if x["camera"] == cam]
        low = [x for x in r if x["clearance_mm"] < args.threshold]
        high = [x for x in r if x["clearance_mm"] >= args.threshold]
        print(f"{cam}: {sum(x['detector_hit'] for x in r)}/{len(r)} hits; "
              f"<{args.threshold:g} mm: {sum(x['detector_hit'] for x in low)}/{len(low)}; "
              f">={args.threshold:g} mm: {sum(x['detector_hit'] for x in high)}/{len(high)}")
    print(f"Wrote {args.figure}, {md_path}, {csv_path}")


if __name__ == "__main__":
    main()
