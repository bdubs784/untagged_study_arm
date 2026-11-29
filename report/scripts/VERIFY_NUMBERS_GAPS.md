# verify_numbers.py: what is missing, what is skipped, and why

For whoever picks this up next. `report/scripts/verify_numbers.py` recomputes the paper's numbers from the raw files.
This file lists every line that is **not** `OK`, why, and what would fix it. Several of these need context that was not
available when the script was written, so each item says where I think the answer lives; treat that as a guess.

Last run on the real data (study data bundle, replay bundle, agent transcripts): **74 OK, 1 MISMATCH, 22 SKIPPED (no data), 0 ERROR.**
The issue's "done when" (every line OK) is not met yet: one line is a real MISMATCH and the rest are blocked on data.

## How to run

```
python report/scripts/verify_numbers.py
```

Each folder defaults to a sibling of the repo folder; pass `--data`, `--replay`, `--transcripts`, `--spots` if yours are
elsewhere. `--predictions` (optional) is `search_predict.py`'s output file.

| Argument | Folder / file | Expected inside |
| --- | --- | --- |
| `--data` | `untagged_study_data/` | `search_final_nov17/`, `search_baseline_nov17/`, `pi_data_nov16/grasp_runs/`, `search_agent_frozen/`, `search_agent_session_nov17/` |
| `--replay` | `untagged_replay_bundle/` | `pi_answers.json` (or `replay_answers.json`), `answers/manifest.json` |
| `--transcripts` | `untagged_agent_transcripts/` | `study2_search_agent.jsonl` |
| `--spots` | `study2_search/eval/search_spots.json` | in the repo |

Exit code is 1 if any line is `MISMATCH` or `ERROR`; `SKIPPED` never fails it. With no data folders at all it still runs
and prints `SKIPPED (no data)` (CI relies on this; see `test_verify_numbers.py`).

## 1. The one real MISMATCH

| Line | Paper | Data | Notes |
| --- | --- | --- | --- |
| Search agent's commits | 7 | 6 | The transcript has 6 `git commit` commands. Possibly a 7th commit was made outside the session (an initial commit, or by the harness). The bundle has no `.git`, so it can't be settled from here. **Fix:** run `git log --oneline` in the agent's repo (backup: `untagged_study_secrets/search_agent_session_nov17/agent_repo/`) and either correct the paper or tell the script where the 7th comes from. |

## 2. SKIPPED: the data exists but a file is missing

| Lines | Paper | Why skipped | What would fix it |
| --- | --- | --- | --- |
| Simulator called found / not found right | 71 of 72 | Needs the agent's simulator predictions. `search_spots.json` has predictions for original and patch only. Those two agree with the arm on **47 of 48** searches, so 71/72 is consistent if the agent's 24 are all right, but that is not proven. | Pass `--predictions <search_predict.py output>`. The script computes the line as soon as all three strategies have predictions. |
| Where both found it, the arm took longer by | about 7 s | Same file. | Same fix. **Check the definition:** I assumed the mean of (arm seconds − simulator seconds) over searches both found. The paper's number may come from a different script (`search_analysis.py` only prints the found-or-not counts). |
| Rank correlation, simulator vs arm | 0.82 | Same file. | Same fix. **Check the definition:** I assumed Spearman over the same pairs as above. |
| Tokens: 78k out, 15.7M cached in, 229k cached written | | The published transcript drops session metadata (its README says so). | Needs the raw session `.jsonl` (it has the usage fields). Add a `--raw-session` argument that sums them, or keep these as typed-in values with a note. |
| Model: Claude Opus 5.5 | | Same reason. | Same fix (the raw session names the model). |

## 3. SKIPPED: the numbers are not derivable from what we have

| Lines | Paper | What the data shows | Open question |
| --- | --- | --- | --- |
| Tower camera test looks | 32 | `looks.json` has 50 tower looks at 5 spots, 0 hits. `NOTES.md` says "0 hits in 32 looks at 5 spots". | Which 32 of the 50? Probably the looks where the block was in view; the agent's own code (`lookdb.py`) may define it. |
| Webcam looks the visibility rule was learnt from | 49 (at 6 spots) | `looks.json` has 50 webcam looks at 5 spots. `NOTES.md` says 49 at 6 spots. | The 6th spot or the dropped look may come from data the agent had earlier. Decide whether to fix the paper or the check. |
| Pick trials: distinct positions over the 20 picks | 19 | The run files give the block as found, which varies by a few mm: 18 clusters within 20 mm. The 19 is the number of squares as laid out. | Needs the square positions (a list of S01–S20 coordinates), if they exist. |
| Agent's relocate landed off target by | 20-70 mm | The bundle has 12 `relocate_*.json` files; the transcript has 13 relocate calls. One file did not get copied. | Re-copy the missing file, or read the landed positions from the transcript results. |
| "3 cautious misses" of the visibility rule | 3 | Needs the agent's `sim.webcam_ok` run over `looks.json`. Not attempted. | Import the frozen `sim.py` and count looks where it says no but the block was found. |

## 4. SKIPPED: the data is not in any bundle we have

| Lines | Paper | Where it probably lives |
| --- | --- | --- |
| Blind map agrees with real search looks (leave-one-out), and with the arm ignored | 39/40, 32/40 | The blind-map code and the 40 real search looks (arm pose plus line of sight). Probably under `study2_search/` or in `PROGRESS.md`'s Nov 17 entries. |
| Why the original missed: line of sight from base +70/+76 passes the arm by, and the redo's clearance | 8-25 mm, 41-54 mm | The world model plus the study 1 search runs for S12 and S13 (`search_runs/` in the Pi data copy). |
| Blind map predictions on the arm: S12 patch found at base +57, 9 stops, 38 s | | The Nov 16 study 1 search runs. |
| Replay filmed afterwards: patch and agent looks and seconds | 9 / 49.7 s, 3 / 31.8 s | `docs/media/search_race_replay.webp` was made from a run with no data file. If a results file exists for it, point the script at it. |
| Study 1 leakage: median and closest distance to a practice position | 57 mm, 32 mm | The practice positions come from running the frozen `find_block` on the agent's photos. The transcript replaces every photo with `[photo omitted]`, so this needs the raw session photos. |
| Fig. 2: F01's two lid-on reads apart, and the agent's `find_block` against the tag | 0.31 mm / 0.30°, 3.5 mm / 4.0° | Spot F01 is not in the replay bundle (it has A01–A12 only). Probably the Study 1 answers folder on the Pi. |

## 5. Things I noticed that are not lines in the output

These are wording or consistency problems found while checking; the script cannot flag them.

- **"10 test spots" (README, accuracy line):** the 3.9 mm and 9 of 10 reproduce, but the 10 are **10 answers at 8 distinct spots** (A09 and A12 have two each; A05, A06 and A07 are dropped because their tag fit is over 3 px). The script prints this as a note on that line.
- **"Nearest blind-corner spot is 26 mm away":** the 26 mm is T08, which is predicted blind but sits at bearing +27°, not in the −37° to −19° corner. The nearest spot actually in the corner is T03, about 30 mm away. The script checks the 26 against "predicted blind" spots; you may want to reword the sentence.
- **`make_figures.py` and the published replay bundle disagree:** `accuracy()` reads `replay_answers.json`, but the bundle on Releases ships `pi_answers.json`. `make_figures.py --bundle <that bundle>` would fail. `verify_numbers.py` accepts either name.
- **24 searches and 13 relocates are right; the folder has fewer files:** the transcript confirms 24 and 13. The session data folder only has 19 `search_*.json` and 12 `relocate_*.json`, so some files were not copied. The script counts from the transcript.
- **`make_agent_replay.py` reads the raw session format only;** the published transcripts use the extracted format (`t`, `role`, `tool`). `make_figures.timeline()` reads both. Not a number problem, but it will break on the published files.

## 6. Definitions the script assumes

Challenge any of these if the paper means something else.

- **"The home look missed"** (the 21 spots): spots where the original's search did not come from the home look (`from_home` false). The home look is shared by all three strategies.
- **"The blind corner":** spots whose `bearing_deg` is between −37.5° and −18.5° (7 spots: T03, T05, T07, T12, T19, T21, T22).
- **"Predicted blind":** `original_blind_predicted` in `search_spots.json` (8 spots, including T08).
- **Practice-spot distances:** straight xy distance from the spot's intended position in `search_spots.json` to each of the 5 positions in `block_at.json`. Not the landed position (the block lands up to about 27 mm off).
- **"About" numbers** (about 37 s, about half the looks, about 7 s) are compared with a tolerance (about 37 s ±1, about half the looks ±0.1, about 7 s ±1, the 0.82 rank correlation ±0.01). Every other number is compared at the precision the paper prints.
- **Pick counts** come from `pick_log.md` through `make_figures.pick_log()` and `outcomes()`, and are cross-checked against each run file's `squeeze_raw`. "Seen lifted" is in the log only (watched live, no video), so it cannot be recomputed.

## 7. Statements the script does not check (qualitative)

From the "Say it plainly" section of `logs/report_material.md`: the test spots being "drawn at random" in the brief while a third were put in the blind zone on purpose, block placement by hand from a map, the home look being a coin flip around −26° to −30°, grip raised from 114 to 115 on Nov 17, relocate defaulting to one grab, S20 being placed at S01's position, the screen recording restarted at 29:56 (173 s missing), and lab mode sending the arm home after 60 s. Also not checked: "everywhere else all three take the same stops and the same time" and the agent's findings (false sighting at (531, −128) from base −11, the arm blocking its own cameras).

## 8. How to turn a skipped line into a live check

Lines in a group (`GROUPS` in the script) are computed by that group's function; lines in `NOT_HERE` are fixed placeholders. To make one live: move it from `NOT_HERE` into a group with a compute function, return the value (or a `Skip("reason")` if the data is still missing for some runs), and delete the entry here.
