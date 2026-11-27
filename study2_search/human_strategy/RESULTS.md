# Human-designed search strategies and results

This folder contains two separate human-designed search strategies. They are alternatives, not replacements for one another. Both should be retained so their approaches and results can be evaluated independently.

## Strategies

### `blind_corner_priority`

The first iteration uses a fixed, human-designed order of still-look base angles:

`18, 44, -26, -34, 62, 36, -10, 68, 60, 34, 16` degrees.

The order was selected using the supplied world model and reconstructed camera-visibility rules to prioritize useful new coverage while accounting for base-turn time.

It is intentionally a static schedule: the strategy receives no target coordinates before a successful look. The built-in home and initial search-pose looks still occur before this schedule.

Keep this folder unchanged so the original committed experiment remains available.

### `weighted_coverage_greedy`

The second approach uses the supplied `spots_data.py` visibility intervals, which contain the agent's learned spot-visibility dataset (`SPOTS`).

At each step, it selects the base angle with the largest remaining spot-radius weight per estimated second of turning and looking. This is a simple greedy coverage rule, distinct from the agent's interval-sweep and dynamic-programming strategy.

The accompanying `spots_data.py` file is required because `search_strategy.py` imports it.

**Information caveat:** This strategy uses the same learned spot-visibility dataset supplied with the agent code. It is appropriate only if the human-designed strategy is allowed to use that visibility information. This is a different information condition from designing a strategy using only general knowledge of the blind corner.

## Preliminary results

The following results come from two different offline evaluations. They use different visibility models and should not be compared as though they were produced by one identical experiment.

### `blind_corner_priority`: local simulator reproduction

A local reproduction of the supplied `search_sim.py` and `blind_map.py` calculations was run against 500 random spots using seed 1. All three strategies used the same generated spots and the supplied turn/look timing constants.

| Strategy | Found | Mean seconds when found | P90 seconds when found | Mean seconds for searched successes |
|---|---:|---:|---:|---:|
| Original | 81.4% | 7.49 | 14.14 | 11.76 |
| Patch (6-degree looks) | 100.0% | 14.57 | 39.84 | 21.68 |
| Human: blind-corner priority | 100.0% | 11.16 | 19.52 | 16.30 |

Against the patch, the human schedule reduced mean time among successful searches by approximately **23.4%**, while retaining a 100% found rate in this 500-spot simulation.

These results came from a local reproduction, not an independently verified run of the repository's original simulator command.

### `weighted_coverage_greedy`: offline visibility-model check

Using the agent's spot-interval model, starting at base 0°, and the timing model of 2.3 seconds per look plus 0.075 seconds per degree turned, this greedy strategy found all 624 modeled spots. Its radius-weighted mean time was approximately **10.9 seconds**.

In the same offline check:

| Strategy | Modeled spots found | Mean seconds among found spots |
|---|---:|---:|
| Original | 421 / 624 | 5.3 |
| Patch (6-degree looks) | 617 / 624 | 16.0 |
| Human: weighted coverage greedy | 624 / 624 | 10.9 |

These are **offline visibility-model results**, not results from the assignment's `report/scripts/search_sim.py`. They must not be presented as the official simulator comparison.

## Important qualifications

The original local reproduction reconstructed the simulator and visibility calculations from the supplied source text. Camera frame dimensions were initially taken from the replay-bundle JPEGs and subsequently confirmed against the supplied package-level `arm/pi/armlab/grasp.py` constants. The base-angle range was also confirmed against that file.

The agent strategy folder was supplied separately, but the full repository simulator was not available for an independently verified run of the original command when these preliminary results were produced.

The two human strategies also use different information:
- `blind_corner_priority` was developed using the reconstructed world and camera-visibility model.
- `weighted_coverage_greedy` uses the agent's supplied learned `SPOTS` visibility dataset.

Consequently, the results are useful for evaluating the two approaches, but they do not by themselves establish a controlled human-versus-agent comparison.

## Interpretation

These experiments investigate whether a person who understands the problem can construct an effective search strategy that competes with the 6° patch.

The first strategy represents a manually selected fixed search order. The second represents a greedy strategy that uses learned visibility intervals to prioritize coverage efficiently.

The information available to the human designer matters when interpreting the results. In particular, the second strategy uses the agent's learned visibility dataset, while the first was developed from the reconstructed world and visibility model.

Before reporting final results, run the official `report/scripts/search_sim.py` command with the same world, seed, and conditions for the original strategy, patch, agent strategy, and both human strategies. Report found rate and mean search time from that common evaluation, and retain the information-condition caveat when interpreting the comparison.
