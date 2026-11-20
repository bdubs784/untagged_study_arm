# The experiment agent's code

Written by the experiment agent (a fresh Claude Code session, Claude Opus 5.5) on Nov 16, 2026, in about an hour, in its own locked-down repo. Copied here unchanged. Nobody on the team edited these files.

| File | What |
| --- | --- |
| `find_block.py` | The function the arm uses with `--locator untagged`. This is the frozen version (agent commit `a7a593a`, MD5 `20e86b5be7b0a4acf6ef9018ca3dc67a`), byte-identical to the copy on the Pi and in the replay bundle. 891 lines; imports only `time`, `numpy`, `cv2`. |
| `NOTES.md` | The agent's own notes: its method, its four attempts, and its self-checks against blocks centred on mat tags. |
| `scratch/` | The scripts it used to explore, tune and check its code (`evalgt.py`, `evalsets.py`, `ecc_eval.py`, …). They expect its repo layout (`data/`, `vendor/`), so they won't run as-is from here. |

The contract it was given (`study1_find_block/agent_template/CLAUDE.md`):

```python
find_block(images, pose, world) -> {"xyz": [x, y, z], "yaw_deg": float, "cams": [...]} or None
```

Here `xyz` is the centre of the block's top face in the table frame, in mm.

Its debug images and the 99 photos it took are not in git; they're in the data backup.
