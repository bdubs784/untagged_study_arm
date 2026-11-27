# Human-designed search strategy results

## Strategy

`blind_corner_priority/search_strategy.py` uses a fixed, human-designed order of still-look base angles:

`18, 44, -26, -34, 62, 36, -10, 68, 60, 34, 16` degrees.

The order was selected using the supplied world model and the visibility rule to prioritize useful new coverage while accounting for base-turn time. It is intentionally a static schedule: the strategy receives no target coordinates before a successful look. The built-in home and initial search-pose looks still occur before this schedule.

## Preliminary simulator results

A local reproduction of the supplied `search_sim.py` and `blind_map.py` calculations was run against 500 random spots using seed 1. All three strategies used the same generated spots and the supplied turn/look timing constants.

| Strategy | Found | Mean seconds when found | P90 seconds when found | Mean seconds for searched successes |
|---|---:|---:|---:|---:|
| Original | 81.4% | 7.49 | 14.14 | 11.76 |
| Patch (6-degree looks) | 100.0% | 14.57 | 39.84 | 21.68 |
| Human: blind-corner priority | 100.0% | 11.16 | 19.52 | 16.30 |

Against the patch, the human schedule reduced mean time among successful searches by approximately **23.4%**, while retaining a 100% found rate in this 500-spot simulation. This is a result from the local reproduction, not yet an independently verified run of the repository's original command.

## Important qualification

The simulator and visibility code were reconstructed from the supplied source text. The camera frame dimensions were taken from the replay-bundle JPEGs. The repository's separate `arm/pi/armlab/grasp.py` file was not supplied, so its `CAM_SIZE_PX` and `BASE_RANGE` constants could not be checked against the values used in the original checkout. The supplied `grasp.py` is the modes module, which imports that separate module as `_g`.

The `study2_search/agent_code/` strategy folder was also not included in the supplied files. Therefore, the agent comparison required by the issue has not been run, and no claim is made here that this human strategy beats the agent. The numbers above should be treated as preliminary until both missing repository components are checked and the original `search_sim.py` command is run.

## Interpretation

This is an intentionally favorable human-information condition: the sequence was designed with knowledge of the visibility map and the difficult coverage regions. That is not equivalent information to an agent that was not told where the blind corner was. The result addresses whether a person with that prior knowledge can construct an effective opponent to the patch; it does not establish equal-information human-versus-agent performance.
