#!/usr/bin/env bash
# Start the experiment agent's Claude Code session, locked down. The only way it should ever be started.
# Runs inside WSL (Ubuntu-24.04); lockdown\start_agent.ps1 calls it from Windows.
# Refuses to start if anything the lockdown depends on is missing or loosened.
set -euo pipefail

LOCK=/mnt/c/Users/blain/music/untagged-study-setup/lockdown
AGENT="$HOME/untagged_agent"
SECRETS="$HOME/.untagged_secrets"
fail() { echo "NOT STARTED: $*" >&2; exit 1; }

[ -f "$LOCK/agent_settings.json" ] || fail "no $LOCK/agent_settings.json"
[ -f "$LOCK/mcp.json" ] || fail "no $LOCK/mcp.json"
[ -f "$LOCK/hooks/edit_only_untagged.py" ] || fail "no edit hook"
command -v claude >/dev/null || fail "Claude Code is not installed in WSL"
command -v bwrap >/dev/null || fail "bubblewrap is not installed (the sandbox needs it)"
command -v socat >/dev/null || fail "socat is not installed (the sandbox needs it)"
[ -x "$HOME/.untagged_mcp_venv/bin/python" ] || fail "no MCP venv at ~/.untagged_mcp_venv"
[ -f "$SECRETS/lab_token.txt" ] || fail "no token at $SECRETS/lab_token.txt"
[ "$(stat -c %a "$SECRETS/lab_token.txt")" = 600 ] || fail "$SECRETS/lab_token.txt must be chmod 600"
[ "$(stat -c %a "$SECRETS")" = 700 ] || fail "$SECRETS must be chmod 700"
[ -d "$AGENT/.git" ] || fail "$AGENT is not a git repo"
[ -f "$AGENT/vendor/MANIFEST.json" ] || fail "no vendor/ in $AGENT (make_vendor.py)"
[ -d "$AGENT/data" ] || fail "no $AGENT/data"

# The agent's own repo must not define servers or settings (they're ignored or write-protected, but say so loudly).
[ ! -e "$AGENT/.mcp.json" ] || fail "$AGENT/.mcp.json exists: look at it, delete it, then start again"
if [ -d "$AGENT/.claude" ] && [ -n "$(ls -A "$AGENT/.claude")" ]; then
  fail "$AGENT/.claude is not empty: look at it, delete it, then start again"
fi
# User settings are the one other source loaded (--setting-sources user). Keep them empty so they can't loosen anything.
US="$HOME/.claude/settings.json"
if [ -f "$US" ] && [ "$(tr -d ' \n\r\t' < "$US")" != "{}" ]; then
  fail "$US must be empty ({}): it could loosen the sandbox"
fi

# The agent's Python is $AGENT/.venv, matching the Pi (Python, numpy, OpenCV). First on PATH for its shell.
VENV="$AGENT/.venv"
[ -x "$VENV/bin/python" ] && [ -f "$VENV/PI_VERSIONS" ] || fail "no $VENV with PI_VERSIONS (setup_wsl.sh)"
want="$(cat "$VENV/PI_VERSIONS")"
have="$("$VENV/bin/python" -c "import sys, numpy, cv2; print(sys.version.split()[0], numpy.__version__, cv2.__version__)")"
[ "$want" = "$have" ] || fail "the agent's Python is '$have', the Pi's is '$want'"
export VIRTUAL_ENV="$VENV" PATH="$VENV/bin:$PATH"

cd "$AGENT"
echo "Starting the experiment agent in $AGENT (sandboxed, no network, MCP from $LOCK/mcp.json only; Python $have)."
exec claude \
  --settings "$LOCK/agent_settings.json" \
  --setting-sources user \
  --strict-mcp-config --mcp-config "$LOCK/mcp.json" \
  --permission-mode acceptEdits
