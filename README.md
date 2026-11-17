# Can a coding agent replace the AprilTag? (CS 440 final project, Group 23)

Our robot arm finds blocks from an AprilTag on top. We gave a fresh, locked-down Claude Code session ("the experiment agent") camera tools and a read-only model of the setup, and no hints about the method. It wrote `find_block()`, which finds a **plain, untagged** block in 3D. We froze that code, plugged it into the unchanged grasp program with one flag, and compared picks on the same 20 squares with the tag lid on and with it off.

**Result:** tagged held 17/20. Untagged held 17/20 as run, and 18/20 after a search fix made mid-trial. Paired exact McNemar p = 1.00, so this is parity, not a difference. Before the live picks, `find_block` passed 9 of 10 accuracy spots against the lid's tag (median 3.9 mm).

## Start here

1. `agent_code/`: what the agent wrote: `find_block.py` (frozen at its commit `a7a593a`, MD5 `20e86b5b…`), its `NOTES.md` and its scratch scripts.
2. `trials/pick_log.md`: every pick, with its run file, squeeze result and notes.
3. `report/`: the paper (`report/paper/`), its figures, and the scripts that make them from the data.
4. `logs/project_brief.md`: the facts and numbers in one place.

## What's where

| Folder | What it holds |
| --- | --- |
| `arm/` | The robot's code: Raspberry Pi (`pi/`), ESP32 firmware, hardware, simulation, tools. A copy of our arm repo at `70235f0`; the study's changes are one diff on top. The study added `--locator untagged` (`pi/armlab/modes/grasp.py`), lab mode for the agent (`pi/armlab/modes/lab.py`) and the lock file (`pi/armlab/lock.py`). |
| `mcp_server/` | The laptop MCP server that gave the agent its three tools: `photo(cam)`, `look(base_angle)`, `hover(x, y)`. |
| `lockdown/` | The agent's rules: Claude Code sandbox settings (no network but the API and our server), the edit-only-`untagged/` hook, WSL setup, the start scripts that refuse to run with anything missing, and the sandbox test. |
| `agent_template/` | The agent's starting repo: its brief (`CLAUDE.md`, the task and function contract only) and `make_vendor.py`, which builds its read-only copy of the world model and arm code. |
| `agent_code/` | The agent's output (see above). |
| `groundtruth/` | The answer key: `answer_spot.py` reads the lid's tag (lid on), saves plain photos (lid off), reads again (lid on); `make_cap_tag.py` prints the lid's tag. |
| `scoring/` | `run_agent.py` runs `find_block` on the saved plain photos; `score.py` compares its answers to the key. |
| `replay/` | Re-runs the accuracy check offline from the data bundle, with no arm needed. |
| `trials/` | The protocol, the printable squares, `tally_grabs.py` (reads the run files) and the pick log. |
| `report/` | `make_figures.py`, `make_overlay.py`, `make_agent_figs.py`, the figures, and the LaTeX paper. |
| `logs/` | Help and data-request log, fact brief, venue format, planning notes. |
| `PLAN.md`, `PROGRESS.md`, `HANDOFF.md`, `CLAUDE.md`, `.claude/` | Our working plan, a dated progress log, the arm's handoff notes, and the instructions for the Claude Code session that built this setup. Kept as the record of how AI was used. |

Data (photos, run files, answer spots, the agent's photos and transcript) is not in git. It lives in the replay bundle and our Drive backup.

## How to run

**Tests** (laptop or Pi; there's a GitHub Actions workflow too):
```
cd arm/pi && python -m pytest -q          # arm code, incl. the locator flag, lab mode and the lock
python -m pytest -q groundtruth scoring mcp_server
```

**A pick on the arm** (Pi, from the study's code folder; same switches for both runs):
```
G="--data $HOME/untagged_study_data --grasp-depth 10 --table-margin 15 --hover-clear 0"
python3 arm.py grasp $G --hunt off --no-blind --no-watch --hand-rel --height-stop                      # tagged
python3 arm.py grasp $G --hunt off --no-blind --no-watch --hand-rel --height-stop --locator untagged   # untagged
```

**Lab mode for the agent** (Pi). Photos only unless someone is at the arm:
```
python3 arm.py lab --data $HOME/untagged_study_data            # add --lab-motion only with a person at the power switch
```
Then on the laptop: `lockdown/setup_wsl.sh` once, then `lockdown/start_agent.ps1` (see `lockdown/README.md`).

**Answer spot** (Pi, arm still): `python3 answer_spot.py --spot A01 --offset-mm 4.5 --block-mm 50.5 --truth-cams torre`

**Replay the accuracy check** (any machine, no arm). Download `untagged_replay_bundle.zip` (22.5 MB: the 24 answer spots' plain photos, poses and lid-measured answers, the world model, the agent's code) from this repo's **Releases** page, then unzip it:
```
pip install -r replay/requirements.txt
python replay/replay.py untagged_replay_bundle
```
It runs `find_block` on every spot's photos, scores them against the lid's tag (9/10 pass, median 3.9 mm), re-scores under the stricter 1 mm / 1° agreement (7/7), and checks the answers match the ones the Pi gave. `MD5SUMS.txt` in the bundle lets you check nothing changed.

**Figures and the paper:**
```
python report/make_figures.py --data <pi_data> --bundle <untagged_replay_bundle> --transcript <agent .jsonl> --out report
cd report/paper && latexmk -pdf main.tex
```

## Requirements

`requirements.txt` lists the packages. The Pi runs Python 3.11 with numpy 1.24.2 and its own OpenCV. `find_block` uses only numpy and OpenCV (with `cv2.aruco`, 4.7 or newer).
