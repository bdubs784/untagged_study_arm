# Plan

## The question

Can an AI coding agent build the code that finds a plain block with no tag in 3D, well enough that our arm can pick it up with its normal grasp program?

We compare three things.

1. How close its answers are to the right answer, from the far cameras and up close at the hover.
2. How many of 20 untagged picks succeed, against 20 tagged picks.
3. How it got there: what it chose to look at, how many tries (commits) it took, and every time we had to help.

## The block and the cap

- Plain printed blocks, 39.7 x 39.7 x 50.8 mm, one matte color, clean sharp edges, no tag, no visible infill or seams on a face.
- One cap that slips over the top with a 30 mm tag 7 (AprilTag 36h11) in a pocket printed square to the cap's walls. Measure the tag with calipers, and reprint if it isn't 30.0 mm. Never change `TAG_MM`.
- The cap is only for grading. Cap on, the tag gives the right answer. Cap off, we take the plain photos at the same spot.
- Subtract the cap's measured thickness (lid plus tag) from the true height.
- For each answer spot do cap on, cap off, cap on. Keep the spot only if the two cap on readings agree within 1 mm and 1 degree.
- Answers at the hover only hold at that exact pose, so score hover looks only on answer spots taken at the same joints.
- Both runs use the same new solid block (Nov 16 change: the old tagged block is hollow). Tagged picks: the cap is on it. Untagged picks: no cap. With the cap the fingers grip ~4.5 mm higher up the block; a known difference, noted in the report.

## What the experiment agent gets

- The challenge and the answer contract, `find_block(images, pose, world) -> {"xyz", "yaw_deg", "cams"} | None`, where xyz is the center of the block's top face in table mm at top height, yaw_deg is folded to -45..45, and cams lists the cameras that saw it.
- MCP tools.
  - **photo(cam):** one raw photo plus joints, base, base offset and slack. No motion.
  - **look(base_angle):** arm to a fixed high look pose, then the base turns to an angle inside the allowed range, then photos.
  - **hover(x, y):** hand at normal grab hover height over a spot, then photos.
- A read-only copy of the world model (`world.py`, `world.json`, lens calibrations) in `vendor/`.
- A terminal to write and run Python, with no network.
- A few plain blocks on the table while it develops.

It does not get the grasp program, the planner, any way to grab, or the answers.

## Safety

- Every move goes through the existing checks with the normal margins. The look pose is checked clear across the whole base range once, ahead of time.
- Base turns are checked for the arm too, not just the cable limit.
- No gripper control in any tool.
- At most 10 minutes of continuous moving, then a forced rest. Lab mode reads the shoulder thermometer before every move and refuses above the existing limits.
- Lab mode on the Pi requires a token that only the MCP server has, checks every request value on the Pi side, and exits when its timer runs out.
- A lock file so lab mode and `arm.py` never run at once.
- The experiment agent runs in Claude Code's sandbox with no network, with running outside the sandbox turned off. Its rules live in managed settings outside its folder, and the MCP server code lives outside its folder too. Docker is out because no network would also cut it off from Claude.
- **Sandbox test before it starts:** from its terminal, curl and a Python request to the ESP32 and the camera server must fail, the MCP tools must work, and a look outside the allowed range must be refused.
- **Before plugging its code in on the Pi:** run its tests in the sandbox, search the code for http, socket, VideoCapture, subprocess, __import__, importlib, exec and eval, and Blaine reads the file. Then run its `find_block` on the same saved photos in WSL and on the Pi itself (`scoring/run_agent.py`, with `--code ~/untagged_study_arm` on the Pi) and compare with `scoring/compare_answers.py`: every spot within 0.5 mm and 0.5 degrees with the same cameras. The Pi's cv2 may be a mix of two pip packages (opencv-python 5.0.0.93 and opencv-python-headless 4.13.0.92 in one folder), so WSL's matching versions don't prove the Pi behaves the same. Nothing on the Pi gets changed.

## The flag

One wrapper, `locate_block`, in `modes/grasp.py`, called by `find_cube`, `look_up_close` and `hand_rel`.

- Flag off, `cube.locate` like now. Flag on, the agent's `find_block`. The wrapper fills `above_table_mm`, `px` (2.0), `cams` values (2.0) and `tops` ({}).
- With the flag on, the search runs too (changed Nov 16, Blaine: 17 of 20 tagged baseline picks needed it). Same search pose, same still stops; at each still look `find_block` gets the base cameras' pictures (the gripper camera is paused there, as in the tag search). The moving sweeps only watch for tag 7, so in their place the untagged search takes a still look every 6 degrees over the whole base range (added after S12 and S13 were missed: the tagged sweep found them at bases +41/+43, which no still stop covers). The first untagged pick (S01, no search) is redone; S12 and S13 get one redo each, and the report gives both the as-run and after-fix totals.
- `--hunt off`, the blind fallback off, and `--no-watch` for the approach correction, in **both** runs.
- With the flag on, a close look counts only if the gripper camera is in the agent's cams.
- `held is None` counts as a failed pick in both runs.
- Stop the round if `above_table_mm` is off by more than 12 mm.
- `--hand-rel` on in both runs.

## Tests

| Measurement | Counts as good |
| --- | --- |
| Error from the far cameras | within 15 mm and 5 degrees |
| Error up close at the hover | within 5 mm |
| Detection rate | as close to 100% as possible |
| Picks, 20 tagged vs 20 untagged at the same marked spots | squeeze test says held and Blaine sees it lift (live, no video) |
| Attempts per pick | a missed look counts as a failed attempt |
| Code iterations | the agent's commits |
| Tool use | how many photos, looks and hovers it chose |
| Help we gave | every time, logged as a hint, a direction, or we fixed code |
| Time per look on the Pi | about 1 s or less |

## Schedule

1. **Nov 15 to 16.** The flag, the cap and answer-spot script, MCP photo, then look and hover as far as we get.
2. **Nov 16.** About 10 answer spots for the go or no go, and the 20 tagged baseline picks.
3. **Nov 16 to 17.** Lockdown, sandbox test, create the agent's repo, start a fresh session.
4. **Nov 17 to 18.** The agent works.
5. **Nov 18, 9 pm. Go or no go.** Go if at least 70% of the answer spots meet the bars. If not, write up the results and run about 5 untagged picks to show how it fails.
6. **Nov 19.** Plug in with the flag, dry runs at the hover, timing check on the Pi.
7. **Nov 20 to 21.** 20 untagged picks on the same squares, no cap and no snap (picks are scored on outcome only; look accuracy comes from the answer spots). One fix round if there's time.
8. **Nov 22 to 25.** Report, written by us, and the video. Due Nov 27.
