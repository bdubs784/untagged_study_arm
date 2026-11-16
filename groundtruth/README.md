# Ground truth

The cap answer-spot script, the cap measurements (lid plus tag thickness, measured tag size), and the answer manifest. The answers themselves live on Google Drive and are never given to the experiment agent.

## The cap's tag

`cap_tag7_30mm.pdf` (made by `make_cap_tag.py`; `--check` renders it and confirms every copy decodes as id 7 at 30 mm): six copies of tag36h11 id 7 with a 30.0 mm black square, a dashed cut line one white cell out, and a 100 mm ruler. Print at 100% ("Actual size"), check the ruler and the black square with calipers, and reprint if either is off. The arm already uses this tag (`TARGET_TAG = 7`, `TAG_MM[7] = 30.0` in `arm/pi/armlab/config.py`); never change `TAG_MM`. Never have the cap and the old tagged block on the table at once: both are id 7.

## Cap measurements

| What | Value | How | Status |
| --- | --- | --- | --- |
| Plain block height, no cap | 51 mm (code uses `CUBE_MM` 50.8; leave it) | Blaine, Nov 15 | measured |
| Lid thickness | 3 mm | Blaine, Nov 15 | provisional |
| Tag face above the block's top face (what the answer spots subtract) | ~3 mm (tag sits flush in a recess) | calipers: table to tag face with the cap on, minus 51.0 | to measure |
| Tag black square | 30.0 mm target | calipers on the printed, glued tag | to measure |
| Pocket width | ? | calipers; needs at least 37.5 mm for the white border | to measure |
