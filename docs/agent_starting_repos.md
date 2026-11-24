# What each agent was given

Each agent started in its own fresh git repo, in WSL on the laptop. These are those repos exactly as they were when
the agent's session began, taken from the repos' own git history (study 1's was recovered from the WSL disk backup).
Everything else the agent could reach came through its MCP tools.

## Study 1: find the block (Nov 16)

```
untagged_agent/
├── CLAUDE.md               the brief = study1_find_block/agent_template/CLAUDE.md
├── .gitignore              ignores data/*, .venv/, __pycache__/
├── untagged/               empty: the agent writes find_block.py here (the only folder it can edit)
├── data/                   empty: the tools save photos + poses here
├── vendor/                 read-only, made by study1_find_block/agent_template/make_vendor.py
│   ├── world.py            = arm/pi/armlab/world.py
│   ├── world.json          the world model = world.json in untagged_replay_bundle.zip (Releases)
│   ├── calib_torre.json    lens calibrations, a fallback only: world.json has its own copy
│   ├── calib_webcam.json
│   ├── calib_gripper.json
│   └── MANIFEST.json       md5 of every vendor file
└── .venv/                  Python 3.11, numpy 1.24.2, OpenCV 5.0.0 (the Pi's versions)
```

Tools (MCP, `agent_sandbox/mcp_server/server.py`): `photo(cam)`, `look(base_angle)`, `hover(x, y)`.

Its first commit was `16c23cd` (Nov 15), and the brief was finalised in `b8ee706` before the session. Its first
commit of its own is `2af4192` (Nov 16).

## Study 2: search (Nov 17)

```
untagged_search_agent/
├── CLAUDE.md               the brief = study2_search/agent_template/CLAUDE.md
├── .gitignore              same as study 1
├── untagged/               empty: the agent writes search_strategy.py here
├── data/                   empty
├── vendor/                 read-only, made by agent_sandbox/lockdown/search/setup_search_agent.sh
│   ├── world.py            same file as study 1
│   ├── world.json          same file as study 1
│   ├── calib_*.json        same files as study 1
│   ├── block_finder/
│   │   └── find_block.py   study 1's frozen find_block = study1_find_block/agent_code/find_block.py
│   └── MANIFEST.json
└── .venv/                  same versions as study 1
```

Tools: the three above plus `run_search(strategy, start_base)` and `relocate(x, y)`.

Its first commit was `3ea0105` (Nov 17), followed by two brief updates (`6e63179`, `e5401ff`) before the session.

## Checked

| File | md5 | Same in |
| --- | --- | --- |
| `world.py` | `8e7817558e6187a798f7d8f51282b948` | both agents, `arm/pi/armlab/world.py` |
| `world.json` | `fae1f8d5eecb5c3b580fcee1358c89f3` | both agents, the replay bundle |
| `calib_torre.json` | `5217438c263b2d193e471d510128c308` | both agents |
| `calib_webcam.json` | `250b4aa5f63632d295f12a6e962aecf9` | both agents |
| `calib_gripper.json` | `50d2ed9812552b6a682e99fc621d55ae` | both agents |
| `find_block.py` (study 2's vendor) | `20e86b5be7b0a4acf6ef9018ca3dc67a` | `study1_find_block/agent_code/find_block.py` |

Each brief at the start of its session is identical to the copy in this repo.

## Outside the repo

The rules that held each agent in (sandbox, network allowlist, edit hook, everything else switched off) were set
outside its repo, so it couldn't change them. They are in `agent_sandbox/lockdown/` (study 2: `lockdown/search/`).
