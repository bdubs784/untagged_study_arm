# The search agent's code (frozen)

What the second agent wrote on Nov 17, copied unchanged from its repo at commit
`533f090cb5278fdff3e6813ce0b718caa7533f29`. This is the strategy behind the final search test (24/24, 23% faster
than the patch). Its brief is in `study2_search/agent_template/CLAUDE.md`.

| File | What it is |
| --- | --- |
| `search_strategy.py` | The strategy we tested: `next_look(history, info)` returns the next base angle. |
| `spots_data.py` | Its learnt visibility windows (which base angles see each spot), used by the strategy. |
| `sim.py`, `optimize.py` | Its own simulator and the look-order optimiser. |
| `lookdb.py`, `offline_check.py` | Its look database and offline check (renamed from `evaluate_offline.py`: "eval" was a banned word). |
| `looks.json`, `block_at.json` | Its record of the 50 looks and where the block was. |
| `masks/` | Where the arm covers each camera's picture. |
| `NOTES.md` | Its own notes. |

Checksums (match the copy that ran on the Pi): `search_strategy.py` b660f6d3e285e07b8e9ffe4d76653768,
`spots_data.py` 53278df9651f6435d12c5aec257dac8f. Its `scratch/` folder (overlay photos, a cache) is left out.
