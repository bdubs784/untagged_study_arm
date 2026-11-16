# Untagged study: facts from the planning chat (16 Nov 2026)

These are facts that are hard to rediscover. Read them together with `HANDOFF.md` (the hardware, how to run the
arm, `~/arm_data`).

## Decisions Blaine approved

- **The flag:** `--locator untagged`. One wrapper, `locate_block(...)`, in `modes/grasp.py`, called from
  `find_cube`, `look_up_close` and `hand_rel`. With the flag off it calls `cube.locate` as now. With it on, it calls
  the agent's `find_block(images, pose, world) -> {"xyz", "yaw_deg", "cams": [...]} | None`, and the wrapper fills
  in the rest:
  - `above_table_mm` = z − `w.table_height(x, y)`;
  - every `cams` value 2.0 and `px` 2.0 (a σ multiplier in `cube.look_sigma`; drop them to 1.0 if hover errors come
    in under 5 mm);
  - `tops` = `{}`;
  - `close` set by the caller, as now.
- **Off with the flag:** the search sweep (`_sweep_to` stops on tag 7), so the round fails if the block isn't seen
  from home.
- **Off in both runs:**
  - hunting, via a new `--hunt off`;
  - the blind fallback (`BLIND_MAX_MM`);
  - the approach correction, via a new `--no-watch` (`go_watching`/`face_offset`).
- **`back_off_look` stays on in both runs,** through the wrapper and the gripper rule.
- **Gripper rule:** with the flag on, a close look counts only if `"gripper"` is in the agent's `cams` (the same
  role as `gripper_sees`).
- **Squeeze logging and scoring:** log the raw squeeze result before `lift_seen`. Score both runs on raw squeeze plus
  video, because `lift_seen` can turn `None` into `True` from tags in the tagged run only.
- **Height stop:** stop the round if `above_table_mm` is more than 12 mm from 50.8, in **both** runs. Today line
  ~1480 only prints.
- **`--hand-rel`:** on in both runs.
- **Pausing at the hover:** call `_pause_cams(("gripper",))` while `find_block` runs.
- **`camera_image`:** call `wait_fresh(time.time())` before fetching `/raw/<cam>`, which has no timestamp.
- **Before loading `find_block.py`:** refuse to start if it contains `http`, `socket`, `VideoCapture`,
  `subprocess`, `__import__`, `importlib`, `exec` or `eval`. (`cv2.VideoCapture("http://...")` can send a GET to
  the ESP32.)
- **The baseline uses Blaine's old tagged block**, not the capped plain block. There's no `--top-offset-mm`. The cap
  is only for grading and is never on during a pick.

## Safety facts found by checking the code

- **`--table-margin` only accepts 15 up to `--margin`** (`cli.py:181`), so lab mode's 100 mm floor needs its own
  check: the lowest hand point at least 100 mm above `w.table_height`, keeping the normal margins too. The floor has
  to clear a 50.8 mm block that the tools don't know is there, which is why it's 100 and not 50.
- **`motion.move_base` checks nothing but the cable limit.** Use `pan_move(..., zone)` or `survey.exact_base` for
  base turns.
- **Lab hovers** should plan a fake block with its top at 50.8 mm (a real hover sits ~110 mm up). A top at the floor
  gives gripper photos at the wrong scale.
- **`mode_survey`:**
  - it runs by minutes, not poses;
  - it goes limp every `--chunk` (`rest_limp`);
  - it moves the gripper (`pick_grip`) and wrist rotate;
  - its speed defaults to 100;
  - `GRIP_SHARE`/`LOOK_SHARE` are module constants.

  It also outlasts an MCP call, so it needs a job id and a status call. It was the first thing to cut.
- **The ESP32's HTTP server and the camera server are open to anything on the LAN, with no authentication.**
  - `docker --network none` would also cut the agent off from the Claude API. Use Claude Code's Bash sandbox with
    `allowUnsandboxedCommands: false`.
  - Put the policy in managed settings (`C:\ProgramData\ClaudeCode\managed-settings.json`). The agent could edit
    `.claude/` or `.mcp.json` in its own folder, and a new stdio MCP server runs outside the sandbox.
  - Test with Python, not just curl.
- **Lab mode's own HTTP port** needs a token. Check every request value on the Pi, not in the MCP server.
- **No lock exists between `arm.py` and anything else.** Add one if lab mode is built.

## The cap (ground truth)

- **Height:** subtract the measured thickness of the lid plus the tag.
- **Tag size:** measure the printed tag. It must be 30.0 mm (`TAG_MM[7]`). 1.7% oversize means about 8 mm of
  distance error at 500 mm for the far cameras.
- **On/off/on:** keep a spot only if the two cap-on reads agree within 1 mm and 1°.
- **Truth comes from the gripper camera at the hover** with `dq=None`, with the cap-on and cap-off photos at the
  **same joints**. Hover truth with `dq=None` doesn't carry over to another pose, so score the 20 picks on outcome
  only, not on look error.
- **A 180° flip finds only the tag's offset from the cap's centre, not its turn.** The turn is folded mod 90, so any
  flip leaves it unchanged. Print a pocket for the tag that's square to the cap's walls.
- **Lip:** keep it about 3 mm deep and 0.2 mm loose per side.

## Other facts

- **Best show (23 Oct, 8 of 8):** `python3 arm.py show --rounds 8 --stay-up --film --grasp-depth 10 --table-margin
  15 --hover-clear 0 --hunt back --hand-rel --looks 1 --pan-overlap`. The code was the private repo's `17ae40c`; the
  stamped md5s in the show json match it. The public copy is a cleaned version of that code.
- **Reach:** the base range is −57..+90 (`grasp.py:41`) and the practice area is 230–350 mm at bearings −45..+50
  (`modes/grasp.py:76`).
  - A block at bearing +58.9° failed with every hover "out of reach", because the base clipped at −57.
  - Mark all trial spots inside about 270–350 mm and −45..+50.
- **The new run's data dir is `/home/blaine/untagged_study_data`.** Its plan table (built 22 Oct 17:27) loaded, so
  its stamps matched.
- **Pass bar the plan settled on:** far look within 15 mm and 5°; hover look within 5 mm across, along and in height.
  - The turn matters most: `_replan` never corrects the first look's `face_deg`.
  - The fingers open to about 67 mm, so the room per side is 13.6 mm at 0° off square, 10 mm at 12° and 7.3 mm at
    24°.
- **Pi CPU:**
  - A show runs at 88% mean (96% p90) and peaks at 76.5 °C.
  - With the arm idle, detection runs at gripper 14.4/s (121 ms), tower 6.9/s (206 ms) and webcam 2.6/s (417 ms).
  - `find_block` gets about 1 s per look, numpy 1.24.2 and the Pi's OpenCV only: no scipy, no trained model.
- **Schedule:** go/no-go Nov 18, 9 pm (≥70% of answer spots pass); untagged picks Nov 20–21; report Nov 22–25; due
  Nov 27. If the lab tools slip, Blaine runs a capture script instead. Build order: the flag, then the cap and
  answer-spot script, then photo, then base-turn look, then hover look. Survey last, or cut it.
- **Nothing written for the experiment agent may hint at how to find an untagged block.**
