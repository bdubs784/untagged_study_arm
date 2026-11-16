# Progress

Read at the start of every session. Update after every finished piece of work.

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

## Open questions

- The brief says "Put it in `untagged/`" but the loader needs the file named `find_block.py` (copied into `arm/pi/agent_locator/`). Name the file in the brief?
- The brief says `cams` = "which cameras you used"; PLAN.md says the cameras that saw it, and the close-look rule counts on "gripper" being there only when the gripper camera saw the block. Change the brief to "saw"?
