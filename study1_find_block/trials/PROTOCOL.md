# Trial protocol

## Before any trial

- Same lighting every session, blinds closed, same lamp.
- 20 paper squares (33 mm, `study1_find_block/trials/spot_squares.pdf`), taped down once (S01-S14 first; S15-S20 added after, each checked
  at 300-350 mm with a cap-on snap before taping), 300-360 mm out, bearing about -30 to +40,
  at least 8 cm apart, away from the answer spots and the mat tags the agent practised on. They stay until the
  untagged picks are done. They sit under the block, so no camera sees them. No pencil marks on the mat. Placing
  the block roughly on the square is enough.
- Order, both runs: S01-S20, one try per square (the first try counts). A square may be moved only before its pick
  counts; then that pick is redone.
- Arm cool, power supply checked, hand near the power switch.

## Tagged baseline (20 picks)

- The new solid block with the cap (tag 7) on. No other tag 7 on the table.
- Grasp mode, flag off: `python3 arm.py grasp --grab $G --hunt off --no-blind --no-watch --hand-rel --height-stop`,
  with `G="--data $HOME/untagged_study_data --grasp-depth 10 --table-margin 15 --hover-clear 0"`.
- Record each pick: spot, raw squeeze (`squeeze_raw` in the run file: held, empty, or not seen, which counts as no),
  attempts, whether Blaine saw it lift. `python study1_find_block/trials/tally_grabs.py <grasp_runs folder>` lists them.

## Untagged picks (20 picks)

- The same block, no cap, on the same squares in the same order. No snap: picks are scored on outcome only.
- Same settings as the baseline plus `--locator untagged`. It searches like the baseline (still stops only, Nov 16).
- Record each pick the same way.

## A pick counts as a success only if

The raw squeeze (`squeeze_raw`) says held **and** Blaine saw the block lifted (watched live; no video was recorded). Not the program's own `RESULT`:
its lift check can turn "not seen" into held from the tag in the tagged runs but never in the untagged ones, and its
after-set-down checks miss blocks that drifted when let go.
