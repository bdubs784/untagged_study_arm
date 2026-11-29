# Facts and numbers

AI-assisted analysis record: numbers, caveats and where each one comes from, compiled with Claude Code from the data,
the run files and the agents' notes. Replaces `project_brief.md` (study 1)
and `report_material.md` (study 2), which are in the git history. Dates are 2026.

## Setup

| | |
| --- | --- |
| Arm | 5 joints (base pan, 3 pitch, wrist roll) + gripper; hobby servos with no encoders; ESP32 driver, Raspberry Pi controller |
| Pi software limits | Python 3.11, numpy 1.24.2, the Pi's own OpenCV; no scipy, no trained models |
| Cameras | 3: `torre` and a webcam on a tower, one on the gripper; all turn with the base |
| World model | `world.json`: camera poses, ~170 table AprilTags at known positions, arm geometry, finger model |
| Block | 39.7 × 39.7 × 50.5 mm (calipers), cream. Tagged lid (tag 7) adds 4.5 mm |
| Grasp program | search → hover + close look → grab → squeeze check. Safety map, table check and firmware limits unchanged |
| Lab mode (agent motion) | token, lock file (never runs with the grasp program), 66 mm table clearance, shoulder ≤ 55 °C, 10 min motion then 4 min rest; from Nov 17 the arm goes home after 60 s idle |

## Study 1: `find_block` (Nov 16)

**Agent and session** (transcript on Releases; `study1_find_block/agent_code/NOTES.md`; `logs/help_log.md`)

| | |
| --- | --- |
| Agent | fresh Claude Code session, Claude Opus 5.5 (pinned), WSL2 sandbox |
| Allowed network | Claude API and the MCP server only |
| Files | read-only world model; reads only in its folder; edits only in `untagged/`; skills, plugins, memory, sub-agents off |
| Sandbox test | passed before the session |
| Tools | `photo(cam)`, `look(base_angle)`, `hover(x, y)` |
| Brief | task, contract `find_block(images, pose, world) -> {xyz, yaw_deg, cams} or None`, block size, ~1 s per call budget, Pi library versions; no method hints |
| Length | ~1 h (19:19–20:21 UTC), 175 replies |
| Tool calls | Bash 119, Read 53, hover 25, look 12, Edit 6, Write 3, question 1 |
| Changes to `find_block.py` | 35 (2 writes, 6 edits, 27 shell patches); its check script run 23 times |
| Help from us | 1 question (block colour: same cream), 2 block placements on table tags (tags 123/128/117 and 474/129/106), 3 requests to turn the arm back on |
| Refused tool calls | 4 hovers, below the 66 mm table clearance |
| Cost | 174k output, 33.3M cache-read, 351k cache-write tokens ≈ $12–13 API-equivalent |
| Output | `find_block.py`, 891 lines, frozen at `a7a593a`; imports only time, numpy, cv2 (banned-word scan + code check) |

**What it found by itself** (its `NOTES.md`)
- Table tags in its photos were 12–28 px (≈5–7 mm) off the world model. It fitted each camera's pose to the tags per
  photo: tower/webcam to 2–3 px; hand camera 6.4 → 1.1 mm mean. A one-time correction didn't carry over between hovers.
- Its own estimate of its accuracy: max 3.6–4.1 mm, worst yaw 4.6° against a 5° bar (its tightest margin).
- Other fixes: shadow on the block top; a chair leg taken for a block (table filter); mostly hidden blocks return
  `None` instead of a guess.

**Plugging it in:** `--locator untagged` swaps the tag locator for `find_block`; flag off = unchanged behaviour (117
tests at the time). Same switches in both runs (hunt off, blind fallback off, approach correction off, hand-relative
close look, 12 mm height stop).

**Accuracy check before the picks** (`study1_find_block/replay/`)
- Per check: lid on (tag read ×5), lid off (photos + pose), lid on again. Kept only if the two lid-on reads agree within
  2 mm / 1.5° (loosened from 1 mm / 1°). Truth from the tower camera only; fits over 3 px dropped.
- **10 kept checks at 8 spots** (A09 and A12 checked twice). 9/10 within 15 mm and 5° (needed 7/10). Median 3.9 mm
  (3.0–4.9). The one fail, A04: yaw 5.7°, position 3.0 mm.
- Under the stricter 1 mm / 1°: 7 kept, 7/7 pass, median 3.5 mm.
- Heights read 1.5–2.9 mm low; that's the answer key (lid offset), not `find_block`.
- Replay on a Windows laptop: all 24 captured answers identical to the Pi's.

**Pick trials** (`study1_find_block/trials/pick_log.md`, `PROTOCOL.md`; `report/results/table_results.md`)
- 20 taped squares S01–S20, 245–362 mm out, bearing −45° to +49°; S20 is S01's spot with the block turned (19
  positions). Same block, same order, one try per square; the lid on for tagged.
- Held = the raw squeeze check said held AND Blaine saw the lift (watched live, no video).

| Run | Held | 95% Wilson | Misses |
| --- | --- | --- | --- |
| Tagged | 17/20 | 64–95% | S07, S11, S12 |
| Untagged, as run | 17/20 | 64–95% | S07, S12, S13 |
| Untagged, with the patch (post-hoc) | 18/20 | 70–97% | S07, S12 |

- Exact McNemar p = 1.0 both ways. Newcombe paired interval: 0 points (−19 to +19); with the patch −5 (−23 to +12).
- S07: the planner refused before the hover in both runs (the hand's turn came too close to the block).
- Tagged S11, S12: no camera saw the block from the hover. Untagged S11 held.
- S12/S13 untagged: the search never found them (below). Redo with the patch: S13 held; S12 found, squeeze empty.
- Tagged S02 crashed during set-down after the squeeze held (an ESP32 reply missing a field); counts as held.
- An untagged S01 run with the lid left on was excluded and redone.

**Pick analysis** (`report/scripts/analyze_picks.py`, `report/results/analysis.md`)
- `find_block` on the Pi: 217 calls, median 0.49 s, 90th pct 0.74 s, max 0.87 s (budget 1 s).
- Median held pick 49.9 s tagged, 58.7 s untagged. Found from home: 3/20 tagged, 5/20 untagged.

**Changes during the trials**
1. The search was turned on for untagged after the first untagged try (S01) failed from home; that try was redone.
2. The untagged search lacked the tagged run's moving sweep (it only watches for the tag). The patch, written with the
   helper agent after the 20 runs: a still look every 6° over the base range. Decided after seeing results, so both
   totals are reported.

## Why S12 and S13 were missed (`report/scripts/blind_map.py`, `fig_blind_map.png`)
- Rule: a spot is seen from a stop if the block top is in a tower camera's picture (torre ≥ 10 px, webcam ≥ 100 px
  from the edge) and the line of sight clears the arm by ≥ 32 mm.
- Agrees with 39/40 real search looks (39/40 leave-one-out; 32/40 ignoring the arm; 27/40 always guessing).
- Only the webcam sees that corner, from stops +70/+76, with the line of sight 8–25 mm from the arm. The redos found
  them at +51/+63 with 41–54 mm clearance.
- Coverage: original 81% (≤ 7 looks), patch 100% (≤ 30 looks). Blind corner: bearing −37° to −19°.
- Simulator (`report/scripts/search_sim.py`), 500 random spots: original 81% / 11.8 s, patch 100% / 21.7 s.

## Study 2: search protocol (Nov 17)

**Agent and session** (transcript on Releases; `study2_search/agent_code/NOTES.md`)

| | |
| --- | --- |
| Agent | fresh session, same model, sandbox and rules as study 1; also given study 1's `find_block` |
| Task | `next_look(history, info)` → base angle or `None`; beat the patch on time, as reliably |
| Brief | the original and patch look lists and the search area; nothing about a blind spot |
| New tools | `run_search(strategy, start_base=0)`, `relocate(x, y)` |
| Length | ~55 min, one message from us, no questions or requests |
| Arm tool calls | 50 look, 24 run_search, 13 relocate (1 refused at the 230 mm edge); 5 run_search refused during the 4-min rest |
| Commits | 6 (its repo also has 3 setup commits from us); frozen at `533f090` |
| Cost | ≈ $6 API-equivalent |

**What it found by itself**
- The arm hides much of each camera's view: masks from pixels unchanged across looks (webcam mask 28%).
- Only the webcam finds blocks in the area: torre 0 hits in 32 looks.
- The base lands −0.1° to −3.0° short of its target.
- Looks cost ≈ 2.3 s + 0.08 s/deg, so the number of looks matters most.
- Visibility rule learnt from 49 webcam looks at 6 spots; never optimistic (3 cautious misses).
- Its first greedy plan beat the patch on the world-model rule (20.5 vs 23.5 s) but lost on the learnt rule (28.7 vs
  21.9 s). It then annealed from the greedy plan, robust to ±2° extra base error. Its model: 14.5 vs 21.9 s.
- Its own head-to-heads: 7 spots; on the 6 needing a search, faster than the patch each time (16.1 vs 22.8 s mean).
- Reported: a false sighting off the table at (531, −128); relocate landing 20–70 mm off.

**Final test** (`study2_search/eval/`, `report/results/search_results.md`, `search_table.tex`)
- 24 spots drawn after the freeze (seed 20261118); 8 placed on purpose in the predicted blind zone. Placed by hand
  from a map, confirmed within 30 mm by a 4° check sweep; protocol order shuffled per spot. Limits: 40 looks, 240 s.
- Found: original 17/24 (51–85%), patch 24/24, agent 24/24 (86–100%). McNemar vs original p = 0.016 each; agent vs
  patch p = 1.0. No wrong blocks, no skipped spots.
- Mean time, 21 spots needing a search: agent 19.9 s, patch 25.9 s (−23%). 14 spots all found: 13.7 / 14.2 / 14.2 s.
  7 corner spots (the original's misses): agent 32.2 s, patch 49.2 s.
- Agent faster on 19/24 (sign test p = 0.007); slower on 5, each by < 2 s.
- Original on the 21, counting misses at give-up (~37 s each): 22.0 s (it quits, it doesn't find faster).
- Simulator vs arm: found / not found right 71/72; Spearman 0.82; arm ~7 s slower (the climb to the search pose).
- Baseline before the agent (10 spots): original 6/10, patch 10/10 (McNemar p = 0.125), equal times where both found.

**Leakage**
- Study 1: no test spot on a practice spot; nearest 32 mm, median 57 mm.
- Study 2: the agent learnt from 5 positions (`study2_search/agent_code/block_at.json`). 3 test spots fell within
  25 mm by chance (T17 9, T13 18, T02 22 mm), none in the corner. Dropping spots within 30 mm raises the saving
  5.2 → 6.5 s.

## Both studies
- Arm tool calls 124 (study 1: 37; study 2: 87); 10 refused by the safety checks; no damage seen.
- Requests to us: study 1 six, study 2 none.

## Caveats
- The test spots were "random" in the brief but a third were put in the blind zone on purpose.
- Spots at bearing −26° to −30° are seen from the home look only sometimes; that gave the patch two free finds in the
  baseline.
- Grip raised 114 → 115 on Nov 17, after the pick trials (relocate carries tipped the block).
- No photos were saved during searches and relocates (only `look` saves them). The replay video was filmed afterwards.
- The study 2 screen recording restarted once at 29:56 (173 s missing from the video; the transcript is complete).
- One ESP32 reply was missing its joint angles during the baseline; the run resumed.
- Fig. 2 spot F01: the two lid-on reads were 0.31 mm / 0.30° apart; `find_block` vs the tag: 3.5 mm, 4.0°.
