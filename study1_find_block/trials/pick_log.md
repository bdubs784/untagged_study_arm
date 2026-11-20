# Pick log

One row per pick. Tagged baseline first (new solid block with the cap on), then untagged (same block, no cap, `--locator untagged`). Same squares, same order: S01-S20, one try per square. A pick counts only if the raw squeeze says held **and** Blaine saw the block lifted (watched live; no video was recorded). `python study1_find_block/trials/tally_grabs.py <grasp_runs>` fills in the squeeze from the run files.

Flags for every pick: `$G --hunt off --no-blind --no-watch --hand-rel --height-stop` (plus `--locator untagged` for the untagged run).

## Tagged baseline

| Spot | Run file (grasp_...json) | Raw squeeze | Seen lifted (live) | Notes |
| --- | --- | --- | --- | --- |
| S01 | grasp_20261116_163324 | held | yes (Blaine, Nov 16) |  |
| S02 | grasp_20261116_165028 | held | yes (Blaine, Nov 16) | square moved (277-280 mm, +37). Crashed on the set-down after the squeeze (ESP32 reply missing 'a'). 165225 is a second try on the same square (held), not counted |
| S03 | grasp_20261116_163423 | held | yes (Blaine, Nov 16) |  |
| S04 | grasp_20261116_163541 | held | yes (Blaine, Nov 16) |  |
| S05 | grasp_20261116_163637 | held | yes (Blaine, Nov 16) |  |
| S06 | grasp_20261116_165328 | held | yes (Blaine, Nov 16) | square moved (362 mm, +29) |
| S07 | grasp_20261116_163817 | - | | stopped before the hover: hand turn too close to the block |
| S08 | grasp_20261116_163856 | held | yes (Blaine, Nov 16) |  |
| S09 | grasp_20261116_165543 | held | yes (Blaine, Nov 16) | square moved twice: 165445 at 216 mm (no camera saw it at the hover) was before the second move, not counted; now 348 mm, +37 |
| S10 | grasp_20261116_164027 | held | yes (Blaine, Nov 16) |  |
| S11 | grasp_20261116_164141 | - | | no camera saw the block at the hover |
| S12 | grasp_20261116_164241 | - | | no camera saw the block at the hover |
| S13 | grasp_20261116_164339 | held | yes (Blaine, Nov 16) |  |
| S14 | grasp_20261116_164426 | held | yes (Blaine, Nov 16) |  |
| S15 | grasp_20261116_170410 | held | yes (Blaine, Nov 16) | 360 mm, -8 |
| S16 | grasp_20261116_170511 | held | yes (Blaine, Nov 16) | 290 mm, -8 |
| S17 | grasp_20261116_170607 | held | yes (Blaine, Nov 16) | 286 mm, -21 |
| S18 | grasp_20261116_170714 | held | yes (Blaine, Nov 16) | 314 mm, -24 |
| S19 | grasp_20261116_170826 | held | yes (Blaine, Nov 16) | 278 mm, -45 |
| S20 | grasp_20261116_170953 | held | yes (Blaine, Nov 16) | 284 mm, +49 |

## Untagged

| Spot | Run file (grasp_...json) | Raw squeeze | Seen lifted (live) | Notes |
| --- | --- | --- | --- | --- |
| S01 | grasp_20261116_172445 | held | yes (Blaine, Nov 16) | 172320 before it had the cap still on (4 tag-7 sightings): not counted |
| S02 | grasp_20261116_172617 | held | yes (Blaine, Nov 16) |  |
| S03 | grasp_20261116_172724 | held | yes (Blaine, Nov 16) |  |
| S04 | grasp_20261116_172829 | held | yes (Blaine, Nov 16) |  |
| S05 | grasp_20261116_172931 | held | yes (Blaine, Nov 16) |  |
| S06 | grasp_20261116_173103 | held | yes (Blaine, Nov 16) |  |
| S07 | grasp_20261116_173221 | - | | stopped before the hover: hand turn too close (same as tagged) |
| S08 | grasp_20261116_173306 | held | yes (Blaine, Nov 16) |  |
| S09 | grasp_20261116_173406 | held | yes (Blaine, Nov 16) |  |
| S10 | grasp_20261116_173518 | held | yes (Blaine, Nov 16) |  |
| S11 | grasp_20261116_173657 | held | yes (Blaine, Nov 16) |  |
| S12 | grasp_20261116_175955 (redo) | empty | no (Blaine, Nov 16) | as run: search found nothing (harness gap). Redo after the search fix: found at base +51, 245 mm; went in, squeeze empty -> fail |
| S13 | grasp_20261116_180153 (redo) | held | yes (Blaine, Nov 16) | as run: search found nothing (harness gap). Redo after the search fix: found at base +63, 278 mm; held |
| S14 | grasp_20261116_173955 | held | yes (Blaine, Nov 16) |  |
| S15 | grasp_20261116_174058 | held | yes (Blaine, Nov 16) |  |
| S16 | grasp_20261116_174227 | held | yes (Blaine, Nov 16) |  |
| S17 | grasp_20261116_174336 | held | yes (Blaine, Nov 16) |  |
| S18 | grasp_20261116_174454 | held | yes (Blaine, Nov 16) |  |
| S19 | grasp_20261116_174611 | held | yes (Blaine, Nov 16) |  |
| S20 | grasp_20261116_174723 | held | yes (Blaine, Nov 16) |  |

**Note (Nov 17):** S20 was placed at S01's position with the block turned, not on a square of its own: 19 distinct positions over the 20 picks of each run.
