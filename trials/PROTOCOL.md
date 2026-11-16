# Trial protocol

## Before any trial

- Same lighting every session, blinds closed, same lamp.
- 20 trial spots marked on the mat, kept separate from the answer spots and any spot the agent has seen.
- Arm cool, power supply checked, hand near the power switch.

## Tagged baseline (20 picks)

- Blaine's old tagged block (tag 7). The cap is only for grading and is never on during a pick, and never on the
  table at the same time as the tagged block (both are id 7).
- Grasp mode, flag off: `python3 arm.py grasp --grab $G --hunt off --no-blind --no-watch --hand-rel --height-stop`,
  with `G="--data $HOME/untagged_study_data --grasp-depth 10 --table-margin 15 --hover-clear 0"`.
- Record each pick: spot, raw squeeze (`squeeze_raw` in the run file: held, empty, or not seen, which counts as no),
  attempts, video file. `python trials/tally_grabs.py <grasp_runs folder>` lists them.

## Untagged picks (20 picks)

- Before each pick, cap on and take a snap for the answer, then lift the cap straight up without moving the block.
- Same settings as the baseline plus `--locator untagged`.
- Record each pick the same way, plus the agent's answer and the cap answer.

## A pick counts as a success only if

The raw squeeze (`squeeze_raw`) says held **and** the video shows the block lifted. Not the program's own `RESULT`:
its lift check can turn "not seen" into held from the tag in the tagged runs but never in the untagged ones, and its
after-set-down checks miss blocks that drifted when let go.
