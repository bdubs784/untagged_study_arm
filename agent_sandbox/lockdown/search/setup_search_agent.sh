#!/usr/bin/env bash
# One-time setup of the SEARCH experiment's agent repo in WSL (logs/search_experiment_plan.md). Read it before running.
# Needs setup_wsl.sh to have run once already (packages, the MCP venv, the token folder, Claude Code).
#   PI_PYTHON=3.11 PI_NUMPY=1.24.2 PI_OPENCV=5.0.0 PI_OPENCV_PIP=opencv-python==5.0.0.93 \
#       bash agent_sandbox/lockdown/search/setup_search_agent.sh
# Then: powershell -ExecutionPolicy Bypass -File agent_sandbox\lockdown\start_agent.ps1 -Study search
# Safe to run again: it never deletes the agent's repo.
set -euo pipefail

SETUP="$(cd "$(dirname "$(readlink -f "$0")")/../../.." && pwd)"       # the repo, wherever it is
WINSECRETS="${WINSECRETS:-/mnt/c/Users/blain/untagged_study_secrets}"
AGENT="$HOME/untagged_search_agent"
PI_PYTHON="${PI_PYTHON:?set PI_PYTHON (e.g. 3.11)}"
PI_NUMPY="${PI_NUMPY:?set PI_NUMPY (e.g. 1.24.2)}"
PI_OPENCV="${PI_OPENCV:?set PI_OPENCV (cv2.__version__ on the Pi)}"
PI_OPENCV_PIP="${PI_OPENCV_PIP:?set PI_OPENCV_PIP (the pip package that provides it)}"
UV="$(command -v uv || echo "$HOME/.local/bin/uv")"
[ -x "$UV" ] || { echo "no uv: run setup_wsl.sh first" >&2; exit 1; }
[ -x "$HOME/.untagged_mcp_venv/bin/python" ] || { echo "no MCP venv: run setup_wsl.sh first" >&2; exit 1; }

echo "== the search agent's repo"
if [ ! -d "$AGENT/.git" ]; then
  mkdir -p "$AGENT"
  cp -r "$SETUP/study2_search/agent_template/CLAUDE.md" "$SETUP/study2_search/agent_template/untagged" \
        "$SETUP/study2_search/agent_template/data" "$AGENT/"
  python3 "$SETUP/study1_find_block/agent_template/make_vendor.py" --arm "$SETUP/arm" --world "$SETUP/arm_data/world.json" \
          --calib-dir "$WINSECRETS/calib" --out "$AGENT"
  # The fixed block finder, read-only for the agent (vendor/ is edit-denied): the frozen copy the arm runs.
  mkdir -p "$AGENT/vendor/block_finder"
  cp "$SETUP/study1_find_block/agent_code/find_block.py" "$AGENT/vendor/block_finder/find_block.py"
  want=20e86b5be7b0a4acf6ef9018ca3dc67a
  have="$(md5sum "$AGENT/vendor/block_finder/find_block.py" | cut -d' ' -f1)"
  [ "$have" = "$want" ] || { echo "find_block.py md5 is $have, not the frozen $want" >&2; exit 1; }
  printf 'data/*\n!data/.gitkeep\n.venv/\n__pycache__/\n*.pyc\n' > "$AGENT/.gitignore"
  git -C "$AGENT" init -q
  git -C "$AGENT" config user.name "search agent"
  git -C "$AGENT" config user.email "agent@localhost"
  git -C "$AGENT" add -A
  git -C "$AGENT" commit -q -m "Start: brief, vendor/ (world model, block finder), empty untagged/"
  echo "made $AGENT"
else
  echo "$AGENT already exists: left as it is"
fi

echo "== its Python: $PI_PYTHON, numpy $PI_NUMPY, OpenCV $PI_OPENCV (as on the Pi)"
if [ ! -x "$AGENT/.venv/bin/python" ]; then
  "$UV" venv --python "$PI_PYTHON" "$AGENT/.venv"
fi
"$UV" pip install --python "$AGENT/.venv/bin/python" "numpy==$PI_NUMPY"
"$UV" pip install --python "$AGENT/.venv/bin/python" --no-deps "$PI_OPENCV_PIP"
USED="$("$AGENT/.venv/bin/python" -c "import sys, numpy, cv2; print(sys.version.split()[0], numpy.__version__, cv2.__version__)")"
read -r used_py used_np used_cv <<< "$USED"
case "$used_py" in "$PI_PYTHON".*) ;; *) echo "the venv Python is $used_py, not $PI_PYTHON.x" >&2; exit 1;; esac
[ "$used_np" = "$PI_NUMPY" ] || { echo "the venv numpy is $used_np, not $PI_NUMPY" >&2; exit 1; }
[ "$used_cv" = "$PI_OPENCV" ] || { echo "the venv OpenCV is $used_cv, not $PI_OPENCV" >&2; exit 1; }
echo "$USED" > "$AGENT/.venv/PI_VERSIONS"
echo "Done. On the Pi: arm.py lab --lab-motion --lab-search (a person at the arm). Then start_agent.ps1 -Study search."
