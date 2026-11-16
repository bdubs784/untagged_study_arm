#!/usr/bin/env bash
# One-time setup of the experiment agent's side in WSL (Ubuntu-24.04). Read it before running it.
#   bash /mnt/c/Users/blain/music/untagged-study-setup/lockdown/setup_wsl.sh
# Needs, before running: the Pi's calib_*.json copied to /mnt/c/Users/blain/untagged_study_secrets/calib/
# (see lockdown/README.md). Safe to run again: it never deletes the agent's repo.
set -euo pipefail

SETUP=/mnt/c/Users/blain/music/untagged-study-setup
WINSECRETS=/mnt/c/Users/blain/untagged_study_secrets
AGENT="$HOME/untagged_agent"

echo "== packages: the sandbox (bubblewrap, socat), Python for the MCP server and the agent"
sudo apt-get update
sudo apt-get install -y bubblewrap socat python3-venv python3-pip python3-numpy python3-opencv git curl

echo "== the MCP server's own Python (outside the agent's folder, not readable by it)"
python3 -m venv "$HOME/.untagged_mcp_venv"
"$HOME/.untagged_mcp_venv/bin/pip" install --quiet "mcp==2.3.0"

echo "== the token, in its own folder"
mkdir -p "$HOME/.untagged_secrets"
chmod 700 "$HOME/.untagged_secrets"
cp "$WINSECRETS/lab_token.txt" "$HOME/.untagged_secrets/lab_token.txt"
chmod 600 "$HOME/.untagged_secrets/lab_token.txt"

echo "== Claude Code (its own login in WSL: run  claude  once and /login)"
if ! command -v claude >/dev/null; then
  curl -fsSL https://claude.ai/install.sh | bash
fi
mkdir -p "$HOME/.claude"
[ -f "$HOME/.claude/settings.json" ] || echo '{}' > "$HOME/.claude/settings.json"

echo "== the agent's repo"
if [ ! -d "$AGENT/.git" ]; then
  mkdir -p "$AGENT"
  cp -r "$SETUP/agent_template/CLAUDE.md" "$SETUP/agent_template/untagged" "$SETUP/agent_template/data" "$AGENT/"
  python3 "$SETUP/agent_template/make_vendor.py" --arm "$SETUP/arm" --world "$SETUP/arm_data/world.json" \
          --calib-dir "$WINSECRETS/calib" --out "$AGENT"
  printf 'data/*\n!data/.gitkeep\n__pycache__/\n*.pyc\n' > "$AGENT/.gitignore"
  git -C "$AGENT" init -q
  git -C "$AGENT" config user.name "experiment agent"
  git -C "$AGENT" config user.email "agent@localhost"
  git -C "$AGENT" add -A
  git -C "$AGENT" commit -q -m "Start: brief, vendor/, empty untagged/"
  echo "made $AGENT"
else
  echo "$AGENT already exists: left as it is"
fi

echo
echo "Done. Next: run  claude  once in WSL and /login, then the sandbox test (lockdown/SANDBOX_TEST.md)."
