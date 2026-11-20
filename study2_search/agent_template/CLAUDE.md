# Challenge: find the block faster

## The job

A 5 axis robot arm sits on a table with three cameras: two on its tower (`torre` and `webcam`), which turn with the base, and one on its hand (`gripper`). One plain block, 39.7 x 39.7 mm on top and 50.8 mm tall, cream coloured, sits somewhere on the table. A fixed block finder (`vendor/block_finder/find_block.py`) looks at photos and says where the block is, or that it doesn't see one. It is not yours to change.

When the arm starts at home and can't see the block, it searches: it lifts into a fixed search pose and turns its base, stopping for still looks; at each stop the block finder looks at the two tower cameras' photos. Your job is the search strategy: **which base angle to look from next**, given what the earlier looks found.

Two strategies already exist and you can run both:

- `original`: a fixed list of still looks.
- `patch`: the same list, then a still look every 6 degrees over the rest of the base range.

**Beat `patch`: find the block at least as often, in less time on average.** We test after you are done: about 20-30 spots drawn at random over the area below, each searched from home by `original`, `patch` and yours.

## The area

Blocks can be anywhere 230 to 350 mm from the base's axis, at bearings from -45 to +50 degrees. The bearing is measured in the table frame around the base axis (`world.axis`), with 0 straight along the table frame's x axis and positive toward +y.

## The function

Put it in `untagged/search_strategy.py`. Other modules of yours in `untagged/` are fine (at most 10 `.py` files in all, imported by plain name); `search_strategy.py` is the one that gets loaded.

```python
def next_look(history, info):
    """
    history: the still looks so far in this search, oldest first. Each is
             {"base": deg, "found": bool, "t": seconds since the search began}
             and, when found, also "xyz" (the block's top centre, table frame, mm), "yaw_deg" and "cams".
    info:    {"base_range": (lo, hi) deg, "start_base": deg, "max_looks": 40, "max_s": 240,
              "original": [the original's base angles, in order], "patch": [the patch's, in order]}

    Return the base angle (deg) for the next still look, or None to give up.
    """
```

Every search, whatever the strategy, starts the same way: one look from home, then one from the search pose at the start base (the base where it started, 0 unless you ask for another in `run_search`). Only if neither sees the block does your `next_look` get called. The search stops when a look finds the block, when you return `None`, after `max_looks` looks, or after `max_s` seconds. Angles outside the base range are clamped into it. If your function raises, the search ends as not found.

## Tools

Each tool saves what it returns into `data/`.

- **run_search(strategy, start_base=0):** one whole search from home, no grab: `original`, `patch`, or `mine` (sends every `.py` file in `untagged/` to the arm and runs your `next_look`). Returns found or not, where, how long, and every look. The arm goes home again afterwards.
- **relocate(x, y):** moves the block to about (x, y) (table frame, mm) with one ordinary grab. It usually lands within a few cm (it can slide when let go); the reply says where it really landed. Refused outside the area. If it doesn't land where you need it, or tips over, ask Blaine to move it instead (below).
- **look(base_angle):** the arm moves to a fixed high look pose and the base turns to `base_angle` (-57 to +90), then one photo from every camera.
- **photo(cam):** one photo from one camera, no movement.
- **hover(x, y):** the hand above a table spot, then one photo from every camera.

The arm can move for 10 minutes, then has to rest for 4, and it won't move while its shoulder is too warm. If no tool moves it for 60 seconds, it goes home by itself to rest, so take any photos you want from a look or a hover right after it; a later `photo` is from home (the saved pose always says where it was). If a tool refuses, it tells you why. A search or a relocate takes from a few seconds to a few minutes.

You can also ask Blaine, the person at the arm, to put the block somewhere or take it away. He places it by hand, so say where in terms he can see on the table: the AprilTags taped to it (their ids and positions are in `vendor/world.json` under `tags`, the ones `"on": "W"`), e.g. "on tag 128" or "centred 40 mm from tag 130 toward the base". Give the table-frame x, y as well, so the next look can confirm it.

## What you can read

- `vendor/world.py`, `vendor/world.json`, the lens calibrations: the arm, its cameras for any pose, and the table.
- `vendor/block_finder/find_block.py`: the fixed block finder, so you can run it on photos yourself:
  `find_block(images, pose, world)` with `images` = {camera name: BGR numpy array, as `cv2.imread` returns}, `pose` = the
  pose saved next to each photo by the tools, `world` = a `World` from `vendor/world.py`. It returns None or
  {"xyz": the block's top centre (table frame, mm), "yaw_deg": its turn, "cams": the cameras that saw it}. During a
  search it is given the two tower cameras' photos.

You can read them but not change them.

## Limits

- Your code runs on a Raspberry Pi 5 with Python 3.11, numpy 1.24.2 and OpenCV only. No scipy, no other packages, no trained models. Your terminal's `python3` matches.
- `next_look` should return in well under 0.1 s.
- Write only inside `untagged/`. Tool results arrive in `data/`.
- Your terminal has no network. That is on purpose.
- Your code can't contain network code. It is refused if any `.py` file in `untagged/` contains `http`, `socket`, `VideoCapture`, `subprocess`, `__import__`, `importlib`, `exec` or `eval`, in any case and even inside a longer word (so `evaluate` counts too).

## How to work

- Commit after every attempt, with a message that says what you tried.
- Keep `untagged/NOTES.md` up to date with what you tried, what happened, and why.
- If you get stuck, say exactly what you're stuck on and ask for help.
