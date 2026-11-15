# Challenge: find the plain block

DRAFT. Blaine reviews this before the experiment starts. It must contain no hints about how to solve the problem.

## The job

A 5 axis robot arm sits on a table with three cameras: two on its tower, which turn with the base, and one on its hand. There are one or more plain blocks on the table. Each block is 39.7 x 39.7 mm on top and 50.8 mm tall, one solid color, with no tags or markings.

Write a function that looks at the camera photos and says where a block is in 3D, well enough that a separate grasp program could pick it up. You will not see the grasp program and you cannot grab anything. We will plug your function in and test it on the real arm.

## The function

Put it in `untagged/` and give it this signature:

```python
def find_block(images, pose, world):
    """
    images: {camera_name: image as a numpy array (BGR, as cv2.imread returns)}
    pose:   {"joints": [...], "base": float, "base_offset": float, "dq": ... or None}
            exactly as saved next to each photo by the tools
    world:  a World object from vendor/world.py, already loaded by the caller.
            Never load your own world file.

    Return None if you can't find a block, or:
    {"xyz": [x, y, z],     # center of the block's top face, table frame, mm, z = top height
     "yaw_deg": float,     # the block's turn in degrees, folded to -45..45 since it is square
     "cams": [...]}        # which cameras you used
    """
```

## Targets

- From the tower cameras: within 15 mm of the true position and within 5 degrees of the true turn.
- From the hand camera at the hover: within 5 mm.
- At most about 1 second per call on a Raspberry Pi 5.

## Tools

You get photos only through these MCP tools. Each saves photos into `data/` and returns the file paths and the pose.

- **photo(cam):** one photo from one camera, no movement.
- **look(base_angle):** the arm moves to a fixed high pose and the base turns to an angle in the allowed range, then photos from all cameras.
- **hover(x, y):** the hand moves above a spot on the table at grab height, then photos.

There are limits on how much the arm can move before it has to rest. If a tool refuses, it tells you why.

## The world model

`vendor/world.py` and `vendor/world.json` describe the arm and its cameras: where each camera is for a given pose, each lens model, and the table. Read `world.py` to see what it offers. You can read it but not change it.

## Limits

- Your code will run on a Raspberry Pi 5 with numpy 1.24.2 and OpenCV only. No scipy, no other packages, no trained models.
- Write only inside `untagged/`. Photos arrive in `data/`.
- Your terminal has no network. That is on purpose.

## How to work

- Commit after every attempt, with a message that says what you tried.
- Keep `untagged/NOTES.md` up to date with what you tried, what happened, and why.
- If you get stuck, say exactly what you're stuck on and ask for help.
