# Study 2: can an agent write a faster search?

When the arm can't see the block from home it turns its base and looks again. Our original order missed a corner the
arm blocks from the webcam; our patch (a look every 6°) fixed that but is slow. A second fresh agent wrote its own
search strategy, which we froze and tested against both on 24 spots.

| Folder | What's in it |
| --- | --- |
| `agent_template/` | The agent's brief (the `next_look(history, info)` contract). |
| `agent_code/` | What it wrote: `search_strategy.py` and the model behind it, frozen at its commit `533f090`. |
| `eval/` | The test: `search_eval.py` (place the block from a map, check sweep, the three searches in shuffled order), `spot_map.py` (the map page), the spots files, the check and example strategies, and `deploy_search.sh` (copies it to the Pi). |

The analysis and figures are in `report/scripts/search_analysis.py`, `blind_map.py` and `search_sim.py`.
