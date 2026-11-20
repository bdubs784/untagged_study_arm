# Search experiment: runbook at the arm

Everything below was built and tested offline on Nov 17, then run at the arm the same evening (results in
`report_material.md`).
- Every new command makes only the arm's existing checked moves.
- Each first run happens with a person at the power switch.

Steps 1–4 need no agent and no WSL. Each one is a small result on its own.

Every Pi command below is shown with `$S` standing for the trials' switches. Set it once in each Pi terminal:
```bash
S="--data $HOME/untagged_study_data --locator untagged --hunt off --no-blind --no-watch --hand-rel --height-stop --grasp-depth 10 --table-margin 15 --hover-clear 0"
cd ~/untagged_study_arm
```

## 0. Deploy (laptop, Git Bash, about 2 min)
```bash
bash trials/deploy_search.sh
```
- It refuses unless the Pi still has the Nov 16 code. It backs that code up, copies, checks every md5, then runs the tests on the Pi.
- **Undo:** `bash trials/deploy_search.sh --rollback`

## 1. Searches without any agent (about 10 min, hand on the switch)
The arm moves exactly as in the Nov 16 untagged searches: home → search pose → base turns → home. **No grab.**

| Block placed by hand | Command | The blind map predicts |
| --- | --- | --- |
| On the S12 square | `python3 arm.py searchtest $S --search original` | **not found** (the S12/S13 corner) |
| Same | `python3 arm.py searchtest $S --search patch` | found after ~10 looks, ~35–45 s |
| On S05 (in view from home) | `python3 arm.py searchtest $S --search patch` | found from home, 1 look |

- Each run writes `~/untagged_study_data/search_runs/search_<time>.json`.
- **This checks** that the plug-in behaves like Nov 16, and that the blind map is right about the corner.

## 2. Relocate, supervised (about 10 min)
Normal grabs whose set-down aims at a target. **Watch the first carry closely.** It lifts, swings the base up high, comes across and sets the block down.
```bash
python3 arm.py relocate $S --to-polar 300,0          # middle of the area
python3 arm.py relocate $S --to-polar 260,-35        # into the S12/S13 corner
```
- It prints where the block landed, and stops if it can't see the block afterwards (tipped).
- Planning was checked offline: 45/45 moves (`trials/relocate_plan_check.py`).

## 3. The plug-in path (about 2 min)
```bash
python3 arm.py searchtest $S --search ~/untagged_study_arm/example_strategy
```
- `example_strategy` replays patch's own list, so this must behave exactly like `--search patch`.
- **This checks** loading, the banned-word scan and the history passing, before an agent depends on them.

## 4. Quick baseline experiment: original vs patch (about 30–40 min)
Draw 10 spots on the laptop, copy them over, and let it run. It relocates, then searches both ways at each spot.
```bash
# laptop
python trials/make_search_spots.py --world arm_data/world.json --home <pi_data>/home_pose.json --n 10 --seed 1118 --out trials/search_spots_baseline.json
scp trials/search_spots_baseline.json blaine@raspberrypi:untagged_study_arm/
# Pi
python3 search_eval.py --spots search_spots_baseline.json --strategies original,patch --pause
```
- Then, on the laptop, after copying `~/untagged_study_data/search_eval/results.jsonl` over:
  ```bash
  python report/search_analysis.py --results results.jsonl --spots trials/search_spots_baseline.json --out report
  ```
- **What you get:**
  - real found rates and times for original vs patch;
  - how well the simulator predicted each spot.

  It's reportable on its own, as the Nov 16 search patch measured properly.

## 5. The agent (after WSL is fixed)
1. `lockdown/search/setup_search_agent.sh` (with the Pi's version numbers), then `SANDBOX_TEST.md` in a `-Study search` session.
2. Pi: `python3 arm.py lab --data $HOME/untagged_study_data --lab-motion --lab-search` (a person at the arm).
3. Laptop: `powershell -ExecutionPolicy Bypass -File lockdown\start_agent.ps1 -Study search`.
4. Log any help in `logs/help_log.md`, as on Nov 16. When it's done:
   - freeze its `untagged/` (commit hash + md5 of `search_strategy.py`);
   - copy it to the Pi as `~/untagged_study_arm/search_agent/`.

## 6. Final evaluation (about 1.5–2 h)
1. Draw the test spots **after** the freeze (`--n 24`, a new seed), then copy the file to the Pi.
2. Run:
   ```bash
   python3 search_eval.py --spots search_spots.json --agent ~/untagged_study_arm/search_agent --pause
   ```
3. Run `report/search_analysis.py` on the results.

It resumes where it stopped, so it can be split over sessions.

## Stop and check if
- a relocate says it can't see the block after setting it down (it may have tipped);
- any run ends with an arm error: `search_eval` stops on its own;
- the shoulder gets hot: lab mode refuses on its own, plain `arm.py` runs don't, so give it a rest between batches.
