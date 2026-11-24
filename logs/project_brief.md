# Untagged block study: fact brief (not the report)

Facts, numbers and decisions for reviewing against the assignment. Written with Claude as notes; the report itself is written by the students. All dates are Nov 16, 2026 unless noted.

## 1. The question

Our robot arm normally finds a block from an AprilTag on its top face (tag 7, 30 mm, family 36h11). Can a fresh AI coding agent, given only camera access and a model of the setup, write code that finds a plain, untagged block in 3D well enough for the arm's existing grasp program to pick it up as often as it does with the tag?

## 2. Hardware and existing software

- 6-joint hobby robot arm driven by an ESP32, controlled from a Raspberry Pi (Python, numpy 1.24.2, the Pi's own OpenCV; no scipy, no trained models allowed).
- Three cameras: two on a tower beside the arm ("torre" and a webcam) and one on the gripper.
- A calibrated world model (`world.json`): camera poses, about 170 AprilTags on the table mat with known positions, arm geometry and finger model.
- The existing grasp program: find the block, plan a hover above it, take a close look with the gripper camera, go in, close, then check the squeeze. Safety checks (a safety map and an exact table check) stay on and were never loosened.

## 3. The experiment agent and its isolation

- A separate, brand-new Claude Code session (model Claude Opus 5.5 throughout; 175 replies, no model switches) ran in WSL2 on the laptop, in its own repo.
- Its tools, through an MCP server on the laptop:
  - `photo(cam)`;
  - `look(base_angle)`: the arm at a fixed high pose, turning the base;
  - `hover(x, y)`: the normal grab hover height over a spot.
- Each tool saves a photo plus the arm pose. Motion goes through a "lab mode" on the Pi with:
  - a token;
  - a lock file, so lab mode and the grasp program never run together;
  - a 66 mm table floor;
  - a shoulder temperature limit (55 °C);
  - a 10-minute motion budget.
- Lockdown:
  - Claude Code's sandbox with a strict network allowlist (Claude API and the MCP server only);
  - no reads outside its folder;
  - a hook that only allows edits in `untagged/`;
  - skills, plugins, memory, sub-agents and cloud tools disabled;
  - the model pinned.
- A sandbox test was run and passed before the real session, and passed again after fixes.
- The brief gave it: the task, the function contract (`find_block(images, pose, world) -> {"xyz", "yaw_deg", "cams"} or None`), the block size, a ~1 s time budget per call, and the Pi's library versions. It contained no hints about the method.
- It could ask us to move blocks. It did twice, both times asking for blocks centred on mat tags at chosen turns, so it could check its own answers against the tags' known positions:
  - **Request 1:** tags 123, 128 (turned 45°) and 117. It then took 4 looks and 15 hovers.
  - **Request 2:** tags 474, 129 and 106 (turned 45°). It then took 4 looks and 9 hovers.
- It asked us one question: whether the test blocks would be the same cream colour (we said yes). We gave it no other help. Everything is logged in `logs/help_log.md`.
- From the transcript, the session ran about 1 hour of logged time (19:19 to 20:21 UTC). Tool calls:

  | Tool | Calls |
  | --- | --- |
  | Bash | 119 |
  | Read | 53 |
  | hover | 25 |
  | look | 12 |
  | Edit | 6 |
  | Write | 3 |
  | asked us a question | 1 |

- **Code iterations** (from the transcript): 35 changes to `find_block.py` over the hour. That's 2 whole-file writes and 6 edits with Claude Code's edit tools, plus 27 patches from the shell (Python string replacements and `sed -i`, including parameter sweeps). It ran its own scripts often: `find_block.py` mentioned in 54 shell commands, its truth-check script `evalgt.py` 23 times.
- **Its four attempts** (its own `NOTES.md`):
  1. the method;
  2. speed (down to 0.1–0.65 s per call on one core);
  3. the hand camera's pose, by aligning the photo to a drawing of the table tags;
  4. a second block layout and the sparse-texture case.

  Its own whole-call check against the tag-centred blocks: max 3.6–4.1 mm, turn max 4.6°. It flagged the turn from the tower cameras as its tightest margin (4.6° against 5°), which matches A04, the one go/no-go fail.
- **Its working files**, recovered from the WSL disk on Nov 17: `untagged_study_secrets/agent_data/` (99 photos with poses; `_agent_untagged_folder/` has `NOTES.md`, 11 scratch scripts and its debug images).
- Its output, `untagged/find_block.py` (891 lines), was frozen at commit `a7a593a` and copied unchanged to the Pi.
- Before use:
  - a banned-word scan (http, socket, VideoCapture, subprocess, `__import__`, importlib, exec, eval);
  - a code check: it imports only time, numpy and cv2, has no file, network or environment access, has no hard-coded block positions, and uses only the photos, pose and world model it's given. Tag 7 is not in the world model.

## 4. Plugging it in

- A flag `--locator untagged` in the grasp program swaps the tag locator for `find_block`. With the flag off, the program behaves exactly as before; the tests show this (117 passing).
- Switches identical in both runs:
  - hunting off;
  - the blind fallback off;
  - the approach correction off;
  - hand-relative close look on;
  - a height stop on (stop if the block's top is more than 12 mm from the expected 50.8 mm).
- Timing on the Pi: `find_block` took 0.12–0.87 s per call. It never raised an error or broke its contract in any run.

## 5. Accuracy check before live picks (go/no-go)

Ground truth came from a 3D-printed lid with tag 7 that fits over the plain block. The tag face sits 4.5 mm above the block's top (calipers: block 50.5 mm, block plus lid to the tag face 55.0 mm). Per spot:
1. Lid on: read the tag 5 times.
2. Lid off: save plain photos and the pose.
3. Lid back on: read again.

A spot is kept only if the two lid-on reads agree.

- **Agreement limits:** loosened from 1 mm / 1° to 2 mm / 1.5° for far spots. Single-camera readings at about 400 mm varied by about 1.4 mm between lid swaps.
- **Truth uses the tower camera only.** When both tower cameras saw the tag, the combined fit was bad (8–9 px, height about 10 mm off). Three early spots like that were excluded automatically (fit over 3 px).
- **The lid offset was measured after capture.** Spots were taken with a 3.0 mm offset; the measured 4.5 mm was applied at scoring.
- **Only far spots** (photos from the arm's home position) were collected. Hover spots were skipped once the go/no-go passed.

**Result (the agent's code run on the Pi on the plain photos):**
- **9 of 10 kept spots pass**, against bars of 15 mm and 5° and a needed 70%. That's a GO.
- Median position error 3.9 mm; heights 1.5–2.9 mm low.
- The one fail (A04) was on the turn: 5.7° against a 5° bar, with a 3.0 mm position error.
- **Offline replay** (`replay/`): anyone can rerun `find_block` on the saved photos and get the same scores. On a Windows laptop (numpy 2.4.6, OpenCV 4.14), all 24 spots gave answers identical to the Pi's (0.00 mm). That replaces the planned WSL-vs-Pi check.

**Checks added after review (Nov 16):**
- **Under the original 1 mm / 1° agreement limits:** 7 spots qualify, and all 7 pass (median 3.5 mm). A04, the one fail, drops out under those limits.
- **The height error comes from the answer key, not from `find_block`.** `find_block` puts the block's top 50.8 mm above the table on every spot (the brief's block height). Measured from the lid, the key puts the top 52.3–53.7 mm up, but the real block is 50.5 mm tall (calipers). So the key reads 1.8–3.2 mm high, and the "1.5–2.9 mm low" height errors are mostly that bias. The lid's tag reads a few mm high from the tower camera, as the tag on the old block did.

**Statistics (computed Nov 16):**
- 95% Wilson intervals: 17/20 is 64–95%; 18/20 is 70–97%; 9/10 is 60–98%.
- Paired exact McNemar test on the 20 squares:
  - As run, the runs disagree on two squares: S11 (only untagged held) and S13 (only tagged held). p = 1.0.
  - After the fix, they disagree only on S11. p = 1.0.
- This is parity, with no detectable difference. 17/20 is the headline; 18/20 is a secondary, post-hoc number.

## 6. Live pick trials

- **Spots:** 20 paper squares (33 mm, taped once, hidden under the block, so no camera sees them). They span about 245–362 mm from the base axis, at bearings −45° to +49°.
  - 14 were placed first; 6 more were added instead of repeating squares.
  - Squares S02, S06 and S09 were moved before their tagged picks counted, because they were out of reach or too close. S09 was moved twice.
- **Block:** the same solid block in both runs, the lid on for tagged and no lid for untagged. (Changed from the plan's old hollow tagged block, so the object is identical.) The lid means the tagged run grips about 4.5 mm higher up the block.
- **Scoring:**
  - A pick succeeds only if the raw squeeze check (logged before any tag-based lift check) says held **and** Blaine, watching live, saw the block lifted. No video was recorded.
  - One try per square; the first counted try stands.
  - Blaine watched every pick.
- **Order:** S01–S20, in the same order in both runs.

**Results**

| | Held |
| --- | --- |
| Tagged | **17 / 20** (misses: S07, S11, S12) |
| Untagged, as run | **17 / 20** (misses: S07, S12, S13) |
| Untagged, after the search fix | **18 / 20** (misses: S07, S12) |

- S07 failed the same way in both runs: the planner refused before the hover (the hand turn came too close to the block).
- Tagged S11 and S12 failed because no camera saw the block from the hover. Untagged S11 held.
- Tagged S02's counted run crashed during the set-down, after the squeeze had held, because one ESP32 reply was missing a field. It counts as held.

**Analysis of the picks** (`report/analyze_picks.py`, details in `report/analysis.md`):
- **Time:**
  - median 49.9 s per held pick tagged, 58.7 s untagged;
  - the extra time is the far looks (+2.7 s), the close look (+2.2 s) and set-down/home (+3.5 s), not the search;
  - `find_block` was called 217 times on the Pi (5–18 per pick), median 0.49 s, 90th percentile 0.74 s, max 0.87 s, under the 1 s budget.
- **Found from home:** 3 of 20 tagged, 5 of 20 untagged; the rest needed the search.
- **The close look's correction** (how far the hand camera moved the block's position from the far estimate):
  - tagged median 9.5 mm (2.7–13.0), untagged median 3.1 mm (0.3–14.5);
  - this is self-consistency within each locator, not accuracy against truth;
  - the tagged runs' lid puts the tag about 4 mm above the height the grasp program assumes for the tag, which can shift the far estimate, so part of the tagged number may be that.
- **Set-down:** median 7.4 mm tagged, 9.1 mm untagged, between where the block was picked up and where it was put back.
- **The agent's session:**
  - 175 replies; 174k output tokens, 33.3M cache-read tokens, 351k cache-write tokens;
  - about $12–13 at Opus 5.5 API prices (API-equivalent), mostly cache reads.

## 7. Changes made during the trials (in order)

1. **The search was enabled for untagged.** The original plan turned the arm's search sweep off with `--locator untagged`, so a round would fail if the block wasn't seen from home. After the tagged run, only 3 of 20 tagged picks had found the block from home; 17 needed the search. The first untagged try (S01) failed from home with no search. The search was then enabled for untagged: same search pose and stops, `find_block` at each still stop. The tagged path was unchanged. That S01 try was redone.
2. **An S01 try was excluded.** Untagged S01 run 172320 had the lid still on: 4 tag-7 sightings, against 0 in every other untagged run. The next run (172445, held) counts.
3. **The search gap was fixed, and S12 and S13 redone once each.** The untagged search skipped the tagged run's slow continuous sweep, because the sweep only watches for the tag. S12 and S13 sit where no still stop sees them; the tagged sweep found them at bases +41 and +43. Fix: still looks every 6° over the whole base range. One redo each: S13 held; S12 was found but the squeeze said empty, and Blaine saw it wasn't lifted. This change was made after seeing results, so both totals are reported.

## 8. Known weak spots

- **Small sample:** 20 picks per run, one table, one lighting setup, one day. The 17 vs 17 (or 18) difference is not statistically meaningful; it shows parity, not superiority.
- **Rough square placement** and a wide spread of distances. Some squares are outside the 300–350 mm band we aimed for.
- **Search differences:** the tagged run used a continuous sweep, and the untagged run uses still looks. The fix was decided after seeing the results.
- **Grip height:** with the lid, the tagged block is gripped about 4.5 mm higher.
- **The grab keeps the first look's turn.** In the first untagged test, the far and close looks differed by about 9.5° and the grab still held. The turn is the agent code's weakest number (the A04 fail).
- **Accuracy was measured only from home** (no hover spots). The answer-spot truth relies on one tower camera, and its agreement limits were loosened.

## 9. Where things are

- Run files: `~/untagged_study_data/grasp_runs/` on the Pi.
- Answer spots: `~/untagged_study_data/answers/` on the Pi.
- Pick log: `trials/pick_log.md`.
- Protocol: `trials/PROTOCOL.md`.
- Plan: `logs/PLAN.md`.
- Progress log: `logs/PROGRESS.md`.
- Help and data-request log: `logs/help_log.md`.
- Agent transcripts: outside git, in `untagged_study_secrets/agent_transcripts`.
- Still to do: see `untagged_study_secrets/final_checklist.md` (report due Nov 27).

## 10. Why the original search missed S12 and S13, and the follow-up search experiment (Nov 17)

**A blind map** (`report/blind_map.py`, `fig_blind_map.png`):
- **The visibility rule**, from the world model: a spot counts as seen from a search stop if the block's top is inside a tower camera's picture (torre ≥ 10 px from the edge, webcam ≥ 100 px) and the camera's line of sight passes ≥ 32 mm clear of the arm (upper arm, forearm and hand modelled as capsules).
- **Checked against the 40 real still search looks** in the Nov 16 untagged run traces (the stop where each search found the block, and the stops before it that missed): **39 of 40 agree**.
  - **Caveat, then checked:** the thresholds were chosen by looking at those same 40 looks. Leave-one-out (`report/blind_map_cv.py`: re-fit the thresholds without each look, then predict it) still gets **39/40**.
    - For scale: always guessing the commoner outcome gets 27/40, and the same rule ignoring the arm gets 32/40, so the arm-occlusion part matters.
    - Runbook step 1 tests it on the arm.
- **Why S12 and S13 were missed:**
  - only the webcam has them in its picture, from stops +70/+76 (~640 mm away);
  - its line of sight passes just 8–25 mm from the arm there;
  - `find_block` missed them at every such look, even on the redo searches. The redos found them at +51 and +63, where the line of sight was 41–54 mm clear.

  So the original stops weren't too few: one camera saw the corner, but too close past the arm.
- **Coverage over the area the stops were built for** (230–350 mm, bearing −45 to +50):

  | Search | Area covered | Looks |
  | --- | --- | --- |
  | original | 81% | 7 |
  | patch | 100% | 30 |

  The patch reaches the S12/S13 corner only after 11–20 looks.

**A simulator** (`report/search_sim.py`):
- **How it works:** the same rule, plus a clock fitted on the Nov 16 traces (a base turn costs 0.084 s/deg + 0.46 s; a still look 1.64 s).
- **Results on 500 random spots:**

  | Search | Found | Mean time when it had to search |
  | --- | --- | --- |
  | original | 81% | 11.8 s |
  | patch | 100% | 21.7 s |
  | model-best fixed order (`report/search_bound.py`, 8 stops) | 100% | 14.3 s |

**The follow-up experiment** (run Nov 17; plan `logs/search_experiment_plan.md`, runbook `logs/search_runbook.md`). Full numbers in `logs/report_material.md`.
- **The question:** can a fresh agent write a search strategy that beats the patch?
- **New code:** a strategy plug-in (`--search`); a search-only test mode (`searchtest`); a rough block mover (`relocate`); lab mode endpoints and MCP tools (run_search, relocate); the agent's brief (`study2_search/agent_template/CLAUDE.md`) and lockdown; a paired evaluation (`study2_search/eval/search_eval.py`).
- **The agent's task:** one function, `next_look(history, info)`, that returns the next base angle or `None` to give up. The brief gives the original and patch look lists and the search area only, nothing about a blind spot or the corner.
- **The agent's session (~19:52-20:46, about 55 min):** one message, no help asked. Frozen at agent repo commit `533f090`; code in `study2_search/agent_code/`.
- **Baseline before the agent (10 spots, seed 1118):** original 6/10, patch 10/10 (McNemar p = 0.125).
- **Final test (24 spots, seed 20261118, drawn after the freeze):** spots random over the set-down area, about a third (8 of 24) put on purpose in the original's predicted blind zone. Block placed by hand from a map (`spot_map.py`), its position confirmed within 30 mm by a check sweep, then original, patch and agent run on each spot in a seeded shuffled order. No skipped spots, no wrong blocks.
  - Found: original 17/24, patch 24/24, agent 24/24 (McNemar vs original p = 0.016 for both).
  - Time on the 21 spots that needed a search: agent 19.9 s vs patch 25.9 s (-23%), faster on 19 of 24 (sign test p = 0.007). All of the difference is in the blind corner (bearing -37 to -19).
- **Status:** done. Results in `untagged_study_secrets/search_final_nov17/` and `report/results/search_results.md`; data on Releases (`untagged_study_data.zip`).
