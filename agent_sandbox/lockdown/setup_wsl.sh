#!/usr/bin/env bash
# One-time setup of the experiment agent's side in WSL (the UbuntuStudy distro). Read it before running it.
#   PI_PYTHON=3.11 PI_NUMPY=1.24.2 PI_OPENCV=5.0.0 PI_OPENCV_PIP=opencv-python==5.0.0.93 bash agent_sandbox/lockdown/setup_wsl.sh
#   (use the Pi's real numbers)
# Needs, before running: the Pi's calib_*.json copied to /mnt/c/Users/blain/untagged_study_secrets/calib/
# (see agent_sandbox/lockdown/README.md). Safe to run again: it never deletes the agent's repo.
set -euo pipefail

SETUP="$(cd "$(dirname "$(readlink -f "$0")")/../.." && pwd)"          # the repo, wherever it is
WINSECRETS="${WINSECRETS:-/mnt/c/Users/blain/untagged_study_secrets}"   # where calib/ and the token are
AGENT="$HOME/untagged_agent"

# The agent's Python must match the Pi's. Set these from the Pi first:
#   python3 -c "import sys, numpy, cv2; print(sys.version.split()[0], numpy.__version__, cv2.__version__)"
#   python3 -m pip list 2>/dev/null | grep -i -E "opencv|numpy"      (the package that provides that cv2, and its build)
PI_PYTHON="${PI_PYTHON:?set PI_PYTHON to the Pi Python minor version, e.g. 3.11 - uv has no 3.11.2 build, any 3.11.x will do}"
case "$PI_PYTHON" in *.*.*) echo "PI_PYTHON is $PI_PYTHON: give just the minor version, e.g. 3.11" >&2; exit 1;; esac
PI_NUMPY="${PI_NUMPY:?set PI_NUMPY to the Pi numpy version, e.g. 1.24.2}"
PI_OPENCV="${PI_OPENCV:?set PI_OPENCV to the Pi OpenCV version (cv2.__version__), e.g. 5.0.0}"
PI_OPENCV_PIP="${PI_OPENCV_PIP:?set PI_OPENCV_PIP to the Pi pip package that provides it, e.g. opencv-python==5.0.0.93}"

echo "== packages: the sandbox (bubblewrap, socat), Python for the MCP server, git"
sudo apt-get update
sudo apt-get install -y bubblewrap socat python3-venv python3-pip git curl libgl1 libglib2.0-0

echo "== uv, and the newest Python $PI_PYTHON.x uv has, for the agent"
if ! command -v uv >/dev/null && [ ! -x "$HOME/.local/bin/uv" ]; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
UV="$(command -v uv || echo "$HOME/.local/bin/uv")"
"$UV" python install "$PI_PYTHON"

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
  cp -r "$SETUP/study1_find_block/agent_template/CLAUDE.md" "$SETUP/study1_find_block/agent_template/untagged" "$SETUP/study1_find_block/agent_template/data" "$AGENT/"
  python3 "$SETUP/study1_find_block/agent_template/make_vendor.py" --arm "$SETUP/arm" --world "$SETUP/arm_data/world.json" \
          --calib-dir "$WINSECRETS/calib" --out "$AGENT"
  printf 'data/*\n!data/.gitkeep\n.venv/\n__pycache__/\n*.pyc\n' > "$AGENT/.gitignore"
  git -C "$AGENT" init -q
  git -C "$AGENT" config user.name "experiment agent"
  git -C "$AGENT" config user.email "agent@localhost"
  git -C "$AGENT" add -A
  git -C "$AGENT" commit -q -m "Start: brief, vendor/, empty untagged/"
  echo "made $AGENT"
else
  echo "$AGENT already exists: left as it is"
fi

echo "== the agent's Python: $PI_PYTHON, numpy $PI_NUMPY, OpenCV $PI_OPENCV (as on the Pi), in $AGENT/.venv"
if [ ! -x "$AGENT/.venv/bin/python" ]; then
  "$UV" venv --python "$PI_PYTHON" "$AGENT/.venv"
fi
# As on the Pi: numpy first, then OpenCV without its dependencies (the Pi kept numpy 1.24.2, so it went in --no-deps)
"$UV" pip install --python "$AGENT/.venv/bin/python" "numpy==$PI_NUMPY"
"$UV" pip install --python "$AGENT/.venv/bin/python" --no-deps "$PI_OPENCV_PIP"
USED="$("$AGENT/.venv/bin/python" -c "import sys, numpy, cv2; print(sys.version.split()[0], numpy.__version__, cv2.__version__)")"
read -r used_py used_np used_cv <<< "$USED"
case "$used_py" in "$PI_PYTHON".*) ;; *) echo "the venv Python is $used_py, not $PI_PYTHON.x" >&2; exit 1;; esac
[ "$used_np" = "$PI_NUMPY" ] || { echo "the venv numpy is $used_np, not $PI_NUMPY" >&2; exit 1; }
[ "$used_cv" = "$PI_OPENCV" ] || { echo "the venv OpenCV is $used_cv, not $PI_OPENCV" >&2; exit 1; }
echo "$USED" > "$AGENT/.venv/PI_VERSIONS"           # start_agent.sh refuses to start if the venv ever changes from this
echo "AGENT PYTHON: Python $used_py, numpy $used_np, OpenCV $used_cv ($PI_OPENCV_PIP)   <- paste this to Claude for PROGRESS.md"

echo
echo "Done. Next: run  claude  once in WSL and /login, then the sandbox test (agent_sandbox/lockdown/SANDBOX_TEST.md)."
