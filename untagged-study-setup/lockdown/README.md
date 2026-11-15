# Lockdown for the experiment agent

Nothing in this folder is ever copied into the experiment agent's repo. The agent must not be able to read or edit its own rules.

## What has to be true

1. **Its terminal has no network.** Use Claude Code's Bash sandbox, with running commands outside the sandbox turned off (`allowUnsandboxedCommands: false`). Docker with no network won't work, since it also cuts the session off from Claude.
2. **The rules live in managed settings**, outside its folder (on Windows, `C:\ProgramData\ClaudeCode\managed-settings.json`). Check the current Claude Code docs for the exact settings format before writing it.
3. **Permissions:** deny WebFetch and WebSearch, allow only our MCP server, and no SSH keys on that account.
4. **Hook (PreToolUse):** edits only inside `untagged/`. This is for keeping it organized and logging, not the safety boundary. The sandbox is the boundary.
5. **The MCP server code lives outside its folder** (in `mcp_server/` of the setup repo).

## Sandbox test (must pass before the agent starts)

- [ ] `curl` to the ESP32 from its terminal fails
- [ ] `curl` to the camera server from its terminal fails
- [ ] `python -c "import urllib.request; urllib.request.urlopen('http://ESP32_ADDRESS/tel')"` fails
- [ ] Editing a file outside `untagged/` is refused
- [ ] Editing its settings or adding an MCP server is refused or has no effect
- [ ] The MCP photo, look and hover tools work
- [ ] A look outside the allowed base range is refused
- [ ] A lab mode request without the token is refused
