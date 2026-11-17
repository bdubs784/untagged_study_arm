"""Stop hook for unattended work. While .claude/UNATTENDED_MODE exists, stopping is blocked with a reminder of Blaine's
instructions (Nov 17). Delete the flag file to turn it off. After MAX_BLOCKS blocks in a row it lets the stop
through, so a session with genuinely nothing left can't loop forever (the count resets when the flag is recreated
or after a stop is allowed)."""
import json
import os
import sys

ROOT = os.environ.get("CLAUDE_PROJECT_DIR") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FLAG = os.path.join(ROOT, ".claude", "UNATTENDED_MODE")
COUNT = os.path.join(ROOT, ".claude", "UNATTENDED_MODE.count")
MAX_BLOCKS = 25

REMINDER = (
    "UNATTENDED MODE (Blaine is away, Nov 17): keep working on the search experiment build without asking for direction "
    "(logs/search_experiment_plan.md: blind map, search plug-in A/B + tests, searchtest mode, relocate, lab/MCP "
    "tools, agent brief, eval harness, analysis). Commit (and push) after each finished piece and keep PROGRESS.md "
    "current. Do NOT touch WSL, do NOT move the arm, do NOT deploy to or change anything on the Pi; never loosen a "
    "safety check; new motion code waits for Blaine's first supervised run. If everything buildable offline is "
    "done, write up what's ready and what needs Blaine, commit, then delete .claude/UNATTENDED_MODE and stop."
)


def main():
    if not os.path.exists(FLAG):
        if os.path.exists(COUNT):
            os.remove(COUNT)
        return
    try:
        n = int(open(COUNT).read().strip())
    except (OSError, ValueError):
        n = 0
    if n >= MAX_BLOCKS:
        os.remove(COUNT)
        return
    open(COUNT, "w").write(str(n + 1))
    print(json.dumps({"decision": "block", "reason": REMINDER + f" (reminder {n + 1}/{MAX_BLOCKS})"}))


if __name__ == "__main__":
    try:
        sys.stdin.read()
    except Exception:
        pass
    main()
