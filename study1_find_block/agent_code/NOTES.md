# Finding the plain block: notes

## Scene (16 Nov, first photos)
- The blocks are pale cream (the user confirmed the test uses the same cream blocks). The table has a black mat with
  white sheets of AprilTag 36h11 tags; the arm carries white printed parts and tag holders, there is a wooden chair,
  an orange ribbon cable, and wood behind the table.
- Lab, relative to the picture's own white (median of the brightest 10%): cream is db = +5..15, da = 0..5;
  paper and white plastic are db = -3..3; wood is db 13..43 with higher da and darker. The tower camera's margin is
  thin (block db ~ +5..8 at base 0).
- The world model alone puts table tags 12–28 px off (≈5–7 mm) even with slack and base_offset applied, worst for
  the gripper camera at the hover (26 px).

## Method (attempt 1)
1. **Camera pose from table tags.** Detect AprilTag 36h11 tags, keep the ones on the table (part W in world.json).
   Then fit a small turn and shift of the camera to them (damped Gauss-Newton, soft-L1, with a prior of 3° / 15 mm
   toward the model pose). Tag residuals drop from 13–28 px to 2–3 px in every photo so far.
2. **Cream map** per pixel (soft thresholds on db, da and L/Lwhite).
3. **Coarse search:** a 6 mm grid on the table plane. Each grid point scores the mean cream at points inside the
   block's volume (an inner cylinder, so yaw doesn't matter). Local maxima become candidates.
4. **Fit (x, y, yaw):** first the silhouette (convex hull of the 8 projected corners) against the cream map by
   pattern search from 4 starting yaws. Then the visible box edges against image gradients, plus the silhouette term,
   which pins down the yaw.
5. **Accept** a fit if fill > 0.6 (cream inside), leak < 0.25 (cream in a band just outside: rejects wood and big
   white areas) and seen > 0.6 (inside the picture).
6. **Arm:** a capsule model of the arm (per part, in part frames) is projected. Candidates that are almost entirely
   (>97%) behind it are skipped. The fit itself uses all pixels, because zeroing the masked pixels hid block A in the
   base-0 webcam photo, which is mostly visible. The share clear of the arm is used as a merge weight, since yaw from
   a partly hidden block is unreliable (16.5° there vs ~4° from clear views).
7. **Merge** fits across cameras within 30 mm. Weight = (fill - leak) * (0.1 + clear), x10 for the gripper camera.
   A block seen by the gripper camera comes first (at a hover it's the one under the hand), then by confidence.

## Results so far (no ground truth yet: consistency across views only)
- Block A: (365.5..368.0, 124..128.5) from 5 photos (torre and webcam, base 0 / -40 / hover). Yaw 3.1..5.9° from
  clear views.
- Block B: webcam -40 gives (234.2, 154.0) / -29.9°; gripper at hover gives (235.0, 151.8) / -32.6°.
- Block C: (197.5, 235.6) / -38.1° from webcam -40.
- About 0.2–1.6 s per photo on this machine (24 cores). The Pi will be slower: speed work is still to do.

## Ground truth session (12:40): blocks centred on mat tags
Block 1 on tag 123 (308, 41), parallel to the tag; block 2 on tag 128 (224, -236), turned ~45°; block 3 on tag 117
(407, -29), parallel. Looks at 0, -40, 30, -57; hovers over (308, 41), (224, -236) and (315, 30).
- Tower cameras, every view that found a block: 0.4–5.6 mm, yaw within ±3° from views clear of the arm. Views
  mostly behind the arm (clear < 0.5) reached 6–9° once. Every "no result" view checked: the blocks were behind
  the arm or out of the picture (drawn from the truth: untagged/scratch/gt_sheet.jpg).
- Hand camera at the hover: 3.1–4.9 mm. That is too close to the 5 mm target. The hover pictures hold almost no
  whole table tags (big 30 mm tags, cut off at the edges, blurred), so the hand camera runs on the arm model alone.
- Block 2 was missed by the hand camera at first: its top was in the hand's shadow (L/Lwhite 0.35–0.5) and its b*
  drops with brightness. Fix: colour per unit brightness (db, da scaled by Lwhite/L, floor at L/Lwhite 0.28).

## Speed (attempt 2)
Single core here: 0.6–1.8 s per picture before. Changes:
- fit at half resolution;
- tags looked for only around the top 3 candidates (a whole tower picture holds 50+ tags: 150–200 ms);
- cheap silhouette stage, then quality check, and the edge stage only for real candidates;
- vectorised edge score, cv2.mean for the silhouette;
- 8 mm coarse grid, 21 sample points.
Now 0.02–0.31 s per picture and 0.63–0.74 s for a 3-camera call on one core here. Time guard: once a block is
found, no new work starts after 0.7 s. The hand camera goes first.

## Hand camera pose (attempt 3)
11 hovers over the 15 mm tag field (12:52–12:54; (288, 127) was refused as too low), plus the earlier hover with
tags. The hand camera's real pose comes from PnP on all the tags it sees.
- Model alone at block-top height: 0.2–8.2 mm at the image centre, and up to 10 mm somewhere in the image. The
  camera centre is 4–10 mm higher than the model says. A tilt of about 1.5–2.3° about camera x flips sign between
  wrist rotate 0 and ~110.
- A fixed correction (camera mount 6 dof, or mount plus joint offsets 10 dof) fitted on the tags does not carry
  over: leave-one-out mean 4.9 / 4.0 mm, max 8.7 / 7.3. The error changes from hover to hover, so it has to be
  measured in each picture.
- Detected tags in a hover picture are too few when the hover is over the big 30 mm tags (0–1 whole tags).
- **What works: aligning the picture to the drawn table.** The table's tags (36h11 patterns, known positions) are
  drawn as the model camera would see them. The undistorted picture is aligned to that drawing with a homography
  (cv2.findTransformECCWithMask; masks: the drawn tags, minus the hand and the candidate blocks). Before ECC
  there is a coarse shift search (correlation of high-passed images, ±24 px at 1/8 size): the model can be half a
  tag pitch out and the grid repeats. The best 3 shifts each get a coarse ECC, the best of them a fine ECC. The
  homography moves sample table points to where they are, and PnP gives the pose. Kept only if cc > 0.8 and the
  correction is < 25 mm at block height.
- Result (truth = PnP on all tags, worst point over a 3x3 grid of the picture at block-top height): mean 1.1 mm,
  max 1.8 mm when it locks (model alone: mean 6.4, max 10.0). About 50–150 ms on one core at 1/4 scale.
- One plane leaves tilt and sideways shift nearly traded off: at 1/4 vs 1/2 scale the camera centre differed by
  6 mm with the same cc. Only about a quarter of that reaches the block-top plane (50.8 mm above a camera ~195 mm up).
- The hand camera sees the block's sides as a cream strip outside the top face, so its leak limit is 0.4 (tower
  cameras 0.25).
- Blocks on tags (vs tag centre): hover 1 over block 1: 2.4 mm; block 2: 1.5 mm; offset hover over block 1:
  4.3 mm. The tower cameras put block 1 about 1 mm from the tag centre, at (307.1, 41.5), so those are about
  1.8 / – / 4.1 mm. The offset hover sees little texture (one 30 mm tag and pieces); that is the weak case.

## Layout B and the sparse-texture case (attempt 4)
Blocks placed by hand (±2 mm, ±2°): block 1 on 15 mm tag 474 (246.6, 136.2), parallel; block 2 on 30 mm tag 129
(185.2, -282.5), parallel; block 3 on tag 106 (15.2, -332.2), turned 45°. Looks at -40, 30, 60, 0; hovers right
above blocks 1 and 2 and 8 mm off in x and in y. All three hovers over block 3 were refused (arm too low).
- The hand-camera alignment with a free PnP was bad around block 2 (three hovers 2.6–7.3 mm off, spread 7 mm).
  Only one whole tag there (128). The alignment did fit the table (tag 128 to 3–21 px; model 36–53 px), but
  the camera centre walked 15–36 mm along the tilt/shift trade-off.
- The model alone was very consistent from hover to hover (spread 0.3–1.2 mm), so its centre error repeats for
  nearby poses.
- **Fix:** keep the camera centre at the model's (prior σ 1 mm) and let the table alignment set the rotation. A
  centre error of up to 10 mm costs at most ~2.6 mm at the block top. Tag-rich hovers: mean 0.69, max 1.81 mm
  (free PnP: 0.80 / 1.76). Spread over hovers of the same block: 0.6 / 1.2 / 2.1 mm (free: 2.8 / 0.2 / 7.1).
- Tower-camera fits, 60 labelled: true leak ≤ 0.19, false (chair leg, floor, wood, white plastic) ≥ 0.23 with
  weaker edges. New tower rule: fill > 0.6, leak < 0.21, edge > 4, seen > 0.6. Fills of 0.43–0.55 (block mostly
  behind the arm) were found 5–35 mm off with yaw up to 35° wrong, so they are left out: None, so the caller can
  look again.
- Table filter: candidates only within 80 mm of the table tags' hull (a chair leg beyond the far edge had been
  taken for a block 430 mm out).
- Ranking between blocks: best single view's (fill - leak) * (0.3 + 0.7 clear), +0.1 per extra camera agreeing;
  the hand camera's block first.

### Whole calls, both layouts (untagged/scratch/evalsets.py; truth = tag centres, hand-placed ±2 mm)
- tower cameras at looks: n=4, max 4.0 mm, yaw max 3.3°
- tower cameras at hovers: n=10, max 4.1 mm, yaw max 4.6°
- hand camera at hovers: n=9, max 3.6 mm (mean 1.8), yaw max 2.4°
- all three cameras at hovers: n=17, max 3.6 mm, yaw max 4.6°
- None where every block was behind the arm, out of the picture, or only a sliver at the edge (checked by drawing
  the truth: untagged/scratch/gtB.jpg).
- Time on one core here: 0.1–0.65 s per call.

## To do
- Timing on the real Pi (one core here: up to 0.65 s per 3-camera call).
- Yaw from the tower cameras is the tightest margin (worst 4.6° against 5°).
