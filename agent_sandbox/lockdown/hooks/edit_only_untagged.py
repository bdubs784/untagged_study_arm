#!/usr/bin/env python3
"""
PreToolUse hook for the experiment agent: Edit, Write and NotebookEdit only inside untagged/ of its repo.

This keeps its work in one folder and logs every refusal; it is not the safety boundary (the sandbox and the
permission rules in agent_settings.json are). It runs outside the sandbox, so it only reads its input and prints.
"""
import json
import os
import sys


def main():
    d = json.load(sys.stdin)
    root = os.path.realpath(os.environ.get("CLAUDE_PROJECT_DIR") or d.get("cwd") or ".")
    allowed = os.path.join(root, "untagged")
    ti = d.get("tool_input") or {}
    path = ti.get("file_path") or ti.get("notebook_path") or ""
    full = os.path.realpath(path if os.path.isabs(path) else os.path.join(d.get("cwd") or root, path))
    if full == allowed or full.startswith(allowed + os.sep):
        return
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": f"Only files inside untagged/ may be edited (asked: {path})."}}))


if __name__ == "__main__":
    main()
