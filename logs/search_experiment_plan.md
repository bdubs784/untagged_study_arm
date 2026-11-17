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

## Code notes (Nov 17, before building)
- **Search:** `modes/grasp.py` `search(w, zone, check, speed)` (~l.447).
  - The steps today: up to `SEARCH_POSE`, look; look where it was last seen (`aim_base_at`, uses `LAST_BLOCK`; **must be off for fair tests**); then the still stops (`search_stops(w)`, a greedy cover of `PRACTICE_R` × `PRACTICE_BEARING` from `_base_cam_px` / `_px_room`); then, untagged, the `UNTAGGED_STEP_DEG` grid (= B).
  - `find_cube(w, cams=BASE_CAMS)` at each still stop. The gripper camera is paused with `_pause_cams(SEARCH_PAUSE_CAMS)`.
  - **Plug-in point:** replace the `ends` list with `next_look(history, world)` calls. A = stops only, B = stops + grid.
- **Blind map:** reuse `_base_cam_px(w, X, b)` and `_px_room(cam, px)` with the arm at `SEARCH_POSE`. That's the same geometry `search_stops` uses. Arm occlusion isn't modelled there; `find_block` has its own capsule arm model if needed.
- **Carry (show):** ~l.2730. Up to `HIGH_POSE` holding the block, the base swings up high, then across and down. So big base turns happen in free space; `check_pan_move` / `check_base_turn` (l.613) cover the hand near the block. The landing is open-loop, and a check look follows (`placed_off_mm`, `let_go_off_mm`, `moved_after_release_mm`).
  - Pieces: `pick_shift` (l.~2306), `pan_shift` (l.1986), `radial_shifts` (l.2026), `shift_plan(d)` (l.2291), `CARRY_TO_R` / `CARRY_MAX_MM` 70.
  - For relocate: set the target via `CARRY_TO_R` + a pan to the target bearing, or a new `CARRY_TO_XY` used by `pick_shift`.
- **Show mode** (`modes/show.py`) calls `G.mode_grasp(args)` per round, so the `--locator` flag passes through `args`.
- **Lab mode:** `modes/lab.py` serves GET `/photo`, `/look`, `/hover` (l.344–361; `Mover` does the motion, `--lab-motion`). New endpoints go there: `/search`, `/relocate`.
- **MCP:** `mcp_server/server.py` has `call_lab(url, token, path, params, timeout)` and the `*_tool` functions. Add `run_search_tool` and `relocate_tool` the same way.
- **The agent's plug-in loader:** `load_agent(folder)` + `agent_scan` (the banned-word scan) in `modes/grasp.py`. Reuse them for the strategy file.
