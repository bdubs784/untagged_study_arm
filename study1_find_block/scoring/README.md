# Scoring

Compares the experiment agent's answers to the cap answers (hidden from the agent): position error, turn error, detection rate, against the bars in logs/PLAN.md.

```powershell
python study1_find_block/scoring/run_agent.py <answers folder> <agent's untagged/ folder> <world.json> --out agent_answers.json
python study1_find_block/scoring/score.py <answers folder> agent_answers.json
```

`run_agent.py` gives `find_block` each kept spot's cap-off pictures, pose and the world model, never the answer, after the same banned-word scan the arm uses. `score.py` grades kept spots only: far within 15 mm and 5°, hover within 5 mm (distance between top-face centres), missing answers fail, GO at 70%. `test_score.py` checks the arithmetic.

**Same answers on every machine.** The Pi's cv2 was a mix of opencv-python 5.0.0.93 and opencv-python-headless 4.13.0.92, so before plugging the agent's code in we ran it on the same saved photos on the Pi and on a laptop and compared them: all 24 spots matched (0.00 mm apart; the replay repeats this check). To repeat it (exit 1 if any spot differs by more than 0.5 mm or 0.5°, or used different cameras):

```bash
python3 study1_find_block/scoring/run_agent.py <answers> <agent untagged/> <world.json> --out wsl_answers.json                  # WSL
python3 run_agent.py <answers> <agent untagged/> <world.json> --out pi_answers.json --code ~/untagged_study_arm  # Pi
python study1_find_block/scoring/compare_answers.py wsl_answers.json pi_answers.json
```
