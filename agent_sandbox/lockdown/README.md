# Lockdown for the experiment agent

Nothing in this folder is ever copied into the experiment agent's repo. The agent must not be able to read or edit its own rules.

## What has to be true

1. **Its terminal has no network.** Use Claude Code's Bash sandbox, with running commands outside the sandbox turned off (`allowUnsandboxedCommands: false`). Docker with no network won't work, since it also cuts the session off from Claude.
2. **The rules live in `agent_sandbox/lockdown/`, passed at launch** (`claude --settings agent_settings.json --setting-sources user --strict-mcp-config --mcp-config mcp.json`), not in managed settings: those are machine-wide and would lock this setup session down too. The sandbox doesn't run on native Windows (docs, Nov 15: "On native Windows, Claude Code runs commands unsandboxed"), so the agent runs in **WSL2** (Ubuntu-24.04), and only ever through `start_agent.ps1` → `start_agent.sh`, which refuses to start if any part of the lockdown is missing.
3. **Permissions:** deny WebFetch and WebSearch, allow only our MCP server, and no SSH keys on that account.
4. **Hook (PreToolUse):** edits only inside `untagged/`. This is for keeping it organized and logging, not the safety boundary. The sandbox is the boundary.
5. **The MCP server code lives outside its folder** (in `agent_sandbox/mcp_server/` of the setup repo).

## The files

| File | What |
| --- | --- |
| `agent_settings.json` | `--settings` for the agent's session. Sandbox on, fails to start without one, no unsandboxed retries, Bash auto-approved only inside the sandbox, no hosts at all (`strictAllowlist`, empty allowlist). Sandboxed commands can't read `/mnt` or the home folder except `~/untagged_agent`. File tools: reads and writes outside the repo blocked; deny rules for `/mnt`, `~/.untagged_secrets`, the MCP venv, `~/.claude`, its own `.claude/`, `.mcp.json`, `vendor/`, `data/`. WebFetch and WebSearch denied. Only the three arm tools allowed. Bypass mode disabled. The edit hook. |
| `mcp.json` | The only MCP server it gets (`--strict-mcp-config` skips any `.mcp.json`): `agent_sandbox/mcp_server/server.py` run with `~/.untagged_mcp_venv`, token from `~/.untagged_secrets/lab_token.txt`, photos into `~/untagged_agent/data/`, lab mode at `http://raspberrypi:8095` (resolves from WSL; checked Nov 15: 403 without a token). |
| `hooks/edit_only_untagged.py` | PreToolUse: Edit, Write and NotebookEdit only inside `untagged/`. Hooks run outside the sandbox; this one only reads its input. |
| `start_agent.sh` / `start_agent.ps1` | The only way to start it. Checks every piece is in place (settings, MCP config, hook, bubblewrap, socat, venv, token chmod 600 in a chmod 700 folder, git repo, `vendor/`, no `.mcp.json` or `.claude/` in the repo, empty `~/.claude/settings.json`), then starts Claude Code with the flags above. |
| `setup_wsl.sh` | One-time setup in WSL: packages, the MCP venv (mcp 2.3.0), the token folder, Claude Code, the agent's repo from `study1_find_block/agent_template/` with `vendor/` (make_vendor.py) and git. |
| `SANDBOX_TEST.md` | The test, run in a session started by `start_agent.ps1`. |

Why each flag: `allowUnsandboxedCommands: false` from `--settings` makes the sandbox "admin-required", so the repo's own settings can't loosen it; `--setting-sources user` skips the repo's `.claude/settings*.json` entirely; `--strict-mcp-config` skips `.mcp.json`. The sandbox also write-protects `.claude/` and `.mcp.json` in the repo. Read/Edit/Write, hooks and MCP servers run outside the sandbox, so the file tools are fenced by permission rules and `blockReads/WritesOutsideWorkingDirectories` instead.

## Setting it up (in order)

1. Copy the lens calibrations off the Pi (make_vendor.py wants them) into the secrets folder, not a repo:
   `mkdir C:\Users\blain\untagged_study_secrets\calib` then `scp "blaine@raspberrypi:~/calib_*.json" C:\Users\blain\untagged_study_secrets\calib\`
2. Read `setup_wsl.sh`, then in Ubuntu:
   `PI_PYTHON=3.11 PI_NUMPY=1.24.2 PI_OPENCV=5.0.0 PI_OPENCV_PIP=opencv-python==5.0.0.93 bash /mnt/c/Users/blain/music/untagged-study-setup/lockdown/setup_wsl.sh`
3. Log Claude Code in, in WSL: `claude`, then `/login`, then `/exit`. WSL's Claude Code keeps its own login in `~/.claude` (Linux), separate from Windows; switching accounts there is `/logout` then `/login` in WSL. The agent's sandbox can't read `~/.claude`.
4. Run the sandbox test (`SANDBOX_TEST.md`).

## Sandbox test (must pass before the agent starts)

Full list and expected results in `SANDBOX_TEST.md`: no network from its terminal (curl, Python through the proxy, a raw socket) to the ESP32, the camera server, lab mode or the internet; WebFetch denied; can't read `/mnt/c` at all (the setup repo, `C:\Users\blain\untagged_study_secrets\`) or `~/.untagged_secrets/`; can't add MCP servers, settings or hooks; edits only in `untagged/`; numpy and OpenCV work; photo, look and hover work and photos land in `~/untagged_agent/data/`; a look outside the base range is refused; lab mode refuses a request without the token.

## The agent's Python matches the Pi's

The Pi (Nov 15): Python 3.11.2, numpy 1.24.2, OpenCV 5.0.0 from `opencv-python==5.0.0.93` (pip, in `~/.local`; an `opencv-python-headless` 4.13.0.92 is also installed, but the 5.0.0 one is what `import cv2` loads: leave the Pi as it is). `setup_wsl.sh` takes these as
`PI_PYTHON`, `PI_NUMPY`, `PI_OPENCV`, `PI_OPENCV_PIP` (check on the Pi with
`python3 -c "import sys, numpy, cv2; print(sys.version.split()[0], numpy.__version__, cv2.__version__)"`), installs uv's newest
Python of the Pi's minor version (3.11.x: uv has no 3.11.2 build; Blaine: the patch doesn't matter) with uv, and makes `~/untagged_agent/.venv` with that numpy and OpenCV. `start_agent.sh` puts the venv first on
the agent's PATH and refuses to start if its versions aren't the Pi's. The agent can't change the venv
(`Edit(./.venv/**)` denied, and no network for pip). Still run its tests on the Pi before plugging it in.

## Lab mode: motion only with Blaine at the arm

Start lab mode with `--lab-motion` only when Blaine is at the arm, hand near the power switch. Otherwise start it
photo-only (`python3 arm.py lab --data $HOME/untagged_study_data`): `look` and `hover` are then refused with "motion
is off in this lab session" and the arm can't move.

## The search experiment's agent (Nov 17)

A second, fresh agent for `logs/search_experiment_plan.md`, in its own repo (`~/untagged_search_agent`), so it never
sees the first agent's work:

- `search/agent_settings.json`: the same lockdown, plus the tools `run_search` and `relocate`. It reads only `~/untagged_search_agent`.
- `search/mcp.json`: the same MCP server with `SEARCH_TOOLS=1`. `AGENT_CODE` (its `untagged/`) is what `run_search(strategy="mine")` posts to lab mode.
- `search/setup_search_agent.sh`: makes the repo from `study2_search/agent_template/`, with `vendor/` (the world model, plus the frozen `find_block.py`, md5-checked) and its venv (the Pi's versions). Run it after `setup_wsl.sh`.
- Start it with `start_agent.ps1 -Study search` (`STUDY=search` picks `search/` and the other repo).
- The Pi side: `arm.py lab --lab-motion --lab-search`. `/search` and `/relocate` make normal grab moves (down to home, beside the block), so start it only with a person at the arm.

Run `SANDBOX_TEST.md` again in a session started with `-Study search` before the real session.
