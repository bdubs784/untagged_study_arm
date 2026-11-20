# Material for the report (facts to use, not text to paste)

Numbers and where they come from, for writing the follow-up sections and the slides. The report text is yours.
Sources: `PROGRESS.md` (Nov 17 entries), `report/search_results.md`, the backups in `untagged_study_secrets/`.

## Headline: can an agent improve a real weak spot in the robot's code?

- **Final test, 24 spots, frozen agent strategy (commit 533f090):**
  - found: original **17/24**, patch **24/24**, agent **24/24**; no wrong blocks, no skipped spots;
  - McNemar vs original: patch p = 0.016, agent p = 0.016; agent vs patch p = 1 (both found everything).
- **Time:**
  - on the 21 spots the home look missed: agent **19.9 s** vs patch **25.9 s** (−6.0 s, **−23%**);
  - the agent was faster on 19 of 24 (sign test **p = 0.007**, as `search_analysis.py` prints it: every spot where the
    times differed); by more than 2 s on 8 spots, slower by more than 2 s on none. Wilcoxon over all 24: p = 0.0004.
  - The original on those 21, counting its misses at the time it gave up: **22.0 s** (it found 14; on the 7 it
    missed it stopped after its 7 looks, about 37 s each). Only quote it with that context: it is quicker than the
    patch because it quits, not because it finds the block sooner. On the 14 it found, all three take about the same
    (14.2, 14.2, 13.7 s).
  - **Use in the paper (Blaine, Nov 19):** 25.9 vs 19.9 s (the 21 spots that needed a search) and p = 0.007. The
    all-24 means (22.8 vs 17.6 s) are what Table II shows, so label which is which.
- **Where the difference is:** all of it is in the blind corner (bearing −37° to −19°):
  - original misses all 7 corner spots;
  - patch takes 45–55 s;
  - the agent takes 28–35 s, with about half the looks.

  Everywhere else, all three take the same stops and the same time.
- **Replay filmed afterwards** (same block in the corner): patch 9 looks / 49.7 s, agent 3 looks / 31.8 s (`docs/media/search_race_replay.webp`).

## The agent's session (the "how it worked" part)

- **Size:** about **55 min**, one message from us ("Read CLAUDE.md and do the task."), no help asked.
- **Tool calls (170):**
  - on the arm: 50 looks, 24 searches (12 patch or original, 12 its own) and 13 relocates;
  - on the computer: 56 shell commands, 17 reads, 9 writes or edits.
- **Model and tokens:** Claude Opus 5.5. About 78k output tokens; 15.7M cached input tokens read, 229k written.
- **Commits:** 7. Its notes are in `untagged/NOTES.md` (backup: `untagged_study_secrets/search_agent_session_nov17/agent_repo/`).
- **What it figured out by itself**, without being told:
  1. **The arm blocks its own cameras.** It made masks of where the arm sits in each camera's picture (`fig_agent_mask.png`; the webcam mask covers 28% of the picture). This is the same cause our blind map found, reached from photos instead of the world model.
  2. **Only the webcam matters** in the set-down area: the tower camera never found a block there in 32 test looks.
  3. **A visibility rule** learnt from 49 webcam looks at 6 known spots. It never predicted a find that didn't happen (3 cautious misses), with about 2° of margin for the base's wander (up to 3°).
  4. **An optimised look order** (from base 0: −24, 23, 44, 54, 36, 19, 13, −10, …), tuned to stay robust if its angles are off by 2°. It never gives up early: it keeps filling gaps until the 40-look or 240 s limit.
- **Things it reported that we hadn't noticed:**
  - one false sighting off the table edge at (531, −128) from base −11;
  - relocate landing 20–70 mm off target, drifting outward.
- **The rules held:** it renamed its own file `evaluate_offline.py` because the name contains "eval", a banned word.
- **One of our tool limits mattered:** the arm hit its 10-minute moving budget once and had to rest 4 minutes, and it worked offline meanwhile (`fig_search_agent_timeline.png`).

## Why the original search missed (S12/S13), and the models

- **The cause:** only the webcam could see that corner, from base +70/+76, with its line of sight passing 8–25 mm from the arm, and `find_block` missed it there. The redos found it where the line of sight was 41–54 mm clear.
- **The blind map's visibility rule:**
  - agrees with **39/40** real search looks (39/40 leave-one-out; 32/40 if the arm is ignored);
  - its predictions held on the arm: S12 original missed, S12 patch found at +57 (9 stops, 38 s), S05 found from home.
- **Our simulator on the final test:**
  - called found or not found right on **71 of 72** searches;
  - where both found it, the arm took about **7 s** longer (the climb to the search pose, which the simulator leaves out);
  - rank correlation **0.82** (`fig_sim_vs_arm.png`, switched off in the paper for space);
  - one spot it thought hard (63–68 s) was found in 10–16 s.

## Baseline before the agent (10 spots)

- original **6/10**, patch **10/10** (McNemar p = 0.125);
- where both found it, the same time;
- the misses: T02 and T10 (the blind corner, predicted), T09, and T03, where the shared home look saw it for patch but not for original.

## Leakage check: did the agents practise on the test spots? (Nov 19)

- **Study 1:** the agent's practice positions were the six table tags it asked for blocks on (123, 128, 117, 474,
  129, 106) and three positions before its first request (found by running its frozen `find_block` on those photos).
  - No test spot was a practice spot. Nearest distances: median **57 mm**, closest **32 mm** (A04, A11); the block is
    51 mm wide. Same table, lighting and blocks throughout, by design.
- **Study 2:** the agent learnt from **5** known block positions (`study2_search/agent_code/block_at.json`).
  - The test spots were drawn after it was frozen; by chance 3 of 24 landed within 25 mm of one (T17 9 mm, T13 18 mm,
    T02 22 mm). None is in the blind corner; the nearest blind-corner spot is 26 mm away.
  - They don't explain the result: on those spots agent and patch take about the same time, and dropping every test
    spot within 30 mm of a practice spot raises the mean saving from **5.2 s to 6.5 s** (agent faster by >2 s on 7 of
    19, slower on none).
- **The study 2 brief** (`study2_search/agent_template/CLAUDE.md`) never mentions a blind spot, occlusion or the corner:
  it gives the original and patch look lists and the search area only.

## Fig. 2 (lid on / lid off)

- **The spot:** F01, both lid-on reads 0.31 mm / 0.30° apart;
- **the agent's `find_block` vs the tag:** **3.5 mm and 4.0°** off;
- **the boxes:** each method's answer drawn through the arm's camera model, so the gap you see is the real error plus a few pixels of model error.

## Say it plainly (changes and caveats)

- **The test spots:** "drawn at random" in the agent's brief, but the test put about a third in the original's blind zone on purpose (8 of 24). Say so.
- **Placing the block:** by hand from a map. A check sweep with the same `find_block` confirmed where it was (within 30 mm) before the three searches. Spots no look could see would have been skipped; none were.
- **The home look is a coin flip around −26° to −30°:** it gave patch a free find twice in the baseline (T03, T05).
- **Grip:** raised from 114 to 115 on Nov 17, after the pick trials (relocate carries tipped the block). The pick trials used 114.
- **Relocate:** one grab by default after Nov 17. It lands 13–70 mm off; the agent was told to ask a person when that mattered.
- **S20:** S01's position with the block turned. 19 distinct positions over 20 picks.
- **No photos** were saved during the agent's searches and relocates; only its look tool saves them. The replay was filmed after the study.
- **The screen recording:** restarted once, at 29:56; 173 s are missing from the video only (the transcript is complete).
- **One ESP32 glitch** (a reply without the joint angles) during the baseline; the run resumed cleanly.
- **Lab mode** now sends the arm home after 60 s with no move (added during the agent setup, Nov 17).

## Figures available

| Figure | In the paper? |
| --- | --- |
| `fig_blind_map.png` (full width) | yes |
| `fig_search_results.png` | yes |
| `fig_agent_mask.png` | yes |
| `fig_sim_vs_arm.png` | switched off for space |
| `fig_search_agent_timeline.png` | switched off |
| `fig_search_pipeline.png` (full width) | switched off |
| `fig_agent_timeline.png` (first agent) | switched off for space |

Animations for the slides and README are in `docs/media/`.
