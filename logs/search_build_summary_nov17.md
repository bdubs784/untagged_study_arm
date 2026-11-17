# Search experiment: offline build summary (Nov 17)

Everything is committed and pushed. CI is green (it had been failing since the morning's first push, on a lint error that was already in `lab.py`).

**Nothing touched the Pi or the arm, and WSL was left alone.** The only Pi contact was read-only: listing files, md5s, copying tests to the laptop.

## What's ready

| Piece | Where | Checked how |
| --- | --- | --- |
| Pluggable untagged search: `--search original \| patch \| <folder>` | `arm/pi/armlab/modes/grasp.py` | 145 arm tests (old behaviour unchanged) |
| `searchtest` mode: one search from home, no grab | `modes/searchtest.py` | tests with fakes |
| `relocate` mode: moves the block with ordinary grabs | `modes/relocate.py` | tests, plus **the real planner offline: 45/45 moves planned** |
| Lab `/search` and `/relocate` (`--lab-search`) plus MCP tools | `modes/lab.py`, `mcp_server/server.py` | HTTP round trips, end to end |
| The agent's brief and lockdown (`-Study search`) | `agent_template_search/`, `lockdown/search/` | read through; WSL needed to run |
| Paired evaluation: spots, Pi driver, analysis | `trials/`, `report/search_analysis.py` | end-to-end test with a fake `arm.py` |
| Deploy and rollback script | `trials/deploy_search.sh` | **not run** |
| Steps at the arm | `logs/search_runbook.md` | |

## Findings you can use in the report right away

- **Why S12 and S13 were missed:**
  - only the webcam had them in its picture, from stops +70/+76;
  - its line of sight passed 8–25 mm from the arm;
  - `find_block` missed them every time it looked from there. The redos found them where the line of sight was 41–54 mm clear.

  So the original stops weren't too few; one camera saw the corner, but too close past the arm. Figure: `report/fig_blind_map.png`.
- **The visibility rule behind the map** agrees with **39 of 40** real search looks, and still 39/40 leave-one-out. Ignoring the arm gives 32/40, so arm occlusion is the real cause.
- **Simulator** (its clock matches the 13 real searches to +0.6 s mean):

  | Search | Found | Mean time when it had to search |
  | --- | --- | --- |
  | original | 81% | ~12 s |
  | patch | 100% | ~22 s |
  | model-best order (8 stops) | 100% | ~14 s |

  So an agent has real room to beat the patch.

## Bugs found and fixed along the way
1. A tag glimpse (e.g. the lid lying on the table) could cut a search turn short. It now finishes the turn.
2. A re-posted strategy would have imported its **old** helper modules.
3. A malformed POST crashed lab mode's logging.
4. `search_eval` treated failed steps as done, and could credit a step with the previous step's file.

## What needs you
1. **Deploy** (laptop, Git Bash): `bash trials/deploy_search.sh`. It refuses unless the Pi still has the Nov 16 code; `--rollback` undoes it.
2. **At the arm**, runbook steps 1–4 (about 1 hour, no agent needed):
   - a few searches;
   - two supervised relocates;
   - the plumbing check;
   - a 10-spot original-vs-patch run. That one alone is a reportable result.
3. **WSL** (together), then the agent session and the final 24-spot evaluation (runbook steps 5–6).
4. **`Group23.zip`** was rebuilt with everything (313 files).

To stop the unattended-mode hook from nagging a future session: it's off (`.claude/UNATTENDED_MODE` deleted).
