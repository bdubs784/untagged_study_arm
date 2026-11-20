"""PROGRESS.md hooks. `session-start` prints it; `stop` blocks if work is newer than it."""
import json
import os
import subprocess
import sys

ROOT = os.environ.get("CLAUDE_PROJECT_DIR") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROGRESS = os.path.join(ROOT, "logs", "PROGRESS.md")


def git(*args):
    return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True, encoding="utf-8").stdout


def changed_files_newer_than(t):
    """Uncommitted/untracked files (not PROGRESS.md) modified after time t."""
    out = git("status", "--porcelain", "-z", "--untracked-files=all")
    entries = out.split("\0")
    newer, i = [], 0
    while i < len(entries):
        e = entries[i]
        i += 1
        if len(e) < 4:
            continue
        status, path = e[:2], e[3:]
        if "R" in status or "C" in status:
            i += 1  # skip rename source
        if path == "logs/PROGRESS.md":
            continue
        full = os.path.join(ROOT, path)
        # Deleted files have no mtime; the commit check catches them once committed.
        if os.path.exists(full) and os.path.getmtime(full) > t:
            newer.append(path)
    return newer


def session_start():
    if os.path.exists(PROGRESS):
        with open(PROGRESS, encoding="utf-8") as f:
            print("Current PROGRESS.md:\n\n" + f.read())
    else:
        print("PROGRESS.md is missing. Create it (Done, In progress, Next, Decisions, Open questions).")


def stop():
    data = json.load(sys.stdin)
    if data.get("stop_hook_active"):
        return
    if not os.path.exists(PROGRESS):
        reasons = ["PROGRESS.md does not exist"]
    else:
        t = os.path.getmtime(PROGRESS)
        reasons = []
        files = changed_files_newer_than(t)
        if files:
            reasons.append("files changed after PROGRESS.md: " + ", ".join(files[:10]) + (" ..." if len(files) > 10 else ""))
        head = git("log", "-1", "--format=%ct").strip()
        last_progress_commit = git("log", "-1", "--format=%ct", "--", "logs/PROGRESS.md").strip()
        if head and int(head) > max(t, int(last_progress_commit or 0)):
            reasons.append("a commit was made after PROGRESS.md was last updated")
    if reasons:
        print(json.dumps({
            "decision": "block",
            "reason": "Update PROGRESS.md before stopping (" + "; ".join(reasons) + "). Then commit if the work is finished.",
        }))


if __name__ == "__main__":
    {"session-start": session_start, "stop": stop}[sys.argv[1]]()
