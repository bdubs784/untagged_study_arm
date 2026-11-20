# Start the experiment agent, locked down, from Windows. It always goes through start_agent.sh inside WSL,
# which refuses to start unless every part of the lockdown is in place.
#   powershell -ExecutionPolicy Bypass -File lockdown\start_agent.ps1                 (the find_block agent)
#   powershell -ExecutionPolicy Bypass -File lockdown\start_agent.ps1 -Study search   (the search experiment's agent)
#   The old Ubuntu-24.04 disk is corrupt (Nov 17); the fresh distro is UbuntuStudy. -Distro picks another.
param([ValidateSet("find", "search")][string]$Study = "find", [string]$Distro = "UbuntuStudy")
$Script = "/mnt/c/Users/blain/music/untagged-study-setup/agent_sandbox/lockdown/start_agent.sh"
wsl.exe -d $Distro -- bash -lc "STUDY=$Study bash '$Script'"
