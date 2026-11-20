# Offline replay: reproduce the accuracy result without the arm

Reruns the experiment agent's frozen `find_block` (commit `a7a593a`) on the saved answer-spot photos and scores it against the truth measured with the tagged lid. This reproduces the go/no-go numbers. The live pick trials need the arm and can't be replayed; their run files are in the bundle's source data, and the outcomes are in `study1_find_block/trials/pick_log.md`.

## What you need

- This repo. The replay uses `arm/pi/` (the world model loader and the banned-word scan) and `study1_find_block/scoring/`.
- Python 3.11 and `pip install -r study1_find_block/replay/requirements.txt`.
- The data bundle `untagged_replay_bundle.zip` (22.5 MB, on the repo's [Releases](https://github.com/bdubs784/untagged_study_arm/releases) page). It holds:
  - every answer spot's plain photos, the arm's pose, and the truth (`answer.json`);
  - the world model;
  - the agent's `find_block.py`;
  - the answers `find_block` gave on the Pi;
  - `MD5SUMS.txt`.

## Run

```
unzip untagged_replay_bundle.zip
python study1_find_block/replay/replay.py untagged_replay_bundle
```

It takes about 30 seconds and has three steps:

1. **Run the agent's code.** `study1_find_block/scoring/run_agent.py` runs `find_block` on each spot's plain photos. `find_block` never sees `answer.json`. The agent's code first goes through the same banned-word scan the arm uses.
2. **Score it.** `study1_find_block/scoring/score.py` scores the answers with the measured lid offset (4.5 mm), twice:
   - with the agreement limits the spots were kept with (2 mm / 1.5°);
   - with the original 1 mm / 1°.

   Spots whose own tag fit was over 3 px are skipped as untrustworthy truth.
3. **Compare with the Pi.** `study1_find_block/scoring/compare_answers.py` checks this machine's answers against the Pi's.

## Expected output

| Scoring | Result | Median error |
| --- | --- | --- |
| Limits used (2 mm / 1.5°) | 9 of 10 pass (GO, needs 70%) | 3.9 mm |
| Original limits (1 mm / 1°) | 7 of 7 pass | 3.5 mm |

The one fail is A04, on turn: 5.7° against a 5° limit. The comparison prints "24 of 24 spots the same" (0.00 mm apart). That was the result on a Windows laptop (numpy 2.4.6, OpenCV 4.14) as well as on the Pi.

## Rebuilding the bundle

From a copy of the Pi's `~/untagged_study_data` and the frozen `find_block.py` (its md5 is checked):

```
python study1_find_block/replay/make_bundle.py --data <pi data copy> --agent <find_block.py> --out untagged_replay_bundle
```
