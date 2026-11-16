# Handoff from the planning chat (CS 440 final project, Group 23)

Written Nov 16, 2026 by the Claude chat that helped Blaine plan the project, review the other agents' work, and turn
their output into copy-paste commands. This chat never touched the code or the arm directly. Other handoffs exist:
`HANDOFF.md` in the setup repo (written by the agent that built the arm, covers hardware and the arm code), and
`PROGRESS.md` (kept by the setup agent, the most current record of what's built). **Where this file disagrees with
`PROGRESS.md` or the repo, trust those.** Things marked "unconfirmed" are things this chat never saw verified.

---

## 1. The class and the assignment

- **Course:** CS 440 Intro to Artificial Intelligence, Colorado State University, Fall 2026, Prof. Fabio Santos.
  Class topics: agents (PEAS, agent types, learning agents), uninformed and informed search, local search (hill
  climbing, simulated annealing; Lab 2 was hill climbing/SA on a vacuum grid), CSPs, adversarial search, MDPs, plus a
  guest lecture on SAT/logic (Prof. Darrell Whitley).
- **Group:** Group 23: Blaine Watkins and Andrew Barnett.
- **Due: Nov 27, 2026**.
- **Topic route:** "Propose your topic." The professor was told about it in class and said it's fine. Mandatory use
  of AI; preference for class topics.
- **Deliverables:**
  1. README with how to run plus `requirements.txt`.
  2. Code zipped as `group_name.zip`, plus the GitHub link in the README.
  3. Report in the venue's format, 4+ pages, sections: Abstract, Introduction, Related Work, Method, Results,
     Discussion, Conclusion and Future Work.
  4. Peer evaluation (0–100 per member, sum = members × 100, sent privately on Teams cc TAs; the grade is multiplied
     by the average peer score / 100).
  5. In-person students: presentation + Q&A. Online students: video up to 3 minutes, faces shown, all members
     present, must walk through the code functions. **No video = zero.** Link in `group_name.txt`.
  6. Optional extra credit: proof of submission to a real track plus a replication package on Zenodo/FigShare.
- **AI policy: AI may be used for the implementation, but NOT to write the report** (grammar/typo tools only). Never
  draft report text for Blaine. Helping with code, explanations, figures from real data, structure advice, and
  checking facts is fine.
- **The instructor may question any member about the implementation**, so both members need to be able to explain
  the code, including what the agents wrote.

### Listed topics (for Related Work and framing, not the project itself)

- MSR 2027 Mining Challenge (GitSkills: millions of SKILL.md files; SpecMine: spec.md files). Deadline Dec 23.
  IEEE format, 4 pages + 1 references, double-anonymous, **ethics section required**.
- NLBSE 2027 (co-located with ICSE 2027): Skill Classification tool competition (217 labels, Random Forest + TF-IDF
  baseline, micro-F1), Multitask Code Classification, and the GH-AW research challenge. Deadlines Nov 27.
- ICSE 2027 co-hosted events. The closest real venue for this project is **RoSE** (Robotics Software Engineering
  workshop), which ran with ICSE in 2025 and had a 2026 call. Whether a 2027 edition exists is unconfirmed.
- The assignment accepts short paper types: vision, early report, tool, "bad results". **A negative result is
  acceptable** as long as the trials actually ran.

### The approved proposal (verbatim, what was submitted)

> **Group 23**
> 1) AI agents in robotics
> 2) If we give an AI agent a 5 DOF robotic arm with two cameras for understanding its environment, that comes with
> a model for movement and a model for grabbing a tagged object, can the agent figure out how to apply that to an
> untagged object of the same or different dimensions? How can it make new tools to be able to accomplish this? An
> untagged object is a challenge because the agent doesn't know the object's dimensions and it can't calculate
> distances as easily. It has to develop its own tools from the tools we gave it.
> 3) We have to make sure the robot doesn't destroy itself, since the only feedback it has is from the cameras. This
> involves extensive testing and building an initial codebase that lets the robot experiment safely. We'll also
> write a lot of code that gives the AI agent a foundation, like how to move the hand in 3D space, the code for
> grabbing a tagged object, and basic camera tools for looking at the table. We'll also set up the objective so it
> isn't impossible for the AI. To measure it, we'll compare how often the agent successfully picks up the untagged
> object against our tagged baseline, and track how many attempts it needs and how many code iterations. We will
> also take note of interesting tactics it uses or points where it gets stuck.

Notes: the arm actually has **three** cameras. "Same dimensions" is the main goal; "different dimensions" is a
stretch goal / Future Work.

---

## 2. The final design (as of Nov 15 night)

**Question:** Can an AI coding agent build the code that finds a plain block (no tag) in 3D, well enough that the
arm's existing grasp program can pick it up?

**Three things measured:**
1. Locator accuracy vs. ground truth (far cameras: within 15 mm and 5°; hand camera at the hover: within 5 mm).
2. Pick success: 20 tagged picks vs. 20 untagged picks at the same spots.
3. How the agent got there: code iterations (its commits), which tools/photos it chose, data requests, and every
   time a human helped (logged by level).

**How it works:**
- A fresh Claude Code session (the "experiment agent") runs **sandboxed in WSL2** in `~/untagged_agent`. It writes
  `untagged/find_block.py` with the contract
  `find_block(images, pose, world) -> {"xyz", "yaw_deg", "cams"} | None`
  (xyz = center of the block's top face, table frame, mm, z = top height; yaw folded to −45..45; cams = cameras that
  actually saw the block).
- It gets photos only through three MCP tools: **photo(cam)** (no motion), **look(base_angle)** (high pose, base
  −57..+90°), **hover(x, y)** (grab hover height; works roughly 300–360 mm out). Plus a read-only world model in
  `vendor/`. It can ask humans to move/add/turn blocks ("data requests", logged separately from help).
- It never sees the grasp program and cannot grab.
- Blaine plugs its code in with **`--locator untagged`**, one wrapper (`locate_block` in `modes/grasp.py`) so tagged
  and untagged runs use identical code except the locator.
- **Grading uses a removable cap** with a 30 mm AprilTag 7 that sits on a plain printed block. Cap on = true answer
  from the tag; cap off = plain photo at the same spot. The agent never sees cap photos or answers.

**Why this design (decisions and rejected alternatives):**
- The agent builds code; it does **not** drive the arm live. Live LLM control is slow, costly per grab and
  unrealistic. This is the "agent as engineer" framing, and it matches the proposal's "make new tools / code
  iterations".
- Replace only the locator. Everything else (planner, safety, motion, squeeze test) stays tested.
- No pencil marks on the mat: the detector could learn the marks. Spots are placed from a hidden coordinate list
  using the cap's live tag reading.
- A printed plain block for the real trials, so a detector can't cheat off a tag pattern.
- Cap instead of painting the tag out digitally (painted photos don't look like a real plain block). The cap's tag
  pocket is printed square to the cap walls, because a 180° flip test can't find the tag's turn on a square block.
- Agent gets tools rather than a ready-made labeled photo set, so collecting its own data is part of the challenge.
  An independent reviewer recommended a hybrid; the final version keeps the tools but behind strict safety.
- Survey tool was cut (most code, rest-pose problem with blocks on the table, repeated looks give the same views).
- Baseline uses the **old tagged block** (the cap is never on during a pick), with the same grasp flags as the
  untagged run.
- Two independent reviewer subagents were run along the way (one neutral review of the project idea, one Plan A vs
  Plan B comparison). Both said keep the robot project; their main points are folded into the design above.

**Timeline (from the plan, may have slipped):**
1. Nov 15–16: flag, cap, MCP photo/look/hover, lockdown. (Mostly done, see section 4.)
2. Nov 16: ~10 answer spots for the go/no-go; 20 tagged baseline picks.
3. Nov 16–18: the agent works.
4. **Nov 18, 9 pm: go/no-go.** Go if ≥70% of answer spots meet the bars. Otherwise write up the offline results and
   run ~5 untagged picks to show how it fails.
5. Nov 19: plug in with the flag, dry runs at the hover, Pi timing check (~1 s per look budget).
6. Nov 20–21: 20 untagged picks (cap-on snap before each for the far-camera answer). One fix round if there's time.
7. Nov 22–25: report (written by the students) and video.

**Trial rules:** grasp mode only; flags for both runs:
`--data $HOME/untagged_study_data --grasp-depth 10 --table-margin 15 --hover-clear 0 --hunt off --no-blind --no-watch --hand-rel --height-stop`.
Same lighting, same model, agent code frozen before real picks. A pick counts only if the raw squeeze says held
**and** video shows the block lifted (`held is None` counts as a fail). Trial and answer spots in the 300–360 mm band
(the hover tool's range) and separate from anything the agent practiced on. **Never have the cap and the old tagged
block on the table at the same time** (both are tag 7).

---

## 3. Where everything lives

**GitHub**
- `bdubs784/camera_guided_robot_arm`: public arm repo. The study is based on commit **70235f0**.
- `bdubs784/robot-arm`: private arm repo, with full notes. The 8/8 demo ran on its commit **17ae40c**. The Pi's
  `~/arm2` is the private `grasp-fixes-1022` branch at **53d75c7**.
- `bdubs784/untagged_study_arm`: the setup repo (private).

**Laptop (Windows, user `blain`)**
- Setup repo: `C:\Users\blain\music\untagged-study-setup` (`arm/` = plain copy of public 70235f0 plus study changes;
  `mcp_server/`, `lockdown/`, `agent_template/`, `groundtruth/`, `scoring/`, `trials/`, `logs/`, `report/`,
  `CLAUDE.md`, `PLAN.md`, `PROGRESS.md`, `HANDOFF.md`).
- Private repo reference clone: `C:\Users\blain\music\arm_private` (read only).
- Original private working copy: `C:\Users\blain\Music\robot_arm\robot-arm`.
- `arm_data\` inside the setup repo: partial copy of the Pi's data (not in git). Test grab run files are in
  `arm_data\grasp_runs`.
- Secrets: `C:\Users\blain\untagged_study_secrets\` (lab token, `calib\` lens calibrations). Never in git, never
  readable by the agent.

**WSL2 (Ubuntu-24.04, user `blaine`)**
- Agent repo: `~/untagged_agent` (`CLAUDE.md` = the brief, `untagged/`, `data/`, `vendor/`, `.venv/`).
- Agent Python: **3.11.18, numpy 1.24.2, OpenCV 5.0.0 (opencv-python 5.0.0.93 installed with --no-deps)**.
- Token copy: `~/.untagged_secrets/` (600 file in a 700 folder).
- Claude Code 2.1.325 with its own login in WSL's `~/.claude`. `~/.claude/settings.json` must stay `{}`.
- Agent transcripts: `~/.claude/projects/-home-blaine-untagged-agent/*.jsonl` (copy out after the run;
  `scoring/model_log.py` reads them for which model answered each turn).

**Pi (`blaine@raspberrypi`, Raspberry Pi 5)**
- Original code: `~/arm2` (private version). **Leave it alone.** Original data: `~/arm_data`.
- Study code: `~/untagged_study_arm`. Study data copy: `~/untagged_study_data` (pass `--data` on every command).
  Never run `show` from the study folder (it writes to `~/arm_data/show` regardless).
- Lab mode: `python3 arm.py lab --data $HOME/untagged_study_data` (photos only) or add `--lab-motion` (moves; only
  when Blaine is at the arm). Port 8095, token required. Camera service port 8080 (`armcams.service`).
- Pi Python 3.11.2, numpy 1.24.2. **cv2 is a mix:** both `opencv-python 5.0.0.93` and `opencv-python-headless
  4.13.0.92` are installed in `~/.local` and share one `cv2` folder. Don't change the Pi. Before plug-in, run the
  agent's `find_block` on the same saved photos in WSL and on the Pi (`scoring/compare_answers.py`, within 0.5 mm and
  0.5°).

**Builds and commits seen in this chat** (from the setup agent's reports): public study build `5b66d8ff0a`, then
`740c72188e`, then `38bea83d24`; setup repo commits include 45f2951, 287deea (MCP photo), c418d80 (hover), 2828215
(lockdown), 6d57ffa, 749fb90, 1399602, 039b010, 98c9de2, 6606fea, f166a36 (final brief, plugins off), eac5314 (data
request line and log table).

---

## 4. Status as of Nov 15, ~9 pm

**Done**
- Step 1 flag and switches built and tested; 97, later 116, tests passing.
- Public study code deployed to the Pi. Ten-ish tagged test grabs run (16 run files copied to the laptop). Grab 1
  showed shoulder slack −10.9°. This chat never saw the setup agent's analysis of those runs.
- Private vs public code check: the 28 differing files are cleanup only (comments, dead code, a rename), no logic
  change. So the public copy should behave like the 8/8 code.
- MCP server with photo, look, hover, tested on the real arm. Look refuses base 120°. Hover refuses 260 mm.
- Lockdown (Claude Code sandbox in WSL, `--settings` from `lockdown/`, no network, deny rules, edit hook, only the
  `arm` MCP server). The full 31-item sandbox test passed; a token-less curl to lab mode gives 403.
- Re-test after fixes: no RemoteTrigger/Agent/SendMessage/ListAgents/Cron/ScheduleWakeup/Monitor; synced claude.ai
  skills off; bundled skills off; auto-memory off; built-in plugins plugin-authoring, agents-md and diff off.
- Model switching on safeguard flags set to pause (`switchModelsOnFlag` false), model pinned to `claude-opus-5-5`.
  (The sandbox-escape test prompt itself triggered a `[cyber]` flag once; the real task shouldn't.)
- Final brief written (`agent_template/CLAUDE.md`), including the data-request line.

**Next steps that were pending when this chat stopped**
1. In Ubuntu: copy the final brief into the agent repo and commit (last setup commit before the agent's own):
   `cp /mnt/c/Users/blain/music/untagged-study-setup/agent_template/CLAUDE.md ~/untagged_agent/CLAUDE.md`
   then `git -C ~/untagged_agent commit -am "Setup: final brief"` (set git user.name/email in that repo if needed).
2. Fresh `start_agent.ps1` session: `/skills` should be empty (no plugin-authoring), then `/exit`.
3. In a normal (setup) Claude Code session: `/plugin` → Installed → `privacy`, and report what it does. Keep it
   if it protects something, turn it off if it's only a feature.
4. Then start the real experiment agent in a **fresh** session (never `--resume`/`--continue` a test session).

**Not done or unconfirmed (check PROGRESS.md)**
- Plain blocks and cap printed? Tag measured at 30.0 mm with calipers? Cap thickness measured?
- Answer-spot list, trial-spot list, and the cap placement/answer-spot script (`groundtruth/`).
- The ~10 go/no-go answer spots and the 20 tagged baseline picks.
- Data md5 comparison of `~/untagged_study_data` vs the 8/8 stamps, and the replay tests (needed a better `arm_data`
  copy: tar excluding `film`, `survey`, `hover_tune`, `track_*`, `touch_*`).
- ESP32 firmware lockdown (moves only over the cable, or a token over WiFi) and the camera server listening only on
  the Pi: discussed and agreed, not seen done. The agent sandbox already blocks network, so this is a second layer.
- Lock file so lab mode and `arm.py` can't run at once: planned, not seen done.
- Shoulder thermometer: Blaine says it exists (the old HANDOFF said otherwise and was updated). Confirm lab mode
  reads it and the reading actually moves.

---

## 5. Hardware and arm facts worth knowing (short; HANDOFF.md has more)

- 5 axis: NEMA 17 base through a 40:1 worm (direction-dependent play ~0.85°), MG996R shoulder (printed planetary,
  spring counterbalance), elbow, wrist, wrist rotate; parallel gripper opening ~65 mm. Pi 5 plus ESP32 (cable link
  preferred). Servo supply 6 V (meter under load before long sessions; it sagged to 4 V once).
- Cameras: `torre` (Pi camera on the tower), `webcam` (USB on the tower), `gripper` (Pi camera on the hand).
- Block: 39.7 × 39.7 mm top, 50.8 mm tall. **No block has ever had side tags.** Tag 7 = AprilTag 36h11, 30 mm
  (`TAG_MM[7] = 30.0`).
- 8/8 demo (Oct 23) ran on the private code; it's prior context only. The study's baseline is the new tagged picks
  run with the study code.
- On power-on the servos drive to 90/90/90, so hold the arm. `move_base` is unchecked (use `pan_move`). The exact
  table check is the accurate one near the table; the safety map is conservative. Never loosen a check to make
  something pass.
- The ESP32 and camera server accept requests from anything on the home network with no password. That's why the
  agent has no network.

---

## 6. Gotchas hit in this chat (save the next one some time)

- **PowerShell vs Ubuntu vs Pi:** Blaine runs commands in three places. Always say which, and give each command as
  one unbroken line. Long commands that wrap get split and fail (it happened with `git archive` twice). Linux
  commands typed in PowerShell fail (`find`, `PI_PYTHON=...`); use `wsl` first or `wsl bash -c "..."`.
- **`~` doesn't expand inside double quotes in bash.** Use `$HOME` in things like `G="--data $HOME/..."`.
- `G="..."` only lasts in that terminal; re-run the `cd` and `G=` lines in a new one.
- The full `~/arm_data` is 3.7 GB / 86,609 files (mostly film frames). Don't `scp -r` it. Tar it on the Pi without
  compression, excluding the big folders, then copy one file.
- WSL `sudo` password was forgotten once: `wsl -d Ubuntu-24.04 -u root`, then `passwd blaine`.
- `uv` has no Python 3.11.2 download; any 3.11.x is fine (setup takes `PI_PYTHON=3.11`).
- `opencv-python 5.0.0.93` declares `numpy>=2`; install it with `--no-deps` after numpy 1.24.2, like the Pi.
- Claude Code's sandbox does **not** run on native Windows, only macOS/Linux/WSL2. Docker with no network would cut
  the agent off from Claude too, so it was rejected.
- Logging in to Claude Code in WSL writes `~/.claude/settings.json`; reset it to `{}` or `start_agent` refuses.
- An empty `~/untagged_agent/.claude/.cc-writes` folder is created by Claude Code itself; the start check now
  ignores empty folders.
- Your claude.ai skills sync into Claude Code (`~/.claude/skills/synced`); `syncClaudeAiSkills: false` keeps them
  out of the agent session.
- Windows `scp` warned about a Pi file literally named
  `C:\Users\Blaine\OneDrive\Desktop\Quant\suicandleshehe.csv` in the Pi's home folder (from another project).
  Harmless.
- `relax` without `--exact-table --table-margin 15 --data ...` gets refused because the coarse map says home has
  only 9 mm. With the exact check it's 28 mm and passes.

---

## 7. Report and video notes (ideas only; the students write it)

- Frame it as an early report on an AI coding agent building a perception component for a real robot under a safety
  harness. Tie to class: PEAS description of the agent; any parameter search the agent uses as local search (Lab 2);
  the safety layer as constraint checking.
- Things to report honestly: the 8/8 demo ran on earlier private code; the study baseline is new; the agent ran
  without subagents, bundled skills, or network; which model answered (from the transcripts); every intervention and
  data request; the WSL vs Pi OpenCV check; any safeguard flags or model switches.
- Possible related work (verify each before citing): Code as Policies, SayCan, Inner Monologue, VoxPoser, Voyager
  (skill library), AutoRT (robot safety constitution), plus the MSR GitSkills/SpecMine and NLBSE challenges for the
  "agents writing tools/skills" angle.
- Video: both members on camera, walk through the actual code functions (the locator wrapper, the agent's
  `find_block`, the safety tools), under 3 minutes. Record arm footage during trials.
