# MCP server

The laptop MCP server for the experiment agent: photo, then look, then hover. It forwards each call to lab mode on the Pi with the token, saves photos into the agent's data folder, and returns file paths, never image bytes. This code is never copied into the agent's repo.

## Running it (photo tool only so far)

Needs the MCP Python SDK on the laptop (`python -m pip install mcp`; written against mcp 2.3.0, which calls it `MCPServer`).

1. On the Pi, make the token once, then start lab mode (it holds the arm lock and stops by itself after `--lab-minutes`):
   ```bash
   python3 -c "import secrets; print(secrets.token_hex(32))" > ~/untagged_study_lab_token.txt && chmod 600 ~/untagged_study_lab_token.txt
   cd ~/untagged_study_arm && python3 arm.py lab --data $HOME/untagged_study_data
   ```
2. Copy the token to the laptop, outside the agent's folder, and point the server at it with `LAB_URL`, `LAB_TOKEN_FILE` and `AGENT_DATA` (the agent's `data/`). The MCP config that starts `python agent_sandbox/mcp_server/server.py` lives in the agent's managed settings (`agent_sandbox/lockdown/`), never in its repo.

`photo(cam)` returns the saved picture's path, the pose file's path and the pose (`joints`, `grip`, `base`, `base_offset`, `slack`: exactly what `find_block` gets). `test_server.py` runs it against a real lab mode server with a fake camera.
