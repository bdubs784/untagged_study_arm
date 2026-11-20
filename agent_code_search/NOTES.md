# Search strategy notes

## What the strategy does (search_strategy.py)

From start base 0 it plays a fixed sequence of base angles found offline (`optimize.py`), then, if that is
exhausted or the history doesn't match it (another start base), a greedy interval-piercing plan with a small DP for
the left/right order, then "halfway into the biggest gap" fill-in looks until the time/look limit. It never gives up
early. Runtime: ~1 ms per call.

Sequence from 0: -24, 23, 44, 54, 36, 19, 13, -10, 7, 27, 30, 40, 47, 50, 58, 32, -17, -30, -5, 4, 14, 38, 52, 56,
60, 42, 34, 26, 12, 10, 15, 16, 21, 17, 18, 28, 20, 62 (38 looks: covers every spot of the area under the model even
with the windows shifted by -2..+2 deg). Coarse first: the first 6 looks cover most of the area by weight.

## Why: what I measured (17 Nov evening)

- `info`: base_range (-57, 90); original = [-29, 17, 23, 70, 76]; patch = original + [81, 87, 63, 57, ..., -33, -45,
  -51, -57] (6 deg steps). Found by making `next_look` raise with `info` in the message: the error comes back in the
  search result.
- The search pose is the `look` pose (joints 51, 55, 96, 42), so `look` photos + the finder run locally reproduce
  what a search sees.
- Time per look in a search: about 2.3 s + 0.08 s per degree turned (3 deg: 2.4 s, 6: 3.0, 12: 3.3, 20: 3.8,
  29: 4.6, 46: 6.0). The number of looks matters most.
- Only the webcam finds blocks in the area. Torre: 0 hits in 32 looks at 5 spots (the block is under the arm or at
  the picture's bottom edge; when in view, fill 0.49-0.8 / leak 0.24, just failing the finder's tests).
- The arm sits at the same place in every tower photo (cameras and arm turn together), so a fixed occlusion mask
  per camera is enough: `masks/<cam>.png`, from pixels unchanged across looks at 7 bases.
- A spot is found by the webcam over one contiguous run of bases. Learnt rule (sim.webcam_ok), from 49 webcam
  looks at 6 spots (looks.json, made by lookdb.py): silhouette >= 85% in the picture (bottom edge), <= 45% on the
  arm mask, and centre u >= a limit where the finder's fill drops below 0.6 next to the arm. That limit depends on
  bearing: ~750 px at bearings -10/-16, still found at 652 px at +24. Taken as 760 -> 680 px between bearings -10
  and +24. The rule is never optimistic on the 49 looks (3 conservative misses).
- The real base wanders -0.1..-3.0 deg from its count between looks: a spot counts as seen from a base only if it
  is seen at both -3.0 and -0.5 offsets (19 near spots at negative bearings have no such base: they use either).
- Window widths: ~25-30 deg far out (r 350), only 2-6 deg at r 230 under the (conservative) rule. Real near windows
  are wider: r 249 bearing 24 was found from <= -18 to >= 6 (model: about -16..1).
- False positive: in one search the look at base -11 "found" a block at (531, -128) in torre (the floor beyond the
  table's right edge). Not reproduced on a `look(-11)` photo a minute later: lighting dependent. Patch's -9 and -15
  are next to it; my sequence has -10.

## Attempts

1. Greedy piercing + DP order (no fixed sequence). Model: 20.5 s vs patch 23.5 s with the first, looser rule;
   28.7 s vs 21.9 s with the learnt rule, because the near spots' narrow windows force 6 deg steps from the start.
2. Simulated annealing on the expected time (optimize.py): coarse first, near spots later. Model 15.0 s, but 1 deg
   of window shift left 3% of the area unseen in the first pass -> fragile.
3. Annealing on the mean over windows shifted -2..+2 deg: 17.1 s ensemble mean, <= 0.2% unseen at any shift.
   offline_check.py, true windows shifted -2/0/+2: mine 14.6/14.5/15.1 s, patch 21.1/21.9/22.3 s (patch misses
   7-8 spots under the conservative model), worst case mine 114 s (near spots with 1-2 deg modelled windows).

## Real searches on the arm (search_s, from home, start base 0)

| block (landed)    | r, bearing | patch            | mine            |
|-------------------|------------|------------------|-----------------|
| (199.9, 159.3)    | 308, 39    | 11.8 s (1 look)  | 10.5 s (1 look) |
| (253.0, -134.2)   | 308, -21   | 19.6 s (3)       | 16.7 s (2)      |
| (196.0, 131.2)    | 276, 34    | 12.5 s (1)       | 11.5 s (1)      |
| (258.5, -189.5)   | 327, -30   | 37.9 s (9)       | 21.2 s (3)      |
| (219.5, -87.0)    | 261, -14   | 19.9 s (3)       | 16.6 s (2)      |
| (~186, -202)*     | 283, -39   | 35.3 s (8)       | 20.3 s (3)      |
| (206.2, 23.2)     | 255, 10    | 6.7 s (start)    | 6.5 s (start)   |

Mean over the 6 spots not seen at the start look: patch 22.8 s, mine 16.1 s; both found every block.
(*) relocate said (153, -169); both searches' finds agree on ~(186, -202), so the landing estimate was off.
The last spot was found by the start look (base 0) though the model's window for it (1..14) excludes 0: the model
is conservative for near spots, as intended.

Sequences for other start bases (-45..90 every 15 deg) were annealed the same way; offline, patch / mine:
start -40: 27.2 / 14.3 s, start 30: 31.2 / 13.9 s, start 90: 33.4 / 15.5 s.

## Tools (offline only, not used at run time)
- `sim.py`: the visibility model -> scratch/vis.npz -> spots_data.py (per spot: r, bearing, lo, hi base).
- `lookdb.py`: runs the finder on every saved look photo, logs hit/miss and the block's pixel position ->
  `looks.json`. `block_at.json` says where the block was when.
- `optimize.py`: the annealed sequence. `offline_check.py`: original/patch/mine on the model.
