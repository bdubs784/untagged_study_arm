# Study 1: can an agent write code that finds a plain block?

A fresh Claude Code session got the arm's cameras and wrote `find_block`. We froze it, plugged it into the grasp
program with `--locator untagged`, and ran 20 picks with the tag and 20 without.

| Folder | What's in it |
| --- | --- |
| `agent_template/` | What the agent started with: its brief and the script that builds its read-only copy of the arm. |
| `agent_code/` | What it wrote (`find_block.py`), unchanged, with its notes. |
| `groundtruth/` | The answer key: the tag lid and the script that records where the block really is. |
| `scoring/` | Runs `find_block` on the saved photos and grades it against the answer key. |
| `replay/` | The same grading on any computer, from the bundle on Releases. |
| `trials/` | The pick protocol, the printable spot markers and the pick log (every pick and how it went). |

Re-check the accuracy result without the robot: see `replay/README.md`.
