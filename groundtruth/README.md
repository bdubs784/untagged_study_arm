# Ground truth

The cap answer-spot script, the cap measurements (lid plus tag thickness, measured tag size), and the answer manifest. The answers themselves live on Google Drive and are never given to the experiment agent.

## The cap's tag

`cap_tag7_30mm.pdf` (made by `make_cap_tag.py`; `--check` renders it and confirms every copy decodes as id 7 at 30 mm): six copies of tag36h11 id 7 with a 30.0 mm black square, a dashed cut line one white cell out, and a 100 mm ruler. Print at 100% ("Actual size"), check the ruler and the black square with calipers, and reprint if either is off. The arm already uses this tag (`TARGET_TAG = 7`, `TAG_MM[7] = 30.0` in `arm/pi/armlab/config.py`); never change `TAG_MM`. Never have the cap and the old tagged block on the table at once: both are id 7.
