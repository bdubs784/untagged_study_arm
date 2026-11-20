# Untagged block study: setup repo

This repo is where we **set up** an experiment. We are not solving it here.

**Status (Nov 19):** both studies are done (find_block Nov 16, the search follow-up Nov 17). This file is kept as the
instructions the setup session worked under; the rules below still apply to any change.

The experiment: a separate, fresh Claude Code session (the "experiment agent") gets camera tools and a read-only copy of the arm's world model, and has to write code that finds a plain block with no AprilTag in 3D. We plug its code into our grasp program with a flag and test whether the arm can pick the block up. Read `logs/PLAN.md` before doing anything.

## Where things are

| Folder | What it holds |
| --- | --- |
| `arm/` | Copy of github.com/bdubs784/camera_guided_robot_arm at commit `70235f0`. The robot code. All robot changes for the study go here. |
| `agent_sandbox/mcp_server/` | The laptop MCP server the experiment agent uses (photo, look, hover). Never copied into the agent's repo. |
| `study1_find_block/agent_template/` | What became the experiment agent's repo. Only things the agent is allowed to see. |
| `agent_sandbox/lockdown/` | The experiment agent's rules: managed settings, hook, sandbox test. Never copied into the agent's repo. |
| `study1_find_block/groundtruth/` | Cap answer-spot script, cap measurements, answer manifest. |
| `study1_find_block/scoring/` | Scorer that compares the agent's answers to the hidden answers. |
| `study1_find_block/trials/` | Trial protocol, marked spots, pick logs. |
| `study1_find_block/agent_code/`, `study2_search/agent_code/` | What the two agents wrote, frozen. Never edit. |
| `study2_search/` | The search follow-up: its agent brief (`agent_template/`) and test harness (`eval/`). |
| `logs/` | Plan, progress diary, handoff, help log, reviews, decisions. |
| `report/` | `scripts/`, `figures/`, `results/`, `paper/`. The report text is written by the students, not by AI. |

## Rules

1. **Never write code, notes, or comments about how to find an untagged block.** Not here and especially not in `study1_find_block/agent_template/`. That is the experiment agent's job, and anything we write could leak to it.
2. **Robot changes go only in `arm/`.** The first commit of `arm/` is an untouched copy, so every study change shows up as one diff.
3. **Never loosen a safety check.** The safety map, the exact table check, the firmware limits and `config.py` limits stay as they are. New tools may only add checks.
4. **Stop and ask Blaine before any new code moves the arm for the first time.** He runs every first test with a hand on the power switch.
5. **Never `move_unchecked`** in new code. All motion goes through the existing checked moves.
6. **Lab mode and `arm.py` never run at the same time.** Enforce it with a lock file both check.
7. **Data stays out of git.** Photos and answers live on Google Drive (what we chose to publish is on Releases since Nov 19). Commit only manifests.
8. **Pi limits:** numpy 1.24.2 and the Pi's own OpenCV. No scipy (broken on the Pi), no new packages, no trained models.
9. **Read `logs/PROGRESS.md` at the start of every session.** Keep it updated after every finished piece of work, and commit often.
10. **Read `logs/HANDOFF.md` before changing anything in `arm/`.**

## Build order

Each step works on its own, so we can stop after any of them and still run the experiment.

1. **The `--locator untagged` flag** in `arm/pi/armlab/modes/grasp.py`, as one wrapper with the switches listed in `logs/PLAN.md`. Prove with `tools/replay_grasp.py` and a few real tagged grabs that the flag off changes nothing.
2. **The cap and the answer-spot script** in `study1_find_block/groundtruth/`.
3. **MCP with the photo tool only** (no motion).
4. **The look tool:** fixed high look pose, then a base turn inside the allowed range.
5. **The hover tool:** normal grab hover height over a spot.
6. **Lockdown** in `agent_sandbox/lockdown/`, then the sandbox test.
7. **The experiment agent's brief** in `study1_find_block/agent_template/CLAUDE.md`, reviewed so it holds no hints.

The survey was cut.

## When we're done

`study1_find_block/agent_template/` plus a fresh `vendor/` (made by `study1_find_block/agent_template/make_vendor.py`) gets copied into a brand new repo. A Claude session that has never seen this repo or our setup chats starts there.
