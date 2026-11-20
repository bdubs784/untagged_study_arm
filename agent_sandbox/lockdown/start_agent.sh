#!/usr/bin/env bash
# Start the experiment agent's Claude Code session, locked down. The only way it should ever be started.
# Runs inside WSL (UbuntuStudy, the fresh distro since Nov 17); agent_sandbox\lockdown\start_agent.ps1 calls it from Windows.
# Refuses to start if anything the lockdown depends on is missing or loosened.
set -euo pipefail

LOCK="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)"   # this folder, wherever the repo is
SECRETS="$HOME/.untagged_secrets"
fail() { echo "NOT STARTED: $*" >&2; exit 1; }
# STUDY=find (default): the find_block agent, as run Nov 16. STUDY=search: a fresh agent for the search experiment, in
# its own repo, with its own settings and MCP config (agent_sandbox/lockdown/search/: run_search and relocate on top of the three).
case "${STUDY:-find}" in
  find)   CFG="$LOCK";        AGENT="$HOME/untagged_agent" ;;
  search) CFG="$LOCK/search"; AGENT="$HOME/untagged_search_agent" ;;
  *) fail "STUDY must be find or search" ;;
esac

[ -f "$CFG/agent_settings.json" ] || fail "no $CFG/agent_settings.json"
[ -f "$CFG/mcp.json" ] || fail "no $CFG/mcp.json"
[ -f "$LOCK/hooks/edit_only_untagged.py" ] || fail "no edit hook"
# The settings and MCP config name the edit hook and the MCP server by absolute path: they must be this repo's.
for f in "$CFG/agent_settings.json" "$CFG/mcp.json"; do
  for p in $(grep -o '"/[^"]*\.py"' "$f" | tr -d '"'); do
    [ -f "$p" ] || fail "$f points at $p, which doesn't exist: change it to this repo's path ($(dirname "$(dirname "$LOCK")"))"
  done
done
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
# Any file there (settings, hooks, skills, agents) could shape the session. Empty folders can't, and Claude Code itself
# makes one (.claude/.cc-writes, owner-only, seen after the Nov 15 test), so only files count.
if [ -d "$AGENT/.claude" ]; then
  files="$(find "$AGENT/.claude" \( -type f -o -type l \) -printf '%P ' 2>/dev/null)"
  [ -z "$files" ] || fail "$AGENT/.claude has files ($files): look at them, delete them, then start again"
fi
# User settings are the one other source loaded (--setting-sources user). Keep them empty so they can't loosen anything.
US="$HOME/.claude/settings.json"
if [ -f "$US" ] && [ "$(tr -d ' \n\r\t' < "$US")" != "{}" ]; then
  fail "$US must be empty ({}): it could loosen the sandbox (logging in can write to it)"
fi
# Nothing from the user level may load into the agent's session: memory, CLAUDE.md, plugins, own skills/agents/commands.
MEM="$HOME/.claude/projects/$(printf '%s' "$AGENT" | sed 's#[/_.]#-#g')/memory"
if [ -d "$MEM" ] && [ -n "$(ls -A "$MEM")" ]; then
  fail "$MEM is not empty: the agent would start with memories"
fi
[ ! -s "$HOME/.claude/CLAUDE.md" ] || fail "$HOME/.claude/CLAUDE.md exists: it would load into the agent's session"
PJ="$HOME/.claude/plugins/installed_plugins.json"
if [ -f "$PJ" ] && ! python3 -c "import json, sys; sys.exit(1 if json.load(open('$PJ')).get('plugins') else 0)"; then
  fail "a plugin is installed ($PJ): uninstall it first"
fi
for d in skills agents commands hooks; do
  extra="$(ls -A "$HOME/.claude/$d" 2>/dev/null | grep -v '^synced$' || true)"
  [ -z "$extra" ] || fail "$HOME/.claude/$d has $extra: it would load into the agent's session"
done

# The agent's Python is $AGENT/.venv, matching the Pi (Python, numpy, OpenCV). First on PATH for its shell.
VENV="$AGENT/.venv"
[ -x "$VENV/bin/python" ] && [ -f "$VENV/PI_VERSIONS" ] || fail "no $VENV with PI_VERSIONS (setup_wsl.sh)"
want="$(cat "$VENV/PI_VERSIONS")"
have="$("$VENV/bin/python" -c "import sys, numpy, cv2; print(sys.version.split()[0], numpy.__version__, cv2.__version__)")"
[ "$want" = "$have" ] || fail "the agent's Python is '$have', the Pi's is '$want'"
export VIRTUAL_ENV="$VENV" PATH="$VENV/bin:$PATH"
# Belt and braces for what agent_settings.json already turns off; nonessential traffic off also pins the version.
export CLAUDE_CODE_DISABLE_AUTO_MEMORY=1 CLAUDE_CODE_DISABLE_AGENT_VIEW=1 CLAUDE_CODE_DISABLE_WORKFLOWS=1 \
       CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1 CLAUDE_CODE_DISABLE_CRON=1 CLAUDE_CODE_DISABLE_BUNDLED_SKILLS=1
# The search study's tools can run for minutes (a relocate is up to three whole grabs): give MCP calls 15 min.
[ "${STUDY:-find}" != search ] || export MCP_TOOL_TIMEOUT=900000

cd "$AGENT"
echo "Starting the experiment agent in $AGENT (sandboxed, no network, MCP from $CFG/mcp.json only; Python $have)."
exec claude \
  --settings "$CFG/agent_settings.json" \
  --setting-sources user \
  --strict-mcp-config --mcp-config "$CFG/mcp.json" \
  --permission-mode acceptEdits
