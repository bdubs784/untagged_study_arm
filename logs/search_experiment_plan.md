# Search experiment: plan and scope (draft, Nov 17)

**Question:** starting from home with no idea where the block is, can a fresh agent write a search strategy that beats ours?

**Ours:**
- **A**, the original untagged search: still looks at the fixed stops only, and is blind in the S12/S13 corner.
- **B**, our patch: still looks every 6° over the whole base range, decided after seeing results.

**Measures:** found rate (paired across the same spots), seconds to find, and number of looks.

**Fixed for all three:** the block (39.7 × 39.7 × 50.8, cream), the frozen `find_block`, the search pose, the checked moves, and the base range −57…+90°.

## Steps (each one works on its own)

### 0. Ready
- **WSL back up:** attach the repaired disk copy (`untagged_study_secrets/wsl_backup/work.vhdx`) as Ubuntu, or run `lockdown/setup_wsl.sh` on a new distro.
- Check the agent sandbox with `lockdown/SANDBOX_TEST.md`.

### 1. Blind map (offline, no arm)
`report/blind_map.py`:
- For each table spot in the reach band (≈ 245–365 mm, base −57…+90°), use the world model to find which search stops show the block's top in each camera's picture, without being hidden by the arm model.
- Output: one coverage map each for A and B, with S12/S13 marked.
- **Go/no-go:**
  - if A's blind zone matches where S12 and S13 were missed, the model is trustworthy;
  - if B already covers everything, the agent can only win on speed (a fewer-looks question).

### 2. A search plug-in point (`arm/pi/armlab/modes/grasp.py`)
- `--search original | patch | <agent folder>`.
- **The strategy contract:** `next_look(history, world) -> base angle or None`, where `history` is the looks so far: angle, cameras, `find_block`'s answer.
- **Our code enforces:**
  - angles clamped to the base range;
  - at most N stops (e.g. 30) and T seconds;
  - the same look move and `find_block` check as today.
- A and B written as two built-in strategies. With `--search` left out, behaviour is unchanged.
- **Tests:** A and B reproduce today's stop lists; the clamps and caps hold; the existing 117 tests still pass.

### 3. Search-only runs
- `arm.py searchtest --search X`: home → search → record (found, time, looks, estimate) → home. **No grab.**
- One JSON per run in `<data>/search_runs/`.

### 4. Relocate (rough placement)
- `relocate(x, y)`:
  - **refuse** spots outside the reach band or the base range;
  - pick up with the normal grasp;
  - move by a base turn (`pan_shift`) plus in/out steps (`shift_plan`, ≤ 70 mm per round), walking over rounds if far;
  - gentle set-down;
  - a look afterwards reports where it landed (e.g. "aimed (300, 120), landed 12 mm off").
- **Accuracy doesn't matter:** a general area is enough.
- **Before big moves:** check that the carry's base sweep is clearance-checked while holding the block (`check_base_turn`), not just the end pose.
- **If the look after set-down can't find the block near the aim:** stop and ask (it may have tipped). A person watches every relocate in the first sessions.

### 5. Agent tools (lab mode + MCP server)
- **`run_search(strategy)`:** its strategy file goes through the same banned-word scan as `find_block`, then runs as step 3. It returns found / time / looks / photos.
- **`relocate(x, y)`:** for its practice runs.
- Plus the existing `photo`, `look`, `hover`.
- Token, lock, motion budget and temperature limits as before.

### 6. The agent's brief (v2)
- The task, the strategy contract, the limits.
- The two baselines named only as "a fixed-stop search and a 6° sweep": it may run them, but isn't shown their code.
- The metrics it must beat.
- No hints about the method, and no test spots.

### 7. Agent session
- About 1–2 h. Someone at the arm (it moves through `run_search` and `relocate`).
- Log any help it gets in `logs/help_log.md`, as before.
- Freeze its strategy with an MD5.

### 8. Evaluation
`trials/search_eval.py`:
- **Spots:** 20–30 random spots, drawn with a fixed seed **after** the freeze, spread across the band, with some in A's blind zone.
- **Per spot:** relocate there, then run A, B and the agent's strategy from home, in a shuffled order.
- **Also per spot:** check that "found" was right (the estimate within ~25 mm of where the relocate's look saw it land).
- **Time:** about 60–90 searches; roughly 1.5–2 h at the arm with someone watching.

### 9. Analysis and figures
- **Found rate:** paired across spots (Cochran's Q, then McNemar per pair, Wilson intervals).
- Time to find and number of looks, per strategy.
- The blind maps from step 1, with the found and missed test spots drawn on top.
- Update `PROGRESS.md`, the brief and `trials/PROTOCOL.md`.

## Effort
- **Code:** steps 1–6, about 1–1.5 days. The blind map is first and offline.
- **Arm:** a supervised first run of steps 3 and 4, the agent session (1–2 h) and the evaluation (1.5–2 h).

## Risks
- The carry sweep isn't fully checked while holding the block. This must be confirmed before big relocations.
- `find_block` false hits during the search (e.g. the chair) count as "found" when wrong; the confirmation in step 8 catches them.
- A relocate that tips or drags the block: the guard stops, and the person watching resets it.
- Time against the report deadline: steps 1–3 already give a reportable result (the blind map plus A vs B on real runs) even if the agent part slips.
