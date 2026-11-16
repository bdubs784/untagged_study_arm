# Scoring

Compares the experiment agent's answers to the hidden cap answers: position error, turn error, detection rate, against the bars in PLAN.md.

```powershell
python scoring/run_agent.py <answers folder> <agent's untagged/ folder> <world.json> --out agent_answers.json
python scoring/score.py <answers folder> agent_answers.json
```

`run_agent.py` gives `find_block` each kept spot's cap-off pictures, pose and the world model, never the answer, after the same banned-word scan the arm uses. `score.py` grades kept spots only: far within 15 mm and 5°, hover within 5 mm (distance between top-face centres), missing answers fail, GO at 70%. `test_score.py` checks the arithmetic.
