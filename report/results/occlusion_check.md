# Issue #8 — camera occlusion / line-of-sight clearance

## Method

Ran the frozen `study1_find_block/agent_code/find_block.py` separately on each tower (`torre`) and webcam image. Each run used that image's adjacent pose JSON and the corresponding camera key only. The detector result (`None` versus a block result) is the hit/miss label.

Clearance is the minimum, over the three arm capsules (`U-F`, `F-H`, `H-TIP`), of the shortest distance between the camera-to-block-top line segment and the capsule centreline, minus the capsule radius. It therefore measures the gap outside the arm model: negative values mean the line segment intersects a capsule; zero is tangency. The target is the known block centre at `table_height(x, y) + CUBE_MM`. Camera pose and arm geometry both use the per-photo `base_offset` and `slack` values.

The proposed cutoff is **32 mm**. There are 100 camera-look observations from 50 search looks (two base cameras per look).

## Results

| Camera | Detector hits | Misses | Below cutoff | Hits below | Hit rate below | Above/equal cutoff | Hits above | Hit rate above |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| torre | 0 | 50 | 41 | 0 | 0/41 (0.0%) | 9 | 0 | 0/9 (0.0%) |
| webcam | 27 | 23 | 13 | 3 | 3/13 (23.1%) | 37 | 24 | 24/37 (64.9%) |

### Clearance distributions

| Camera | Outcome | n | Median clearance (mm) | Range (mm) |
|---|---|---:|---:|---:|
| torre | Hit | 0 | — | — |
| torre | Miss | 50 | 0.9 | -27.8 to 67.0 |
| webcam | Hit | 27 | 53.7 | 12.0 to 100.4 |
| webcam | Miss | 23 | 87.5 | -21.7 to 209.1 |

### Results by known block location

These are repeated looks at the same five block locations, not 50 independent block placements. The counts below are descriptive; they should not be read as 50 independent trials.

| Block XY (mm) | Camera | Looks | Hits | Below cutoff | Hits below |
|---|---|---:|---:|---:|---:|
| (186.5, 163.8) | torre | 8 | 0 | 8 | 0 |
| (186.5, 163.8) | webcam | 8 | 6 | 1 | 1 |
| (194.2, 79.8) | torre | 8 | 0 | 8 | 0 |
| (194.2, 79.8) | webcam | 8 | 8 | 1 | 1 |
| (217.8, -94.5) | torre | 7 | 0 | 7 | 0 |
| (217.8, -94.5) | webcam | 7 | 3 | 2 | 0 |
| (234.8, -71.0) | torre | 16 | 0 | 12 | 0 |
| (234.8, -71.0) | webcam | 16 | 6 | 6 | 0 |
| (240.5, -239.0) | torre | 11 | 0 | 6 | 0 |
| (240.5, -239.0) | webcam | 11 | 4 | 3 | 1 |

## Interpretation

The detector reproduced the `hit` labels in `looks.json` for **100/100** camera-look records. This is a useful consistency check, not an independent validation of the original labels.

The proposed 32 mm explanation is **not a complete account of the observations**. The tower camera missed every one of its 50 looks, including looks at or above the cutoff. The webcam had a higher hit rate at or above 32 mm than below it, but it still had hits below the cutoff and misses above it. In particular, a clearance above 32 mm does not guarantee a detection, and a clearance below 32 mm does not guarantee a miss.

The data revisit only five block locations across multiple base angles. Those repeated looks share the same physical locations and are not independent samples. Treat the per-camera proportions and the plot as descriptive evidence, not a general causal estimate. The result supports arm occlusion as one contributor for the webcam, but does not support the claim as a universal per-camera rule or as the sole explanation for missed detections.

## Reproducing the analysis

From the repository root, after extracting the search-session data archive, run:

```bash
python report/scripts/occlusion_check.py \
  --data /path/to/search_agent_session_nov17/agent_repo/data
```

The script defaults to the repository's `looks.json`, `untagged_replay_bundle/world.json`, and frozen `study1_find_block/agent_code/find_block.py`. It rewrites the figure, Markdown summary, and CSV in the same `report/` locations.

## Files

- `figures/occlusion_clearance.png` — hit/miss versus clearance, split by camera.
- `results/occlusion_check.csv` — one row per camera-look, including clearance by arm segment.
- `scripts/occlusion_check.py` — reproducible analysis.
