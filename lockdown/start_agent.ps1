# Start the experiment agent, locked down, from Windows. It always goes through start_agent.sh inside WSL,
# which refuses to start unless every part of the lockdown is in place.
#   powershell -ExecutionPolicy Bypass -File lockdown\start_agent.ps1                 (the find_block agent)
#   powershell -ExecutionPolicy Bypass -File lockdown\start_agent.ps1 -Study search   (the search experiment's agent)
param([ValidateSet("find", "search")][string]$Study = "find")
$Distro = "Ubuntu-24.04"
$Script = "/mnt/c/Users/blain/music/untagged-study-setup/lockdown/start_agent.sh"
wsl.exe -d $Distro -- bash -lc "STUDY=$Study bash '$Script'"
