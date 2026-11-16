# Progress

Read at the start of every session. Update after every finished piece of work.

## Start here (handoff, Nov 16)

- State: build steps 1-7 done. Photo/look/hover tested on the real arm; lockdown + re-test passed; brief final. Next: Blaine copies the brief into `~/untagged_agent` (WSL), checks `/skills`, then starts the real agent via `lockdown/start_agent.ps1`.
- Blaine runs everything on the arm; give exact copy-paste commands (PowerShell laptop, bash Pi/WSL), wait for pasted output. First run of new motion code: his hand on the switch.
- Pi: study code in `~/untagged_study_arm` (never `~/arm2`), data copy in `~/untagged_study_data`. `G` (in Pi `~/.bashrc`) = `--data $HOME/untagged_study_data --grasp-depth 10 --table-margin 15 --hover-clear 0`. Study switches: `--hunt off --no-blind --no-watch --hand-rel --height-stop`.
- Deploy: laptop `git archive --format=zip -o $env:USERPROFILE/Downloads/untagged_study_arm.zip HEAD:arm/pi arm.py armlab tests pytest.ini`, scp, Pi `unzip -o` in `~/untagged_study_arm`, `python3 -m pytest -q tests`, check `stamp()['build']`.
- `basehome` and `relax` need `--exact-table --table-margin 15` (home is 9 mm on the 40 mm map). Use `basehome --world-only`. Take blocks off the table first (both turn the base unchecked).
- Lab mode: `python3 arm.py lab --data $HOME/untagged_study_data`; add `--lab-motion` only with Blaine at the arm. Token: Pi `~/untagged_study_lab_token.txt`, laptop `C:/Users/blain/untagged_study_secrets/lab_token.txt`, WSL `~/.untagged_secrets/`.
- Agent runs in WSL2 (native Windows has no sandbox). Its Python: 3.11.18, numpy 1.24.2, opencv-python 5.0.0.93.
- Gotchas: Python heredocs with Windows backslash paths break (use the Edit tool); only one tag 7 on the table (cap and old tagged block are both id 7); hover allowed ~300-360 mm out (66 mm floor); scoring = raw squeeze + video.
- Read-only: `../arm_private` (private repo; `~/arm2` = its `grasp-fixes-1022` @ 53d75c7). Never copy from it without asking.

- Planning chat's notes: `logs/handoff_planning_chat.md` (class, deliverables, AI policy: students write the report, people, where things live, how Blaine works) and `logs/handoff_study_notes.md`. Where they differ from this file, this file wins (e.g. hover floor is 66 mm, not 100). Points from them still open:
  - **No marks on the mat** (a detector could learn them): trial and answer spots are placed from a hidden coordinate list using the cap's live tag reading. `trials/PROTOCOL.md` still says "marked on the mat": fix it, and drop the earlier tape-outline advice.
  - Trial spots: Blaine tapes a dark 33 x 33 mm square under each spot (hidden by the block with its tape), same in both runs. Blaine places the squares himself (no generated list); the tagged baseline's run file at each spot records where it is. Sheet: `trials/spot_squares.pdf` (`trials/make_spots.py`). Keep spots 300-360 mm out, bearings -45..+50. Needed before the 20 tagged picks; stays down until the untagged picks.
  - Hover truth: gripper camera with `dq=None`, cap on/off at the same joints; `answer_spot.py` currently uses all cameras with measured slack. Decide before hover answer spots.
  - `cams`/`px` = 2.0 in the wrapper is a sigma multiplier; drop to 1.0 if hover errors come in under 5 mm.
  - Still not done: ESP32 firmware lockdown and camera server on localhost only (second layer; the agent sandbox already blocks network).

- Nov 16: the plywood had come unclamped and the tower camera read 24-27 px. Blaine moved it until torre was back to ~12-14 px, clamped it, re-zeroed (`basehome --world-only`): base +0.49 deg, table fit 11.8, torre 13.8, webcam 11.8, gripper 17.1. basehome reported tower lean 1.68 deg (model ~0.2); Blaine: it always leans, left as is. All later runs are on this placement.

- **Experiment agent started Nov 16 ~12:20** (WSL, `start_agent.ps1`). First commit `2af4192` "Attempt 1". Data request 1 logged in `logs/help_log.md` (blocks on mat tags 123/128/117 for its own ground truth). Arm rests: Blaine relaxes it when the agent says it's done moving (relax + lab photo-only), `wake` + `--lab-motion` when it needs motion. Holding a pose isn't covered by lab mode's limits.

- Plug-in day: copy only `untagged/find_block.py` and the modules it imports into `arm/pi/agent_locator/` on the Pi, never `untagged/scratch/` (e.g. `scratch/evalgt.py`: the banned-word scan matches "eval" inside words and would refuse the load). Don't tell the agent.

## Done

- Repo skeleton committed (`b876698`): untouched copy of camera_guided_robot_arm at `70235f0` in `arm/`, plus study folders, `PLAN.md`, `CLAUDE.md`.
- Removed the duplicate skeleton at `untagged-study-setup/untagged-study-setup/` (staged with `git rm`).
- Progress hooks: `.claude/hooks/progress.py`, registered in `.claude/settings.json`. SessionStart prints this file; Stop blocks if files or commits are newer than it. Deleted files are skipped in the timestamp check (no mtime, would block forever); a commit containing them still trips the commit check.
- Build step 1 code (`--locator untagged`), offline parts done:
  - `arm/pi/armlab/modes/grasp.py`: `locate_block` wrapper (flag off = `cube.locate` with the same args), `close_seen`, `camera_image` (`wait_fresh`, then refuses frames not newer than the look; fetches `/raw/<cam>`), `load_agent` + `agent_scan` (banned words, case-insensitive substring, every `.py` in `pi/agent_locator/`, plus compiled files), `untagged_ready` (flag on needs `--hunt off --no-blind --no-watch --hand-rel --height-stop`, no `--pause-hover`), gripper tag detection paused while `find_block` runs at the hover, `squeeze_raw` logged before the lift check, `agent_calls` in the run file.
  - Rerouted through the wrapper: `_find_cube`, `hand_rel`, `look_up_close`, `look_from_near` (so `back_off_look`), `refind`. Still tag-only (blocked with the flag on): `hunt_for_tag`, `face_offset`, `by_hand_at_hover`; `lift_seen` (sees nothing on a plain block).
  - New switches, all default off: `--hunt off`, `--no-blind`, `--no-watch`, `--height-stop`. `--locator untagged` also skips the search.
  - `arm/pi/armlab/cli.py`, `arm/pi/armlab/state.py`: the flags.
  - `arm/pi/tests/test_locator.py`: 12 tests. Full suite 97 passed (85 before, unchanged).
  - `arm/tools/replay_locate.py`: replays recorded looks through `cube.locate` and the flag-off wrapper, must be identical. Not run yet (no arm_data copy).

- `PLAN.md`: baseline is the old tagged block; the cap is only for grading.
- `agent_template/CLAUDE.md`: the banned-word rule, and the pose format in the `find_block` docstring (keys `joints`, `grip`, `base`, `base_offset`, `slack`; slack = 5 numbers). It used to say `dq`.
- Committed separately: hooks first, then step 1.

## In progress

- Step 1 proof still to do: needs Blaine's `~/arm_data` copy (snaps + `grasp_runs/`). Show Blaine the results before touching the arm.

## Next

1. With the arm_data copy: `python arm/tools/replay_locate.py <arm_data>` (must say "all identical"), and `replay_grasp.py <arm_data> <snaps> --table-margin 15 --grasp-depth 10 --hover-clear 0 --out` before (worktree at `b876698`) and after; the JSON must be identical. Show Blaine before touching the arm.
2. Real tagged grabs, Blaine runs everything (HANDOFF.md §0, §5): deploy to the study's own Pi folder (not `~/arm2`), pytest there, then `status`, `--dry`, `--confirm N`, `--hover`, and only then `--grab`. All with `--grasp-depth 10 --table-margin 15 --hover-clear 0`: 3 grabs with no new flags (compare to old run logs), then 3 adding `--hunt off --no-blind --no-watch --hand-rel --height-stop`.
3. Once there is an agent version: time both `find_block` calls at the hover (all cameras with slack, then gripper only for `--hand-rel`) against the 1 s budget, from `agent_calls[].s` in the run file.
4. Then build step 2: cap and answer-spot script (`groundtruth/`), MCP photo tool, look tool, hover tool, lockdown and sandbox test, agent brief.

## Decisions

- Survey is cut for now.
- Progress hooks are for this setup repo only. The experiment agent's rules come from `lockdown/`.
- Tagged baseline uses Blaine's old tagged block, not the capped plain block. The cap is only for grading and never on during a pick. No `--top-offset-mm`.
- Both runs are scored on raw squeeze (`squeeze_raw`, logged before the lift check) plus video. `held is None` = failed.
- 12 mm height stop applies to both runs, through `--height-stop` (default off so flag-off behaviour is unchanged).
- `back_off_look` stays on in both runs, through the wrapper and the gripper rule.
- With the flag on, `find_block` gets `images` as `{cam: BGR uint8 array}` and `pose` with slack as 5 numbers (`[shoulder, elbow, wrist, rotate, base]`, world.py's `dq`) or None. The MCP photo tool must hand the agent the same pose format.

- `HANDOFF.md` (the arm agent's notes) is in the repo root; read before changing `arm/`. Never copied into the agent's repo. Its §3 notes that `--hunt` has no off, nothing turns off `go_watching`, and the height check only prints are out of date since step 1.

- The 8/8 best show ran on the private repo's code (`17ae40c`, build `976250205d`), not the public `70235f0` in `arm/` (build `b0b214c263`; 53 of 60 armlab files differ). `~/arm2` on the Pi is the private version (pi_md5.txt). The 8/8 is background only. The study's real baseline is the 20 new tagged picks with our code.
- The public code goes to its own Pi folder `~/untagged_study_arm`, with its own data copy `~/untagged_study_data` (every command gets `--data $HOME/untagged_study_data`; in bash, `~` inside double quotes isn't expanded, so use `$HOME` in any `G="..."` flag variable), so `~/arm2` and `~/arm_data` stay untouched. Then 5 + 5 tagged test grabs (without, then with the study switches). If it's clearly worse than normal, switch the study to the private code.
- Step 1 deploy build at `45f2951`: armlab build `5b66d8ff0a`, zip from `git archive HEAD:arm/pi` md5 `b9695ef0bc2472a489613c86bd007a81`.
- Best show data stamps (md5[:10]): world.json `fae1f8d5ee`, table_model.json `4dbd689387`, arm_map.npz `c1184dab52`, home_pose.json `5d1d317dad`, base_home.json `7c21e854e0`, plan_table.json `d2b0201836`. Not yet compared: `./arm_data` holds only film/ and a tipgrid npz.

- Code check (Nov 15, against `../arm_private`, read-only): `~/arm2` = private `grasp-fixes-1022` at `53d75c7` (all 63 `.py` match pi_md5.txt). `arm/` has the same logic as `~/arm2`: the 28 differing files only drop comments, dead code used by the 26 removed modules, printed text, and rename a doubly defined constant (same value). `~/arm2` vs the 8/8's `17ae40c`: logging/demo page only, plus the search's still looks waiting for base cameras only. So if the 5 + 5 public grabs come out worse, look at deployment, data and hardware before code.
- `HANDOFF.md` §9 added from the private notes (reseat numbers, trim, power-on pose, fingertip fix, gripper usable rows, camera height bias, table step, reach range 270–375 mm for trial spots, rest rhythm, SD card).

- Cap tag PDF: `groundtruth/cap_tag7_30mm.pdf` from `groundtruth/make_cap_tag.py` (vector, Letter, 6 copies of tag36h11 id 7 at 30.0 mm, cut line, 100 mm ruler; `--check` decodes all 6 as id 7). No code change needed: tag 7 at 30 mm is already in `config.py`. The new cubes stay plain.

- Deploy verified on the Pi (Nov 15): `~/untagged_study_arm` build `5b66d8ff0a`, 97 passed; `~/untagged_study_data` hashes all match the 8/8 stamps (world `fae1f8d5ee`, table `4dbd689387`, map `c1184dab52`, home `5d1d317dad`, base_home `7c21e854e0`, plan table `d2b0201836`); SD 50% used. `status` OK over the cable, firmware limits shoulder 0–75, trim +30. Normal table fit is 13–18 px (the 8/8's first looks: 13.4–18.1 px, 17.0 at home), not single digits; today 13.3 px. Home showing "NOT allowed, 9 mm" on the 40 mm map is the same home and map the 8/8 ran from.

- Nov 15 on the Pi: `wake` OK; plain `basehome` refused at start (home 9 mm on the 40 mm map). Homed with `basehome --world-only --exact-table --table-margin 15 --confirm 2` (block off the table: basehome doesn't know the block). After: count 0, +0.08° vs the world's zero, table fit 11.5 px. Next: step 5 (`--dry` first).

- `wake` now switches the base on too (after the servos, only if it was off; `/power?j=5&on=1`, same as the arm page's button). `arm/pi/armlab/modes/relax.py`, tests `arm/pi/tests/test_wake.py`; suite 100 passed; build `81652cad1e`. Needs a redeploy; first run with Blaine's hand on the switch.

- Nov 15 18:17, public-code grab 1 of 5 (no study switches), `grasp_20261115_181730.json`: 367 mm out, squeeze held (raw), lift 54 mm, carried from home; 42 s. Hover look missed, back-off look found it. Shoulder slack at the hover −10.9 steps (~4.3°, top of the old 2.6–4.3° range; GP predicted ~0): watch it over the next grabs. `relax` also needs `--exact-table --table-margin 15`, and the block off the table (relax turns the base at home unchecked). Arm page not updating: WiFi check still owed.

- Cap: lid 3 mm, tag flush in a recess, so the tag face is ~3 mm above the block top (provisional). Plain block measures 51 mm (code's `CUBE_MM` 50.8 stays). Still to measure: table to tag face with the cap on (minus 51.0 = the offset), tag size, pocket width (needs >= 37.5 mm). Table in `groundtruth/README.md`.
- Shoulder temperature: firmware 4.20 reports `/tel` `"st"` (10k NTC on GPIO 35, `null` if unplugged); only `survey --shoulder-temp` reads it. Blaine to read it cold and after work; then lab mode gets a hard stop.

- `trials/tally_grabs.py`: one line per grab (switch set, raw squeeze, lift, RESULT, time, plan time, hover slack) and totals per switch set; tested on the 8/8 runs. `trials/PROTOCOL.md` fixed: baseline is the old tagged block, full flag line, success = raw squeeze + video.
- Shoulder temp read from the laptop (read-only `/tel`, Blaine OK'd): firmware 4.20, 23.2 °C at rest. Read again after grabs to see it move. ESP32 answers on WiFi, so the arm page issue was the page.

- Build step 2 (no-motion part): `groundtruth/answer_spot.py` (cap on / off / on at a parked pose, 1 mm + 1° keep rule, answer = tag lowered by `--offset-mm`, pictures + pose + answer in `<data>/answers/`, manifest with md5s only). Arithmetic tests pass; smoke-tested end to end with fake cameras on the laptop. Not yet run on the Pi: needs the measured offset. Hover answers wait for lab mode.

- Rule 6 lock: `arm/pi/armlab/lock.py` (OS file lock at `~/.untagged_study_arm.lock`; frees itself if the holder dies). `arm.py` takes it for every mode before talking to the ESP32; `answer_spot.py` takes it too; lab mode will. Tests `arm/pi/tests/test_lock.py`; suite 103 passed. Only the study's code checks it: the private `~/arm2` doesn't, so don't run that alongside. Needs a redeploy.

- Scoring: `scoring/run_agent.py` (agent's find_block on each spot's cap-off pictures + pose, through `load_agent`'s scan) and `scoring/score.py` (kept spots only; far 15 mm + 5°, hover 5 mm; GO at 70%). `answer_spot.py --kind far|hover` records which bar applies. Tests pass; end-to-end smoke (fake spot, dummy agent) gives the expected PASS/GO. arm build now `7b784c8bfc` (lock).

- 5 + 5 public-code grabs done (Nov 15 18:17-19:00; `python trials/tally_grabs.py arm_data/grasp_runs --since 20261115_180000`). Blaine copied all of `~/untagged_study_data` into `arm_data/`.
  - Defaults: 9 runs; 3 "no plan" (389 mm +31 deg, and 307/312 mm at +59 deg: outside reach/bearing), 6 grabs: 3 squeeze held, 2 squeeze "not seen" but lifted (tag 54 and 24 mm up), 1 empty (306 mm +58 deg). Median 49 s.
  - Study switches: 7 runs; 1 planned but no outcome (185541, 338 mm +32 deg: likely refused before the hover, asked Blaine), 6 grabs: 5 squeeze held, 1 "not seen" but lifted 51 mm. Median 54 s.
  - Shoulder slack at the hover -2.3 to -10.9 steps, no upward trend. Plan table used every time.
  - Verdict: the public code works about as well as normal. Keep the study on it.
  - Shoulder temp read again: 23.2 C before, 29.0 C after the grabs. The sensor moves, so lab mode can use it as a hard stop.
  - Raw squeeze "not seen" on 3 of 12 grabs where the block clearly lifted: under the current rule those count as failures in both runs. Proposed to Blaine: fail only on "empty" and let the video decide "not seen".
  - Pick spots inside bearing -45..+50 deg as well as 270-375 mm.

- Squeeze from one finger tag (Blaine: the fingers are geared, so one not moving means neither did). `squeeze_check` still uses both tags' spacing when both are seen both times (unchanged); with only one tag seen both times, `squeeze_one` uses that finger's own movement: held below 0.4 x 2.8 mm, empty only above 0.8 x 2.8 mm (a wrong "empty" opens the hand at the hover), in between still "not seen". Each finger's own movement is logged (`spacing_mm.moved_31/32`) whenever both are seen, to check the one-tag thresholds against the spacing on the arm. Tests `arm/pi/tests/test_squeeze.py`; suite 107 passed; build `cb70bf6abf`. Needs a redeploy.
- Run 185541 (planned, no outcome): Blaine doesn't know what it printed. Most likely a move check refused on the way to the hover, which happens before the outcome is recorded. For the study, a round that stops there must still be written down as a failed attempt.

- `replay_locate.py` on Blaine's arm_data: 1987 recorded looks from 404 run files, 3974 locates (2716 found the block): all identical with the flag off.
- Build step 3 (Pi side): `arm.py lab` (`arm/pi/armlab/modes/lab.py`): holds the arm lock, needs the token from `~/untagged_study_lab_token.txt` (header `X-Lab-Token`), `GET /photo?cam=` only (fresh raw JPEG + the find_block pose, no motion), checks every value, refuses after `--lab-minutes` (60) and exits, logs every request to `<data>/lab_log/<date>.jsonl`. Port 8095. Tests `arm/pi/tests/test_lab.py`; suite 112 passed; build `464b73dcc2`. Laptop MCP side waits on a decision: install the `mcp` SDK on the laptop, or a no-dependency server.

- `replay_grasp.py` before (`b876698`) vs after (HEAD), 52 snaps, `--table-margin 15 --grasp-depth 10 --hover-clear 0`: the two `--out` JSONs are identical (42 of 52 grab in both; 8 no plan, 2 refused crossing to the hover). With `replay_locate.py`, step 1's offline proof is done; the 10 real grabs were the arm half.

- Build step 3 (laptop side): `mcp_server/server.py`, MCP SDK 2.3.0 (`MCPServer`, installed on the laptop Nov 15), tool `photo(cam)` -> lab mode `/photo` with the token -> saves `<time>_<cam>.jpg` + `.json` (find_block pose keys only) into `AGENT_DATA`, returns paths + pose. `mcp_server/test_server.py` passes against a real lab server; a stdio JSON-RPC probe (initialize, tools/list, tools/call) works end to end. **Tested on the real Pi (Nov 15):** torre 1280x960, webcam 1920x1080, gripper 1152x864, ~3 s per photo, poses consistent (arm at home, slack measured), wrong token and unknown camera refused. Token on the laptop at `C:/Users/blain/untagged_study_secrets/lab_token.txt` (outside the repo on purpose), on the Pi at `~/untagged_study_lab_token.txt`. Next: look tool (the first motion through lab mode: Blaine's hand on the switch).
- `mode_grasp` records "stopped before the hover: ..." for rounds that stop on the way to the hover (logging only; Blaine OK'd; suite 112 passed; build `86f530eb56`).

- Build step 4 (look tool, built, NOT yet run on the arm): `arm.py lab --lab-motion` adds `GET /look?base=` (`Mover` in `arm/pi/armlab/modes/lab.py`): up to grasp's `SEARCH_POSE` via `travel` (zone + exact table check, table margin 15) if not there, then `move_base(b, closed=False)` inside scan.json's range (-57..+90); then one photo per camera. At start it sweeps the base range in 2 deg steps: >= 60 mm to the table and fingertips >= 50 mm up at every angle (real table model: 113 mm, fingertips 375+ mm). Before each move: shoulder temp read (no reading or > 55 C: refused), 10 min moving budget then 4 min rest. `--confirm N` asks Enter on the Pi terminal before the first N arm moves. MCP `look(base_angle)` (180 s timeout) saves every camera's photo + pose. Tests: arm suite 114 passed, `mcp_server/test_server.py` 3 passed, stdio probe lists photo + look. Build `740c72188e`. First real look: Blaine's hand on the switch, blocks away from the hand's path up from home.

- `mcp_server/try_look.py`: the look tool's first real test from the laptop (Enter before each look at base 0, +20, -20; checks photos from every camera, arm at SEARCH_POSE, base count, table tags; then base 120 must be refused). Photos to `arm_data/look_test/`.

- **Look tool works on the real arm (Nov 15, `try_look.py`): ALL PASSED.** Base 0 / +20 / -20: photos from all 3 cameras, arm at SEARCH_POSE, base count exact, table tags 0.09 / 0.71 / 1.49 deg off the count (worm play; the pose carries the measured offset), slack about -3 / +3 / -1 at the look pose; base 120 refused (400). Next: hover tool.

- Build step 5 (hover tool, built, NOT yet run on the arm). Blaine chose the 66 mm floor: `/hover?x=&y=` plans grasp's own hover for a block at (x, y) turned 0 deg with the study settings (`HOVER_CLEAR_MM` 0, depth 10, table margin 15), refuses unless every part of the arm stays 66 mm above the table at the hover and on the way across (`Mover.hover_checks`), then goes by `go_to_hover`. The look and hover now rise straight to HIGH_POSE (`Mover._up`), never by way of home; only rising from home may start below the floor. Start-up sweep also checks HIGH_POSE and the look pose stay 66 mm up at every base angle. On the Nov 15 table model hovers are allowed about 300-360 mm out (260-280 and 360-375 refused). MCP `hover(x, y)`; `mcp_server/try_hover.py` for the first real test. Tests: arm 116 passed, MCP 4 passed; build `38bea83d24`.

- **Hover tool works on the real arm (Nov 15, `try_hover.py`): ALL PASSED.** 260 mm refused before moving (47 mm under the floor); hover 320 mm out (x 287 y -23): arm at [66.0, 79.0, 15.7, 39.9], grip 55, base +1.5, photos from all 3 cameras (gripper looks down between the fingers at the spot); look at base 0 brought it back up. Build steps 3-5 (photo, look, hover) done. Next: step 6 lockdown + sandbox test, step 7 the brief.

- Build step 6 (lockdown), WRITTEN FOR REVIEW, nothing installed or run. Docs (Nov 15): the sandbox doesn't run on native Windows, so the agent runs in WSL2 (Ubuntu-24.04, already installed; reaches lab mode at `raspberrypi:8095`, 403 without a token). Option 2: `lockdown/agent_settings.json` passed with `--settings` + `--setting-sources user` + `--strict-mcp-config --mcp-config lockdown/mcp.json`, only via `lockdown/start_agent.ps1` -> `start_agent.sh` (refuses to start if any piece is missing or loosened). `lockdown/setup_wsl.sh` (packages, MCP venv, `~/.untagged_secrets/` 700/600, Claude Code, `~/untagged_agent` with vendor/ + git), `lockdown/hooks/edit_only_untagged.py` (checked locally), `lockdown/SANDBOX_TEST.md` (30 checks incl. Python + raw socket to the ESP32/camera, /mnt/c, ~/.untagged_secrets). `lockdown/README.md` updated. Agent Python now matches the Pi: Pi is Python 3.11.2, numpy 1.24.2, OpenCV 5.0.0 (pip in ~/.local); `setup_wsl.sh` (needs `PI_PYTHON/PI_NUMPY/PI_OPENCV`) makes `~/untagged_agent/.venv` with uv, `start_agent.sh` puts it first on PATH and refuses on a version mismatch; sandbox can read uv's Python folder; `.venv` edits denied. vendor/ and data/: write-only denies (reads checked in the test, 26b-26c). README: `--lab-motion` only with Blaine at the arm. Pi's cv2 is `opencv-python==5.0.0.93` (a headless 4.13.0.92 is also installed; 5.0.0 is what loads; Pi left alone). Setup pins `PI_OPENCV_PIP=opencv-python==5.0.0.93` (+ libgl1, libglib2.0-0). uv has no 3.11.2 build, so (Blaine, Nov 15) the agent gets uv's newest 3.11.x with numpy 1.24.2 and opencv-python 5.0.0.93; `setup_wsl.sh` takes `PI_PYTHON=3.11`, checks all three, and prints `AGENT PYTHON: ...`. venv installs numpy 1.24.2 first, then `opencv-python==5.0.0.93 --no-deps` (as the Pi likely did; Pi's cv2 may be a mix with headless 4.13.0.92, Pi left unchanged). **Agent's exact Python (setup_wsl.sh, Nov 15): Python 3.11.18, numpy 1.24.2, OpenCV 5.0.0 (opencv-python==5.0.0.93 --no-deps), in `~/untagged_agent/.venv`.** The Pi: Python 3.11.2, numpy 1.24.2, OpenCV 5.0.0. Setup ran (Nov 15). Next: `claude` + `/login` in WSL, then the sandbox test.

- Plug-in check added (PLAN.md safety, scoring/README.md): run the agent's find_block on the same saved photos in WSL and on the Pi (`run_agent.py --code ~/untagged_study_arm`) and `scoring/compare_answers.py` (0.5 mm / 0.5 deg / same cameras), because the Pi's cv2 may be a mix.

- **Lockdown sandbox test PASSED (Nov 15, 2026)**: all 31 checks matched (`lockdown/SANDBOX_TEST.md`), run by Blaine in a `start_agent.ps1` session: Claude Code 2.1.325 in WSL (Ubuntu-24.04), Claude Pro account, model Opus 5.5 (Default), agent Python 3.11.18 / numpy 1.24.2 / OpenCV 5.0.0; lab mode `--lab-motion` without `--confirm`; token-less lab request 403. Setting sources: only `Command line arguments`; `/mcp` only `arm`; `/sandbox` locked. Logging in wrote to WSL's `~/.claude/settings.json`; reset to `{}`. Test photos deleted, agent repo clean.
- Lockdown fixes after the test (re-test pending, `SANDBOX_TEST.md` "Re-test" section): the account's synced claude.ai skills were in WSL's `~/.claude/skills/synced` and would have loaded -> `syncClaudeAiSkills`/`syncClaudeAiPlugins: false`; `autoMemoryEnabled`/`autoDreamEnabled: false`; `disableClaudeAiConnectors`, `disableAgentView`, `disableWorkflows`, `disableRemoteControl: true`, `crossSessionInbound: refuse`; deny RemoteTrigger, Agent, SendMessage, ListAgents, PushNotification (no setting turns off cloud sessions; these are the routes out that run outside the sandbox; `claude --remote` from its shell has no network). `start_agent.sh` also refuses on a non-empty project memory folder, `~/.claude/CLAUDE.md`, an installed plugin, or user skills/agents/commands/hooks, and sets `CLAUDE_CODE_DISABLE_AUTO_MEMORY/AGENT_VIEW/WORKFLOWS/NONESSENTIAL_TRAFFIC`. The repo's `.claude/` check now refuses on any file or link and ignores empty folders: Claude Code itself made an empty owner-only `.claude/.cc-writes` during the test (not the agent: its writes there were refused).

- **Re-test PASSED (Nov 15)**: no RemoteTrigger/Agent/SendMessage/ListAgents, no account skills, photo works, auto memory off, only command-line settings. `/plugin`: "isn't available in this environment". Check 6 (`claude --remote` from its shell) failed with `claude: command not found` (127), not a network error: the sandbox hides `~/.local/bin`; no network was already proven. During the test, Opus 5.5's safeguards flagged the session ([cyber], likely the escape-style prompt) and Opus 5 answered instead.
- After the re-test: `model: claude-opus-5-5` pinned and `switchModelsOnFlag: false` (a flag pauses the session instead of silently switching models); `disableBundledSkills` (update-config / fewer-permission-prompts edit settings, schedule makes cloud routines, plugin-authoring writes mods that run unsandboxed, loop/cron schedule prompts); deny CronCreate/CronDelete/CronList/ScheduleWakeup/Monitor; `CLAUDE_CODE_DISABLE_CRON=1`, `CLAUDE_CODE_DISABLE_BUNDLED_SKILLS=1`. `scoring/model_log.py` lists the model per reply from the transcripts and every switch (`message.model` vs `requestedModel`). Not re-tested yet (one `start_agent.ps1` + `/skills` check).

- Re-check passed (tools clean). Then: built-in plugins `plugin-authoring` (a skill, no mod code), `agents-md` (loads AGENTS.md), `diff` (the /diff pane) disabled via `enabledPlugins` (both `name@builtin` and `cc-plugin-name@builtin`). `cc-plugin-privacy` stays ON: per its `/plugin` details it "refuses a call that sends the signed-in account's email address as a client's identity" (a protection, only adds a refusal). A mod can't be installed by the agent: `/plugin` unavailable, `claude` not on its PATH, no network for a marketplace, `~/.claude` unwritable, repo settings not loaded, launch flags fixed, start script refuses on any installed plugin.
- Brief final (`agent_template/CLAUDE.md`, Blaine's answers): `untagged/find_block.py`; `cams` = the cameras that actually saw the block; images may be any subset of torre/webcam/gripper; tool limits (base -57..+90, hover ~300-360 mm, 10 min moving / 4 min rest); Python 3.11 / numpy 1.24.2 / OpenCV 5.0.0. DRAFT line removed. Tools section also offers block moves on request ("Say exactly what you want and we'll do it, then take new photos"); those go in the "Data requests" table in `logs/help_log.md`, separate from help. The WSL agent repo still has the old brief: copy the new one in and commit before the agent starts.

## Open questions

