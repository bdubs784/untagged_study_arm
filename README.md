# Can an AI coding agent teach a robot arm to see a plain block?

**Blaine Watkins and Andrew Barnett** · CS 440 final project (Group 23), Colorado State University, Fall 2026 · [MIT license](LICENSE)

Repository: https://github.com/bdubs784/untagged_study_arm

![The study in one picture: the AI agent's session on top, its frozen code running the arm below](report/figures/fig_pipeline.png)

## The short version

We built a 3D-printed robot arm that picks up blocks on its own: **[camera_guided_robot_arm](https://github.com/bdubs784/camera_guided_robot_arm)**. It finds a block by reading an **AprilTag**, a printed QR-like square stuck on top. With no tag, the arm is blind.

So we asked: **if we give an AI coding agent the arm's cameras and let it figure things out, can it write code that finds a plain block, with no tag, well enough to pick it up?**

- **The agent:** a brand-new Claude Code session, locked in a sandbox. It got three tools (take a photo, turn the arm to look around, hover over a spot), a read-only description of the arm and cameras, and the task. It got **no hints about how to do it**.
- **What it wrote:** in about an hour it wrote `find_block()`, 891 lines using only numpy and OpenCV. Then we froze the code and switched the agent off.
- **The test:** we plugged that code into our unchanged grasp program with one switch (`--locator untagged`). Then we tried 20 picks with the tag and 20 without, on the same 20 spots with the same block.

## The result

**Study 1: tag vs the agent's code, 20 grabs each on the same squares.**

| | Grabs that held the block |
| --- | --- |
| With the tag (our normal arm) | **17 / 20** |
| Without the tag (the agent's code) | **17 / 20** (18 / 20 with the patch search protocol) |

**A tie.** On this setup the agent's code did as well as the tag. Before the live picks we also measured its accuracy: in 10 checks at 8 spots it was a median **3.9 mm** off, and 9 of 10 were inside our limits.

![Same photo, two answers: where the tag says the block is, and where the agent's code says it is](report/figures/fig_overlay.png)

Small print: 20 picks per side is a small sample, so "a tie" means no detectable difference, not proof they're equal. We also changed one thing mid-trial (the patch search protocol) and report both numbers. The full list of caveats is in `logs/facts.md`.

**Study 2: can a second agent write a faster search?** 24 test spots, each searched from home by all three:

| Search | Found | Mean search time, including misses (the 21 spots that needed a search) |
| --- | --- | --- |
| Original untagged search protocol | 17 / 24 | 22.0 s (gave up after 7 looks on the 7 it missed) |
| Patch search protocol (a look every 6°) | 24 / 24 | 25.9 s |
| Agent's search protocol | **24 / 24** | **19.9 s** (23% faster than the patch) |

All of the difference is in the corner the arm hides from the webcam: there the patch took 45-55 s and the agent's
protocol 28-35 s. Everywhere else all three made the same stops.

## Quick start

Requires Python 3.11. Everything here runs on a laptop, without the robot.

**1. The tests** (no data needed):
```
git clone https://github.com/bdubs784/untagged_study_arm
cd untagged_study_arm
pip install -r requirements.txt
cd arm/pi && python -m pytest -q && cd ../..       # expect: 149 passed
python -m pytest -q study1_find_block agent_sandbox study2_search/eval     # expect: 16 passed
```

**2. Re-check the results** with the data on [Releases](https://github.com/bdubs784/untagged_study_arm/releases)
(download the three zips and place the unzipped folders into the repo folder; they should be IN the repo folder):
```
# Study 1: run the agent's frozen find_block on the 24 saved test photos and grade it against the tag
python study1_find_block/replay/replay.py untagged_replay_bundle
#   expect: "24 of 24 spots the same" and "this machine's answers match the Pi's"

# Study 2: rebuild the search table and figure from the raw results
python report/scripts/search_analysis.py --results untagged_study_data/search_final/results.jsonl \
    --spots study2_search/eval/search_spots.json --out out --predictions report/results/search_predictions_final.json
#   expect: original 17/24, patch 24/24, agent 24/24 (out/search_results.md, out/fig_search_results.png)
```

**3. Check each number in the paper**, from the repo root with the zips unzipped. `--out out` can be any folder.

| Claim | Command | Expect |
| --- | --- | --- |
| `find_block` accuracy: 9 of 10 checks pass, median 3.9 mm | `python study1_find_block/replay/replay.py untagged_replay_bundle` | `far: 9 of 10 pass ... median error 3.9 mm`, then `24 of 24 spots the same` |
| Picks: 17/20 with the tag, 17/20 without (18/20 with the patch), McNemar p = 1 | `python report/scripts/make_figures.py --data untagged_study_data --bundle untagged_replay_bundle --out out` | `out/table_results.md` |
| The agent's session: 35 changes to `find_block` in about an hour | add `--transcript untagged_agent_transcripts/study1_find_block_agent.jsonl` to the end of the command above | `timeline: ... change find_block 35 ...; 60 min` |
| Search baseline: original 6/10, patch 10/10 | `python report/scripts/search_analysis.py --results untagged_study_data/search_baseline/results.jsonl --spots study2_search/eval/search_spots_baseline.json --out out` | `out/search_results.md` |
| Search final: 17/24, 24/24, 24/24; agent faster on 19 of 24 | `python report/scripts/search_analysis.py --results untagged_study_data/search_final/results.jsonl --spots study2_search/eval/search_spots.json --predictions report/results/search_predictions_final.json --out out` | `out/search_results.md`, `out/search_table.tex` (Table II) |
| The visibility rule agrees with 39 of 40 real search looks | `python report/scripts/blind_map.py --world untagged_replay_bundle/world.json --runs untagged_study_data/grasp_runs --out out` | `rule vs the 40 real search looks of Nov 16: 39 agree` |
| The simulator calls found / not found right on 71 of 72 searches | `python report/scripts/fig_sim_vs_arm.py --results untagged_study_data/search_final/results.jsonl --predictions report/results/search_predictions_final.json --out out` | `found/not found right 71/72` |

**4. On the robot:** see [Running it on the arm](#running-it-on-the-arm).

## See it run

Demo runs filmed after the study, **sped up** (the grabs 2.5x, the agent's session 80x). On the left, a phone. On the right, the arm's own three cameras (tower, webcam, gripper), filmed by the Pi at the same time.

| With the tag | Without the tag (the agent's code) |
| --- | --- |
| ![The arm finds the block by its AprilTag lid and picks it up, 2.5x speed](docs/media/grab_lid_on_all_cams.webp) | ![The arm finds the plain block with the agent's code and picks it up, 2.5x speed](docs/media/grab_lid_off_all_cams.webp) |

**The first agent writing `find_block`** (Nov 16, about 1 hour at 80x). We didn't record its screen, so this one is **reconstructed**: the terminal is redrawn from its real session log (its own messages and tool calls, at their real times), and the photos are the ones it had the arm take, shown when it took them. Its arm requests are in orange.

![Reconstructed timelapse of the first agent's session: its messages and tool calls from the log, and the photos it had the arm take](docs/media/find_block_agent_replay.webp)

**The follow-up agent at work** (55 minutes at 80x): its terminal on the left; on the right, the photos from its latest look at the table, shown at the moment it took them, and what it asked the arm to do.

![Timelapse of the search agent's session: its terminal and the photos from each of its 50 looks](docs/media/search_agent_timelapse.webp)

*Note: in the second half, while the agent ran searches and relocated the block, no photos were saved (only its `look` tool saves them), so the photo panel dims and shows its last look while the arm carries on. The replay below shows what those searches looked like.*

**What it was doing in that second half, replayed:** the agent's frozen search protocol against our patch, the same block in the blind corner, filmed after the study by the arm's own cameras (2.5x). Patch: 9 looks, 49.7 s. The agent's: 3 looks, 31.8 s.

![Replay: patch takes 9 looks and 49.7 s, the agent's protocol 3 looks and 31.8 s, for the same block in the blind corner](docs/media/search_race_replay.webp)

**The `relocate` tool** the agent used to move the block between its tests: one ordinary grab whose set-down aims at a target spot (`arm.py relocate --to x,y`). This one landed 13 mm from the target. Replay, 2.5x.

![Replay: the arm finds the block, grabs it, carries it up and across, and sets it down near the target spot](docs/media/relocate_replay.webp)

Phone-only versions: [with the tag](docs/media/grab_lid_on.webp), [without the tag](docs/media/grab_lid_off.webp).

## Where to look

| If you want… | Open |
| --- | --- |
| The code the AI wrote | [`study1_find_block/agent_code/find_block.py`](study1_find_block/agent_code/find_block.py), plus its own notes in [`study1_find_block/agent_code/NOTES.md`](study1_find_block/agent_code/NOTES.md) |
| Every pick and how it went | [`study1_find_block/trials/pick_log.md`](study1_find_block/trials/pick_log.md) |
| Exactly what each agent was given | [`docs/agent_starting_repos.md`](docs/agent_starting_repos.md) |
| All the facts and numbers | [`logs/facts.md`](logs/facts.md) |
| What each agent was told and did | Its brief (`*/agent_template/CLAUDE.md`) and its full session in `untagged_agent_transcripts.zip` on Releases |
| The paper, its figures and the scripts behind them | [`report/`](report/) |
| How we kept the AI safe and honest | [`agent_sandbox/lockdown/`](agent_sandbox/lockdown/) and [`agent_sandbox/mcp_server/`](agent_sandbox/mcp_server/) |

## Study 2 in more detail

When the arm can't see the block from home, it searches by turning its base. Our original search missed two squares,
and our patch fixed that by looking every 6°, but it's slow. The follow-up asks a fresh agent to write a better search
protocol, tested on random spots against both of ours.

- **Why the original missed S12/S13** (`report/scripts/blind_map.py`, `report/figures/fig_blind_map.png`): the tower cameras turn with the
  arm, and the only camera that could see that corner looked past the arm too closely. The visibility rule behind the
  map matches 39 of 40 real search looks.
- **`report/scripts/search_sim.py`:** a simulator for search strategies, built on that rule. On the final test it called
  found / not found right on 71 of 72 searches; its times run about 7 s short (it leaves out the climb to the search
  pose).
- **The commands:**
  - `arm.py searchtest --search original|patch|<folder>`: one search from home, no grab;
  - `arm.py relocate --to x,y`: moves the block with ordinary grabs.
- **The test:** `study2_search/eval/search_eval.py --hand`. You place the block by eye from a map page (`study2_search/eval/spot_map.py`),
  a check sweep confirms where it is, then all three searches run from home in a shuffled order.
- **The agent:** `study2_search/agent_template/` (its brief), `agent_sandbox/lockdown/search/` (its sandbox) and `study2_search/agent_code/` (what it wrote).
- **The results:** `report/scripts/search_analysis.py` writes the table, figure and `report/results/search_results.md`.
- **Plan and steps:** `logs/search_experiment_plan.md` and `logs/search_runbook.md`.

## What's in this repo

```
arm/                 the robot's code (Raspberry Pi + ESP32), with our study changes on top
study1_find_block/   study 1: can an agent write code that finds a plain block?
study2_search/       study 2 (follow-up): can an agent write a faster search?
agent_sandbox/       how both agents were locked in, and the tools they got
report/              the paper, its figures, the scripts that draw them, and the result tables
docs/                the animations in this README, and the script that filmed them
logs/                our notes: plan, dated build diary, help log, facts for the report (see logs/README.md)
CLAUDE.md, .claude/  instructions for the Claude Code session that helped us build this (kept as the AI-use record)
```

| Folder | In plain words |
| --- | --- |
| `arm/` | Copied from [camera_guided_robot_arm](https://github.com/bdubs784/camera_guided_robot_arm) at commit `70235f0` (MIT, see `arm/LICENSE`); the first commit of `arm/` here is that copy untouched, so `git diff` shows every study change. Our changes: the `--locator untagged` switch, a safe "lab mode" for the agent, `searchtest` and `relocate`, and a lock so two programs never move the arm at once. |
| `study1_find_block/agent_template/` | What the first agent started with: its task and a read-only copy of the arm's model. |
| `study1_find_block/agent_code/` | What it wrote (`find_block`), unchanged. |
| `study1_find_block/groundtruth/` | The answer key. A lid with a tag fits over the plain block: tag on → we know where the block is; lid off → the photo the agent's code gets graded on. |
| `study1_find_block/scoring/` | Grades the agent's answers against the answer key. |
| `study1_find_block/replay/` | Re-runs that grading on any computer, no robot needed. |
| `study1_find_block/trials/` | How the 40 picks were run, the printable spot markers, and the pick log. |
| `study2_search/agent_template/` | What the second agent started with: its brief. |
| `study2_search/agent_code/` | What it wrote (its search protocol), frozen. |
| `study2_search/eval/` | The search test: placing the block from a map, running the three searches, the spots. |
| `agent_sandbox/lockdown/` | The sandbox: no internet, no reading outside its folder, edits only in its own code folder. |
| `agent_sandbox/mcp_server/` | The bridge that gave the agents their arm tools (photo, look, hover; search and relocate in study 2). |
| `report/` | `paper/` (LaTeX), `figures/`, `scripts/` (draw the figures from the data), `results/` (tables and numbers). |

Photos and run data aren't in git. The **[Releases](https://github.com/bdubs784/untagged_study_arm/releases)** page has:
- `untagged_replay_bundle.zip`: study 1's 24 test photo sets with their answers, and the agent's frozen code;
- `untagged_study_data.zip`: the search test's raw results and the run file of every pick;
- `untagged_agent_transcripts.zip`: both agents' full sessions (every message, reasoning step and tool call; photos
  left out), so you can see exactly what each was told and what it did.

## Words we use

| Term | Meaning |
| --- | --- |
| `find_block` | The function the first agent wrote: photos + the arm's pose + the world model in, the block's 3D position and turn out. |
| `--locator untagged` | The one switch that makes our grasp program use `find_block` instead of the AprilTag. |
| The lid (or cap) | A 3D-printed lid with an AprilTag that fits over the plain block: our answer key for where the block really is. |
| Answer spots `A01-A12` | Study 1's accuracy check: block positions measured with the lid on, then photographed with it off (10 kept checks at 8 spots). |
| Trial squares `S01-S20` | Study 1's pick trials: 20 paper squares, one tagged and one untagged pick on each. `S20` is `S01`'s spot with the block turned. |
| Pick | One grab trial (the paper calls them grabs). |
| Test spots `T01-T24` | Study 2's final search test (the 10-spot baseline before it reused the names `T01-T10` for other positions). |
| `F01` | The spot used for the lid-on / lid-off figure. |
| Home | The arm's resting pose; every search starts there. |
| Look / stop | One still look from one base angle. A **search** is the whole sequence of stops until the block is found or it gives up. |
| original / patch / agent | Study 2's three search protocols: our original look order, our patch (a look every 6°, written with the AI that helped us set up, after study 1), and the second agent's. |
| `torre`, `webcam`, `gripper` | The arm's three cameras: the tower camera (*torre* is Spanish for tower), a webcam beside it, and the camera on the hand. |
| Lab mode | `arm.py lab`: the Pi side of the agents' arm tools, with its own safety limits and a motion budget. |
| The two kinds of `CLAUDE.md` | `CLAUDE.md` at the top is what the AI helping *us* worked under; `*/agent_template/CLAUDE.md` is each experiment agent's brief. |

## Running it on the arm

**On the real arm** (Raspberry Pi; you need the hardware from [camera_guided_robot_arm](https://github.com/bdubs784/camera_guided_robot_arm)):
```
G="--data $HOME/untagged_study_data --grasp-depth 10 --table-margin 15 --hover-clear 0"
python3 arm.py grasp --grab $G --hunt off --no-blind --no-watch --hand-rel --height-stop                      # with the tag
python3 arm.py grasp --grab $G --hunt off --no-blind --no-watch --hand-rel --height-stop --locator untagged   # the agent's code
```

**Re-run the whole experiment with a new agent:** see [`agent_sandbox/lockdown/README.md`](agent_sandbox/lockdown/README.md). In short:
1. Set up WSL with `agent_sandbox/lockdown/setup_wsl.sh`.
2. Start lab mode on the Pi (`python3 arm.py lab --data $HOME/untagged_study_data`; add `--lab-motion` only with someone at the power switch).
3. Start the agent only through `agent_sandbox/lockdown/start_agent.ps1`.

**Redraw the figures:** the scripts are in `report/scripts/`; each one's `--help` says what data it needs.

## Requirements

Requires Python 3.11 (check with `python3 --version`), numpy and OpenCV 4.7 or newer (it needs `cv2.aruco`). The full list of Python packages is in `requirements.txt`; install them with `pip install -r requirements.txt`. The robot's Pi ran numpy 1.24.2 and its own OpenCV, and the agent's code was held to the same.

The laptop-only parts need a few more packages, which are also in `requirements.txt`: Pillow for the report scripts, and scipy for the tools in `arm/tools/`. scipy can't be used on the Pi.

`make_agent_replay.py` and `make_search_timelapse.py` (in `report/scripts/`) call **ffmpeg**, which pip can't install. Install it separately: `brew install ffmpeg` on macOS, or `sudo apt install ffmpeg` on Ubuntu/WSL. Check with `ffmpeg -version`.
