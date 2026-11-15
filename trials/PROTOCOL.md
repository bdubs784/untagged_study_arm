# Trial protocol

## Before any trial

- Same lighting every session, blinds closed, same lamp.
- 20 trial spots marked on the mat, kept separate from the answer spots and any spot the agent has seen.
- Arm cool, power supply checked, hand near the power switch.

## Tagged baseline (20 picks)

- Plain block with the cap on.
- Grasp mode, flag off, with `--hunt off`, the blind fallback off, `--no-watch` and `--hand-rel`.
- Record each pick: spot, held (yes, no, or None counts as no), attempts, video file.

## Untagged picks (20 picks)

- Before each pick, cap on and take a snap for the answer, then lift the cap straight up without moving the block.
- Same settings as the baseline plus `--locator untagged`.
- Record each pick the same way, plus the agent's answer and the cap answer.

## A pick counts as a success only if

The squeeze test says held **and** the video shows the block lifted.
