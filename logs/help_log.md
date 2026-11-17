# Help log

Every time we help the experiment agent, add a row. Give the smallest help that gets it unstuck.

Levels: **1** a hint with no answer, **2** a direction that says what to try, **3** we wrote or fixed code.

| Date and time | Session | What it was stuck on (or asked) | What we told it | Level | Notes |
| --- | --- | --- | --- | --- | --- |
| 2026-11-16 19:21 UTC | agent session 1 (dd3b9aa8) | Not stuck: it asked (AskUserQuestion) whether the test blocks would be the same pale cream colour or any solid colour | "Same cream blocks" (picked from its options) | 1 | A fact about the test conditions, not a method hint. Its code relies on the cream colour, so the trials used the same cream block |
| | | | | | |

## Data requests (not help)

When the agent asks us to move, add, remove or turn blocks (the brief offers this), log it here, not above. It changes what the cameras see, not what the agent knows.

| Date and time | Session | What it asked for | What we did | Photos it took after |
| --- | --- | --- | --- | --- |
| 2026-11-16 19:38 UTC (placed 19:40) | agent session 1 (dd3b9aa8) | Request 1: block 1 centred on tag 123 (edges parallel), block 2 on tag 128 turned 45 deg (diamond), block 3 on tag 117 (parallel), others removed; then looks and hovers | Placed as asked by hand (about +-2 mm, +-2 deg). Arm woken, lab mode --lab-motion. Tags 123 / 128 / 117 are 347 / 334 / 441 mm out | 4 looks, 15 hovers (19:40-20:03) |
| 2026-11-16 20:03 UTC (placed 20:06) | agent session 1 (dd3b9aa8) | Request 2: block 1 centred on small tag 474 (parallel), block 2 on tag 129 (parallel), block 3 on tag 106 turned 45 deg; arm on for looks, then each block hovered once directly above and twice ~8 mm off | Placed as asked by hand (about +-2 mm, +-2 deg), arm woken, lab mode --lab-motion. Tag 106 is at bearing ~-80, outside the base range (-57..+90) | 4 looks, 9 hovers (20:06-20:21) |
| | | | | |
