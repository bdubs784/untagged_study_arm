# Handoff: the arm, for setting up the untagged-block study

You're setting up an experiment around Blaine's robot arm. The arm code is in `arm/`, a copy of
`camera_guided_robot_arm` at commit `70235f0`. This file covers what the code doesn't tell you: the hardware's
history, how the arm is actually run, the traps, and the data. It was written by the agent that worked on the arm
through October 2026. Where a note here and the code or the data disagree, trust the code and the data, and say so.

**This file is for our side of the experiment only.** Don't copy it, or anything from it, into the experiment
agent's folder.

---

## 0. Rules that don't bend

- **An agent never commands the arm to move.** Only Blaine runs things on the arm. That covers `arm.py` modes, curl
  to the ESP32, and any script that imports `motion`/`hardware`. You write code and give Blaine exact commands; he
  runs them and pastes the output back.
- **Never loosen a safety check to make something pass.** Every refusal that looked wrong in this project was fixed
  by making the check more accurate, never more lenient (`docs/decisions/02-safety.md`). Margins, the map, the exact
  table check and the block-as-obstacle check stay as they are. If you think one is wrong, show Blaine the numbers.
- **Never commit** `firmware/**/secrets.h` (WiFi and OTA passwords) or chat transcripts. `.gitignore` already excludes
  `arm_data/`, `*.jsonl`, `*.npz` and `calib_*.json`.
- **Don't upgrade anything on the Pi** (numpy, scipy, OpenCV, numba, the OS packages). See §3.
- **If Blaine deleted something, don't add it back** without asking him.
- The Pi also runs projects that aren't the arm (a trading bot and others). Don't touch them.

## 1. Hardware: what broke before, and what to watch for

### What has broken

| When | What | Cause / fix |
|---|---|---|
| 2026-10-05 | Shoulder servo burned out | Supply at **7.47 V**, above the MG996R's 7.2 V limit, with the shoulder carrying most of the load. Rule: servo supply 5–6 V, never above 7.2 V. |
| 2026-10-10 and 10-11 | Shoulder cables/splice **smoked twice** in a day | After an extra shoulder spring was added: the servo was fighting the spring plus friction (a taped splice shorting was also suspected). The extra spring was removed. Soldered splices with heat-shrink and an inline 3–5 A fuse were advised, but it was never confirmed they were done. |
| 2026-10-13 | Shoulder "dead on startup" | The red power wire was only touching the metal. Reconnected. |
| 2026-10-22 ~11:39 on | Servo supply **sagged from 6 V to ~4 V under load** | Pressing the wires at the ESP32 made clicking noises, the ESP32 dropped off WiFi (it still answered over the cable), and the wrist rotate was slow in one direction. Grab results collapsed in the same window, mixed up with code changes made at the same time. |
| 2026-10-04/05, 10-15 | Gripper camera dropped out | A metal nut plus dried hot glue shorting the board (now nylon hardware); then a ribbon contact problem (`imx708 ... failed to read chip id 708, error -5`, fixed by reseating at the camera end and clamping the ribbon). |
| 2026-10-22 00:00 | Webcam knocked | Its table fit went from 12–16 px to 38–42 px; nudged back by hand (6–10 px). It drifted again to ~17 px later that day. |
| Earlier | Motor noise corrupted a cable command | A garbled number read as 0, the shoulder drove to 0 and the fingers dug into the table. Firmware 4.17 added per-line message numbers plus an XOR checksum, and refuses bad fields. |

**Update from Blaine (Nov 15): the servo supply is 6 V.** The old 6 V → 4 V sag only showed up under load, so
still ask him to meter it under load once before the long study sessions.

### The base worm's play (not a failure, but it's always there)

The base is a NEMA 17 through a 40:1 worm. Where it stops depends on which way it was turning:
- the two directions land about 0.85° apart on average, up to 1.8°;
- the same move repeated lands within ±0.6°;
- at 300 mm out, 1° is about 5 mm at the fingers.

Small nudges from a standstill don't move it at all (+1.25° did nothing, +2.2° did). That's why every nudge backs
off 3° first, and moves always finish in the + direction. The camera-closed loop (`baseloop.py`) works to 0.3°;
asking for 0.1° made it use all 5 tries (12–32 s). The step count is saved to the ESP32's flash when the base stands
still, so it survives a power cut, but `basehome` is still the routine after any doubt. Details:
`docs/decisions/03-base.md`.

### Warning signs: stop and tell Blaine

- The shoulder is hot to the touch. The old rhythm was to feel it every 15–20 min. Limp rests are the real cooling
  (a limp servo draws almost nothing). "Home" is the arm held out level, which is the hardest pose for the shoulder.
- Clicking or buzzing from the servos or at the ESP32 wiring, a joint slow in one direction, or the ESP32 dropping
  off WiFi. Those were the signs of the 6 V → 4 V sag.
- Hum or buzz at an end stop.
- The Pi near 80 °C, or `vcgencmd get_throttled` not `0x0`. A show runs about 88% busy with a peak around 76 °C; the
  survey's heat guard slows the cameras at 80 °C and rests limp at 81 °C until 71 °C.
- A camera missing from `status` or from `/tags`. The camera service keeps running with one camera gone, so code
  that assumes three cameras will just see nothing.
- A camera's table fit jumping (tens of px instead of single digits): someone knocked it.
- **The shoulder has a temperature sensor (update from Blaine, Nov 15).** My notes said it was never installed and
  that the firmware that reports it was never flashed. That is out of date. Find how the firmware reports it and how
  `--shoulder-temp` and `Heat` in `modes/survey.py` read it, then show Blaine a live reading cold and after some
  work, to make sure the number actually moves. A dead or unplugged sensor can sit at one value forever.
- `arm_angles()` is the angle the ESP32 was **told**, not a measured one. A stalled or browned-out servo looks
  normal in every log. Only the cameras show where the arm really is.

### Never

- Run the servo supply above 7.2 V.
- Plug or unplug the stepper wires with the driver powered.
- Plug or unplug a camera ribbon with the Pi powered (the Pi only detects cameras at boot, and 3.3 V sits next to
  the data pins).
- Let bare metal near a camera board.
- Add springs to the shoulder.
- Connect a supply without metering its polarity first.

## 2. Running the arm safely

All on the Pi, from `~/arm2` (the code), with data in `~/arm_data`. **Check what's actually deployed in `~/arm2`
before assuming it matches `arm/`**: `pi/armlab/version.py` stamps the version into every run file. The public copy
was deployed and arm-tested on 27 Oct (2 of 2 grabs).

### Before anything moves

1. The servo and stepper supplies are on, and Blaine is at the power switch.
2. Press **START on the PS4 controller** so it's disarmed. The firmware takes joystick commands too.
3. Close the arm's web page (it can send moves as well).
4. The camera service is running (below).
5. `python3 arm.py status`. It moves nothing: it shows the ESP32, every joint (ON/off, limits), the trims, the
   camera, and whether the current pose is allowed.

**Ctrl+C** stops the arm where it is and keeps what was recorded. Use Ctrl+C, never Ctrl+Z. If the ESP32 can't be
reached to stop it, the program says so: use the STOP button on the arm page, or the power.

### Startup order

1. **ESP32:** powered. An ESP32 restart (a flash, `diag?core=0`, a brownout) leaves the servos **limp**, so run
   `wake` and then `basehome` afterwards.
2. **Camera service:** `armcams.service` (systemd), port 8080.
   - **It runs `/home/blaine/dual_cam_stream.py`, not `~/arm2/dual_cam_stream.py`.** Unzipping new code into `~/arm2`
     doesn't update the running server. That caused two `/rate` 404s.
   - To deploy a new one: `cp ~/dual_cam_stream.py ~/dual_cam_stream.py.bak && cp ~/arm2/dual_cam_stream.py
     ~/dual_cam_stream.py && sudo systemctl restart armcams.service && sleep 5 && curl -s
     localhost:8080/rate?scale=1`. It should answer `{"ok":1,"scale":1.0}`.
   - Check it with `systemctl is-active armcams.service` and `journalctl -u armcams.service -n 30 --no-pager`.
   - The webcam is only picked up when the service starts, so restart it after plugging the webcam in. Webcam
     settings come from `~/arm_data/webcam_controls.txt`.
   - Stop the service before running any other camera script by hand. It owns the cameras.
3. **Link:** `--link auto` (the default) uses the UART cable if it answers, otherwise WiFi. The program prints
   `(ESP32 over the cable)` when it's on the cable. After 5 failed tries the cable is dropped for the rest of the
   run. A run that silently fell back to WiFi has more latency (WiFi pings measured 4–220 ms).
4. `python3 arm.py wake` (shoulder first, holds the rest pose), then `python3 arm.py basehome`.

### The commands actually used

| Purpose | Command |
|---|---|
| State (no motion) | `python3 arm.py status` |
| Servos on / off | `python3 arm.py wake` (`--home` eases up to home); `python3 arm.py relax` (home, base to 0, rest pose 104/79/62, servos off; `--keep-base`) |
| Zero the base | `python3 arm.py basehome` (the gripper camera homes off a plywood tag, then finishes against the table tags with the tower camera and webcam). `--world-only` zeros from the table tags alone. `--check` tests repeatability (want under ~0.5°). |
| Look at the block and save, no planning | `python3 arm.py grasp --snap ...` (writes `grasp_runs/snap_*.json`) |
| Plan only, no motion | `python3 arm.py grasp --dry ...` |
| Go to the hover and stop | `python3 arm.py grasp --hover ...` |
| One whole grab | `python3 arm.py grasp --grab ...` |
| The demo loop | `python3 arm.py show --rounds 8 --stay-up --film --grasp-depth 10 --table-margin 15 --hover-clear 0 --hunt back --hand-rel --looks 1 --pan-overlap` |

The show line is the best show's flags (23 Oct, 8 of 8), taken from its own record
(`results/2026-10-23_best_show/show/20261023_020800.json`, `args`). Show picks its own speeds (45°/s, 16°/s beside
the block). For `grasp` runs, use the same `--grasp-depth 10 --table-margin 15 --hover-clear 0` so the plan table
applies (§3). **Dropping `--hover-clear 0` once sent close blocks onto the bad joint-space way in, and the world model
got blamed for it.** Copy flags from a recorded run's `args`, not from memory.

`GRAB_DEBUG=1` in front of a command prints more. `--confirm N` waits for Enter before each of the first N moves,
which is what to use on a first run of anything new.

## 3. Gotchas

**The Pi's Python.** System Python, numpy **1.24.2**. scipy is installed but **broken** (it can't load against that
numpy), and nothing gets upgraded. numba **0.63.1** works. `fastik.py` imports numba inside a warnings filter
because numba pokes at scipy on import and complains, which is harmless. Anything new that runs on the Pi must use
only numpy 1.24 and the Pi's OpenCV. Develop on the laptop in a venv pinned to those versions, or it will work on
the laptop and fail on the Pi.

**numba.**
- `@njit(cache=True)`: the first call after a code change compiles, which is slow; later runs load the cache.
- Without numba, or for a world model with a tower lean, `grasp.solve` quietly takes the pure-Python path. A
  from-scratch plan was 139 s on the Pi that way.
- `tests/test_world.py` checks the compiled path against the Python one.

**The plan table** (`plan_table.json`):
- It's used only if it was built for the exact same `world.json`, `table_model.json` and `arm_map.npz` (md5
  stamps), and the same margin, grasp depth and grasp margin.
- Otherwise it prints `(plan table not used: ...)` once and falls back to planning from scratch: seconds become
  minutes, and nothing else warns you.
- **Any edit to `world.json` makes it stale, and makes `slack_gp.json` stale too** (also md5-stamped).
  `tools/finger_center.py` writes a corrected world, so it does both.
- Rebuild on the laptop with `tools/build_plan_table.py` (long: hand it to Blaine), and use ≤6 worker processes
  (the laptop has ~15 GB RAM).

**Stale frames.**
- Frames reach the arm program late: about 417 ms after capture from the webcam, 121 ms from the gripper camera.
- Looks once used frames 0.2–0.8 s old, taken while the arm was still moving, and "saw nothing".
- `modes/grasp.py:wait_fresh(after, secs, cams)` waits for frames captured after a given time. Use it after every
  move, before every look.
- `/raw/<cam>` (full-size JPEG of the newest frame) **has no timestamp**, so call `wait_fresh(time.time())` first,
  then fetch it.
- Film frames are named by arrival time, not capture time.

**The camera service's rates.**
- Per-camera detection caps (`MAX_DETECT_HZ`): gripper 15, torre 8, webcam 5.
- 15 s after the last request it drops to 2 reads a second; any arm program request wakes it.
- `/rate?scale=` scales every camera.
- `/rate?pause=<cams>&secs=N` pauses detection on those cameras. A new pause call **replaces** the paused set, an
  empty call resumes all, and pauses expire on their own.
- `modes/grasp.py:_pause_cams` wraps this. Don't nest uses: the inner one's resume un-pauses the outer one's
  cameras.
- The camera service is most of the Pi's load (it can use ~335% of 400%).

**There's no lock between programs.** Nothing in the code stops two programs driving the arm at once: `arm.py` in
two terminals, the web page, the PS4 controller, or anything new you add. Today it's by habit only (one `arm.py` at
a time, page closed, controller disarmed). If you add a second program that can move the arm, add a real lock and
make `arm.py` check it.

**WiFi vs cable.** Moves go over the cable when it's up. The ESP32's HTTP server and the camera server are both
**open to anything on the home network**, with no authentication. Any process on the LAN can move the arm with a
GET to the ESP32. Plan the experiment's isolation around that.

**Things that look like they should work but don't.**
- **`--table-margin` only accepts 15 up to `--margin`** (`cli.py:181`). You can't use it to raise a floor above
  40 mm.
- **`motion.move_base` doesn't check the arm against anything.** It only checks the cable limit. Checked base turns
  are `motion.pan_move(..., zone)` or the exact base search in `modes/survey.py` (`exact_base`/`exact_ok`). On the
  first `--hover` run (18 Oct), an unchecked base turn at home swept the block 70 mm sideways.
- **The exact table check is only on in `grasp` and `show`** (`modes/grasp.py` sets `S.exact_table = True`). Other
  modes use only the safety map unless you pass `--exact-table`. The map once claimed 20–57 mm of room with the hand
  on the table, and a 40 mm map clearance was really 13–33 mm (`modes/survey.py` comments).
- **`survey` runs by minutes, not poses** (`--poses` is for another mode), and it goes **limp** every `--chunk`
  minutes (`rest_limp` → `mode_relax`: it parks at the rest pose and turns the servos off). It also moves the
  gripper (`pick_grip`, 40–150) and the wrist rotate on most poses. None of that has been checked with objects on
  the table.
- **`--hunt` has no "off"** (back, out or both). With hunting on, a missed close look sweeps the wrist and then the
  elbow.
- **No flag turns off the approach correction** (`go_watching`/`face_offset`).
- **`held is None` doesn't stop a round.** Only `held is False` does. An unconfirmed grab carries on.
- **`mode_grasp`'s height check (~line 1480) only prints**, it doesn't stop.
- Comments in `lift_seen` mention side tags 250–253. **No block has ever had side tags** (confirmed by Blaine,
  Nov 15), so the lift check has only ever used the top tag, tag 7.
- `--snap` saves from home: the tag sightings and the pose (`seen_from`), not images.
- The gripper camera tilted ~1° in its mount once and the webcam has been knocked twice. If results shift suddenly,
  check the cameras' table fits before suspecting code.

## 4. `~/arm_data`

What the code reads and writes (`S.data_dir`, default `~/arm_data`):

| File / folder | What it is | Matters? |
|---|---|---|
| `world.json` | The world model from the big solve: arm geometry, every camera's pose, every tag, the finger model, `tip_in_G` (with a `tip_fix`), tower lean, lens copies | **Yes, the most important file.** Back it up before anything writes it. |
| `table_model.json` | The exact table check's model (`tools/export_table_model.py`) | Yes |
| `arm_map.npz` | The safety map (`tools/build_arm_map.py`) | Yes. `Zone()` refuses to start without it. |
| `plan_table.json` | The precomputed plans, stamped with the three files above | Yes, for speed (§3) |
| `slack_gp.json` | The joint-slack model, stamped with `world.json`'s md5 | Yes, used at the hover |
| `home_pose.json`, `base_home.json`, `scan.json` | Home pose; basehome's taught pose and picture position; look poses and how far the base may turn | Yes. Re-teaching them changes behaviour. |
| `timing.json`, `tag_sizes.json`, `tower_tilt.csv`, `webcam_controls.txt` | Old firmware timing; measured tag sizes; tower tilt; the webcam's settings | Small, keep |
| `grasp_runs/grasp_*.json` | One per grab: flags (`args`), code/data hashes, the block, the plan, the outcome, per-phase times, **raw tag corners of every look** (`outcome.looks_raw`), and from 22 Oct a full trace of every move/look/wait plus Pi CPU and temperature | **Yes: the run record** |
| `grasp_runs/snap_*.json` | `--snap`: the block's reading, every sighting, the pose (`seen_from`: joints, base offset, table fit), `args` | Yes: replay input |
| `show/<time>.json` | One per show: every round's outcome, times, set-downs, the same raw looks and traces | Yes |
| `survey/<time>/` | `poses.jsonl` (one line per pose), `meta.json` (lens calibrations, tag sizes), `motion.jsonl.gz` (every frame's tags, moving or not) | Yes for world-model solves, otherwise big and old |
| `film/<time>/` | `--film`: JPEGs at 2 frames/s, 640 px wide, **with tag boxes drawn on them**, named by arrival time | **Skip** for anything quantitative. Fine for watching what happened. |
| `hover_tune/`, `track_*.jsonl`, `touch_*.jsonl` | Old tuning and tracking logs | Skip |

Lens calibrations are `~/calib_<camera>.json` in the home folder, **not** in `arm_data`. `world.json` carries its
own copy, and `World()` falls back to the home-folder files only if that copy is missing.

The best show's run files are also in `arm/results/2026-10-23_best_show/`, so some tools work without a Pi copy.

## 5. Testing before anything touches the arm

1. **Tests:** `cd arm/pi && python -m pytest -q` (85 tests; CI runs them on every push). `test_core.py` checks
   every module for undefined names (after an edit once deleted basehome's homing functions unnoticed) and replays
   the grab's move order with fake moves. `test_world.py` checks the world model and the numba path.
2. **Offline replays on the laptop**, against a copy of `~/arm_data`:
   - `python tools/replay_grasp.py <arm_data copy> <snap files or folder> --table-margin 15 --grasp-depth 10
     --hover-clear 0`: would every move check pass for those blocks?
   - `tools/replay_place.py`: the set-down planner over recorded rounds.
   - `tools/show_report.py <show json>`: a show's numbers.
   - `tools/timeline.py`: where a traced round's time went.

   **Use the same flags as the run you're comparing to**, or the replay tests a different planner. One replay
   compared world models while skipping the grab's own acceptance test, and showed plans the real grab would refuse.
3. **Regression check:** before changing any grab code, replay the existing snaps with the new code and confirm
   that, with your new flags off, the plans and checks come out identical.
4. **Deploy to the Pi** (Blaine runs it): build `armlab_pi.zip` (`arm.py`, `armlab/`, `tests/`), then on the Pi
   `cd ~/arm2 && md5sum ~/armlab_pi.zip && unzip -o ~/armlab_pi.zip && python3 -m pytest -q tests`. Give him the
   md5 so he can confirm it's the right zip.
5. **First run of anything new on the arm**, in this order, with Blaine's hand on the power:
   1. `status`;
   2. `--dry` (plans, no motion);
   3. `--confirm N` (Enter before each of the first moves; it prints each move and the tightest clearance on the
      way);
   4. `--hover` (stops at the hover);
   5. only then a `--grab`, at a far block (320–370 mm with a straight way in has been the most reliable), at the
      default slow speed beside the block (8°/s).

   One change at a time. Ask him to check the supply voltage first if the arm has been sitting.

## 6. Adding code to `modes/grasp.py`, `motion.py` and the safety checks

**`modes/grasp.py`** is about 2,600 lines of state and order-dependent steps.
- Module globals change at runtime: `show.py` sets things like `G.PRACTICE_R` while a show runs, and `LAST_BLOCK`
  carries between rounds. A function can behave differently inside `show` than inside `grasp`.
- Several functions return tuples that many callers unpack (`find_cube`/`_find_cube` →
  `(a, off, fit, cube, seen_all)`). Change the shape and every caller breaks.
- The cube dict from `cube.locate` flows everywhere:
  - `xyz` (top-tag centre, table frame) and `yaw_deg` (folded to −45..45) drive the planner and `cube_gap`;
  - `cams` {cam: px} and `close` drive `BlockFilter`'s σ and its 15 mm gate (`cube.look_sigma`);
  - `above_table_mm`, `tops` and `px` are printed and saved.
- `gripper_sees` (a close look only counts if the gripper camera itself saw the block) exists because the webcam's
  reading at the hover was once taken as the close look, and the fingers closed short.
- `grasp.py:_replan` keeps the first plan's face (`face_deg`): the close look moves the aim but never corrects the
  turn.
- Several 22 Oct changes went in with little arm testing (the early base turn, `--close-in`, `go_watching`, grip
  114, the loose re-plan retry). Don't assume a code path is proven just because it exists.
- Don't split the file or rename things as a side job. Blaine considered splitting it and judged it risky.

**`motion.py`:**
- `move_to` and `travel` check the target against the zone and the path against the margin, and a live watcher
  stops the arm if clearance drops 10 mm below the margin.
- `move_unchecked` and `move_base` don't check the arm. Never call them from anything new.
- `_glide` polls the arm every 50 ms; a long blocking call inside a move delays the stop.
- `S.moving` decides whether Ctrl+C sends a stop. If you add a new way of moving, set it.

**`safety.py`, `tablecheck.py`, `fastik.py`:**
- The safety map is built from tape-measure kinematics and one fixed hand. The exact check builds the real hand
  (rotate, gripper, base, slack) from the world model, and it's the one to trust near the table.
- The compiled table check lives in `fastik.py` too. A change to `tablecheck.py` that isn't mirrored there makes the
  planner and the move checks disagree.
- The move checks already read 1–3 mm tighter than the planner's real-pose checks, and the slow way in allows
  exactly that difference plus 2 mm (at most 5). New checks need the same care, or plans get refused at the arm.
- The block-as-obstacle check (`cube_gap`, `CUBE_R_MM = 40`) only knows the block the code located. It can't
  protect anything on the table it doesn't know about.
- The firmware clamps every joint to its limits whatever sends the command. That's the last layer, not a plan.
- Treat these files as protected: changes go through Blaine, with a replay showing the check isn't looser.

## 7. Decisions for this study (added Nov 15)

These were decided with Blaine after the notes above were written. Where they differ from anything above, these
win.

**Lab mode is the one deliberate exception to "an agent never commands the arm."** The experiment agent never runs
anything on the arm directly. It can only call the MCP tools, which forward to lab mode on the Pi, which Blaine
starts himself, with a timer. Everything else in §0 still holds for you.

**The look tool:**
- Moves the arm to a fixed high look pose first, then turns the base.
- Turns the base only with `motion.pan_move` (checked), never `move_base`.
- Only allows base angles inside the range grasp already uses (`scan.json`). Anything outside is refused.
- The fingertips never go below 50 mm above the table. Blocks are about 51 mm tall and a light bump is acceptable.

**Heat:** at most 10 minutes of continuous moving, then a forced rest, plus the shoulder sensor as a hard stop once
you've confirmed its reading moves.

**Locking down the network:**
- Change the ESP32 firmware so moves are accepted only over the cable, or only with a token, over WiFi. Plan it and
  show Blaine the change before flashing, and keep the old firmware ready to flash back. Check that the cable,
  `status` and the web page still work the way Blaine wants afterwards.
- Make the camera server listen only on the Pi itself. Lab mode, which runs on the Pi, is then the only door from the
  network, and it needs its own token.
- Keep the experiment agent's no-network sandbox as well.

**A real lock:** add a lock file that `arm.py` and lab mode both check, so they can never drive the arm at the same
time (§3 says there is none today).

**Shared data:** the study code and Blaine's original code share `~/arm_data`. The study code must never write
`world.json`, `plan_table.json`, `slack_gp.json`, `table_model.json` or `arm_map.npz`.

**Where the study runs on the Pi:** from its own folder (for example `~/untagged_study_arm`), never from `~/arm2`, so
the original 8/8 setup stays untouched.

**Grasp flags for both the tagged baseline and the untagged runs:** `--grasp-depth 10 --table-margin 15 --hover-clear
0` (so the plan table applies), plus the study switches `--hunt off --no-blind --no-watch --hand-rel --height-stop`.

**Baseline block:** the old tagged block. The cap is only a grading tool and is never on during a pick.

**Checking `~/arm2` against 70235f0:** Blaine can run
`ssh blaine@raspberrypi "cd ~/arm2 && find arm.py armlab tests -name '*.py' -type f | sort | xargs md5sum" > pi_md5.txt`
and you compare it with `arm/pi`.

**Before each arm session:** check the cameras' table fits, since a knocked camera shifts results in a way that looks
like a code problem.

## 8. How to work with Blaine

- He runs everything on the arm and pastes the output back, and he reads results closely. Give short copy-paste
  commands: PowerShell for the laptop and bash for the Pi, each with its `cd`. Keep the paths exact.
- He makes the commits and pushes. Edits should read like his own code: plain comments, no AI phrasing.
- Report numbers, say where each came from (a replay, the arm, a guess), and say what you're unsure of.

## 9. From the private repo's notes (added Nov 15)

Taken from `../arm_private` (`docs/NOTES.md`, `docs/HANDOFF.md`, git history), which is read-only for this study.
Dates are when the note was written; check anything physical against the arm before relying on it.

### Which code is where

- `~/arm2` on the Pi is the private repo's `grasp-fixes-1022` branch: every `.py` matches `53d75c7` (23 Oct
  03:19; nothing after `cabf8e4` changed Python). The 8/8 best show (23 Oct 02:08) ran on `17ae40c`. Between the
  two: the slack model's prediction is logged at the hover (printed and saved, never used to move), the demo page
  got move-check and link-timing readouts, and the search's still looks wait for the base cameras only.
- `arm/` (public `70235f0`) has the same logic as `~/arm2`, checked file by file with comments and docstrings
  stripped (Nov 15). The 28 files that differ only drop comments, dead code that only the 26 removed modules used
  (the old `grab`/`pick`/`demo`/`scan`/`find` paths, `fastik._solve`, `world.named_point`, `safety.path_poses`,
  unused config constants), change printed text, and split `modes/grasp.py`'s doubly defined `LOOK_STEP_DEG`
  (4.0 both times) into `LOOK_STEP_DEG` and `LOOK_PAN_DEG` (both 4.0). Flag defaults are the same. One printed hint
  is wrong in the public copy: `survey`'s "copy it to the laptop" line says `pi@raspberrypi`; the user is `blaine`.

### The arm as it is now

- **18 Oct shoulder reseat:** the horn moved about +90 slider steps. `k1` went 0.466 → 0.398 deg per step, usable
  shoulder commands are about 1–72 (it stalls near 66–72 depending on posture; gravity, not the range), the
  firmware limit is `{0, 75}` (firmware 4.20), and the rest pose's shoulder is 5.8 (it was 104). Everything
  measured before 18 Oct is void for the arm's geometry.
- **The +30 shoulder trim is part of the baseline.** It predates the reseat and every survey was taken with it.
  Don't clear it without re-measuring everything.
- **Power-on:** with the servos off the ESP32 reports 90/90/90, and powering them on drives to that pose. Hold the
  arm. `wake` refuses while the stored rest pose is still 90/90/90.
- **Hands:** gripper slider up closes it; travel/working value 80; it closes on the block at 114 (was 112 until
  `cc2dfeb`). Wrist rotate level is 42, capped at 112. The squeeze check needs the finger tags 31/32 (11.8 mm).
- **Tags:** 7 is 30 mm on the block's top. Never reuse IDs 0, 7, 9, 16, 31, 32, 33. Tag sheets print about 97.5%
  scale: measure the black square.
- **The fingertip was 10 mm off the fingers' centre line until 22 Oct** (on finger R). That was most of the empty
  squeezes. It is fixed in `world.json` (`tip_fix`, y +10 mm), measured by `tools/finger_center.py` from the
  gripper camera's film. Re-run it after anything touches the hand or the gripper camera; it rewrites `world.json`,
  which makes the plan table and `slack_gp.json` stale (§3).
- **The gripper camera only reads tags in the top ~540 px of its 864** (`GRIPPER_USABLE_Y_PX`): lowest corner
  above 500 px was read 48 of 49 times, below 650 px 5 of 117.
- **Each camera reads the block's top at a different height** (31 snaps, 194–445 mm out): tower +4.2 mm, webcam
  +9.0 mm, gripper a slope (−9 mm at 250 mm out, +11 at 450). `world.json` carries this as `cam_top_bias` and
  `cube.locate` takes it off. This affects the cap's answer spots: a `world.json` without `cam_top_bias` gives
  uncorrected heights.
- **The table has a step about 6 mm high on one side.** The table model is a plane and doesn't know.
- **The tower leans** about 0.032° per shoulder step, a bit more each day (`~/arm_data/tower_tilt.csv`).
- `arm_map.npz` is the pre-reseat map with its shoulder axis re-labelled, not a rebuild. Above its top row the arm
  has never been mapped.

### Where grabs work

- **Pickups:** 240 mm out has only the joint-space way in and held the block 0 of 9 times. From about 255 mm every
  block plans straight. The show used radii 270/305/340/375, and 345–388 mm was the most reliable range on 21 Oct.
  Pick the trial's marked spots inside about 270–375 mm.
- **Set-downs land about 16 mm further out than aimed** (32 set-downs), worse for steep ones. Of 31 "NOT confirmed"
  rounds, 24 were the camera not finding the block after a set-down, not a failed grab. That's why the study scores
  on the raw squeeze and the video, not on `RESULT`.
- **`--looks 1`:** the second base-camera look bought 0.3 mm (81 rounds) and costs about 5 s.
- **The re-plan's base turn wasn't applied before 22 Oct** (16 of 98 grabs lost 3–19 mm sideways). It is now
  (`turn_base_for`).
- **Wrist rotate pinned at 112:** on 22 Oct 13:10 the same block at 297 mm failed the re-plan 6 times at 12.2–12.7°
  off square. `71a1ed2`'s retry at the 17° fallback (`SQUARE_TOL_LOOSE_DEG`) re-plans all 6 offline; it is in `17ae40c`,
  `~/arm2` and `arm/`.
- Planning from scratch is 20–40 s on the Pi (minutes without numba). The plan table is what makes it seconds.

### Heat, power and the Pi

- **Rest rhythm** that worked: 10 min on, 4 min limp, plus 10 extra limp minutes after every third block. Adjust by
  touch: barely warm 15/3, warm but holdable 10/4, too hot 6/4.
- **Pi heat:** the dual-fan case peaked at 67.5 °C with no throttling (16 Oct). The single fan went past 80 °C.
- **The SD card filled to 100% twice** (10 and 13 Oct; other projects' logs). Check `df -h` before a session that
  saves photos.
- The ESP32's base count is saved to flash when the base stands still (4.9+), and the ESP32 is not powered from the
  Pi, so a Pi reboot doesn't lose it.
- **Calibration:** a lens calibration is only good at the resolution and focus it was made at. The gripper camera
  was calibrated at lens position 5.0 and runs at 3.0 (about 1% focal error, absorbed by the solve as a focal
  factor). Calibrations live in `~/calib_<camera>.json` and `world.json` keeps its own copy.

### Laptop

- PowerShell has no `&&` and no `unzip` (use `Expand-Archive`). "Extract All" nests an extra folder.
- Windows renames repeat downloads to `name (N).ext`, so give `scp` an explicit target name.
