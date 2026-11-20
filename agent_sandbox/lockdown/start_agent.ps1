# Start the experiment agent, locked down, from Windows. It always goes through start_agent.sh inside WSL,
# which refuses to start unless every part of the lockdown is in place.
#   powershell -ExecutionPolicy Bypass -File agent_sandbox\lockdown\start_agent.ps1                 (the find_block agent)
#   powershell -ExecutionPolicy Bypass -File agent_sandbox\lockdown\start_agent.ps1 -Study search   (the search experiment's agent)
#   The old Ubuntu-24.04 disk is corrupt (Nov 17); the fresh distro is UbuntuStudy. -Distro picks another.
param([ValidateSet("find", "search")][string]$Study = "find", [string]$Distro = "UbuntuStudy")
$Script = (wsl.exe -d $Distro -- wslpath -a ($PSScriptRoot.Replace('\', '/'))).Trim() + "/start_agent.sh"   # this folder, wherever the repo is
wsl.exe -d $Distro -- bash -lc "STUDY=$Study bash '$Script'"
