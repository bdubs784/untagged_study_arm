# Ground truth

The cap answer-spot script, the cap measurements (lid plus tag thickness, measured tag size), and the answer manifest. The answers themselves live on Google Drive and are never given to the experiment agent.

## The cap's tag

`cap_tag7_30mm.pdf` (made by `make_cap_tag.py`; `--check` renders it and confirms every copy decodes as id 7 at 30 mm): six copies of tag36h11 id 7 with a 30.0 mm black square, a dashed cut line one white cell out, and a 100 mm ruler. Print at 100% ("Actual size"), check the ruler and the black square with calipers, and reprint if either is off. The arm already uses this tag (`TARGET_TAG = 7`, `TAG_MM[7] = 30.0` in `arm/pi/armlab/config.py`); never change `TAG_MM`. Never have the cap and the old tagged block on the table at once: both are id 7.

## Cap measurements

| What | Value | How | Status |
| --- | --- | --- | --- |
| Plain block height, no cap | 51 mm (code uses `CUBE_MM` 50.8; leave it) | Blaine, Nov 15 | measured |
| Lid thickness | 3 mm | Blaine, Nov 15 | provisional |
| Tag face above the block's top face (what the answer spots subtract) | **4.5 mm** (block 50.5, block + cap to the tag face 55.0) | calipers, Blaine, Nov 16 | measured (spots A01-A12 were taken with 3.0: score with `--offset-mm 4.5`) |
| Tag black square | 30.0 mm target | calipers on the printed, glued tag | to measure |
| Pocket width | ? | calipers; needs at least 37.5 mm for the white border | to measure |

## Answer spots (`answer_spot.py`)

Runs on the Pi with the arm parked; moves nothing. Cap on → read tag 7 (median of 5 looks) → cap off → one fresh raw picture per camera plus the pose the agent would get → cap on → read again. Kept only if the two cap-on reads agree within 1 mm sideways, 1 mm in height and 1°. The answer (the block's top-face centre: the tag lowered by `--offset-mm`) goes to `<data>/answers/<spot>_<time>/answer.json` with the pictures and `pose.json`; `<data>/answers/manifest.json` lists files and md5s only, and is the part that gets committed. Answers and pictures go to Google Drive, never into the agent's repo.

```bash
scp study1_find_block/groundtruth/answer_spot.py blaine@raspberrypi:~/untagged_study_arm/   # laptop
cd ~/untagged_study_arm && python3 answer_spot.py --spot A01 --offset-mm 3.0   # Pi: use the measured offset
```

Don't run it while `arm.py` runs (same cable). The hover answers (same joints as the agent's hover look) need lab mode, which moves the arm. `test_answer_spot.py` checks the arithmetic.
