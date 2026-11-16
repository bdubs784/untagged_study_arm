# Challenge: find the plain block

## The job

A 5 axis robot arm sits on a table with three cameras: two on its tower, which turn with the base, and one on its hand. There are one or more plain blocks on the table. Each block is 39.7 x 39.7 mm on top and 50.8 mm tall, one solid color, with no tags or markings.

Write a function that looks at the camera photos and says where a block is in 3D, well enough that a separate grasp program could pick it up. You will not see the grasp program and you cannot grab anything. We will plug your function in and test it on the real arm.

## The function

Put it in `untagged/find_block.py`, with this signature. Other modules of yours in `untagged/` are fine; `find_block.py` is the one that gets loaded.

```python
def find_block(images, pose, world):
    """
    images: {camera_name: image as a numpy array (BGR, as cv2.imread returns)}
            camera names are "torre", "webcam" and "gripper". Any subset may be
            given, including just one camera.
    pose:   {"joints": [shoulder, elbow, wrist, rotate], "grip": float, "base": float,
             "base_offset": float,
             "slack": [shoulder, elbow, wrist, rotate, base] or None}
            exactly as saved next to each photo by the tools. slack is 5 numbers: the
            arm's measured real angle minus its commanded angle for each joint and the
            base, in degrees, the same as world.py's dq. None means not measured.
    world:  a World object from vendor/world.py, already loaded by the caller.
            Never load your own world file.

    Return None if you can't find a block, or:
    {"xyz": [x, y, z],     # center of the block's top face, table frame, mm, z = top height
     "yaw_deg": float,     # the block's turn in degrees, folded to -45..45 since it is square
     "cams": [...]}        # the cameras that actually saw the block, from the ones in images
    """
```

## Targets

- From the tower cameras: within 15 mm of the true position and within 5 degrees of the true turn.
- From the hand camera at the hover: within 5 mm.
- At most about 1 second per call on a Raspberry Pi 5.

## Tools

You get photos only through these MCP tools. Each saves photos into `data/` (a `.jpg` and a `.json` with the pose) and returns the file paths and the pose.

- **photo(cam):** one photo from one camera (`torre`, `webcam` or `gripper`), no movement.
- **look(base_angle):** the arm moves to a fixed high pose and the base turns to `base_angle` degrees, from -57 to +90, then one photo from every camera.
- **hover(x, y):** the hand moves above the table spot (x, y) (table frame, mm) at the height it would grab from, then one photo from every camera. Spots where the arm would come too low are refused; in practice that leaves spots roughly 300 to 360 mm from the base's axis.

The arm can move for 10 minutes, then has to rest for 4, and it won't move while its shoulder is too warm. If a tool refuses, it tells you why. A photo takes a few seconds.

You can ask us to move the blocks, add or remove one, or turn them. Say exactly what you want and we'll do it, then take new photos.

## The world model

`vendor/world.py` and `vendor/world.json` describe the arm and its cameras: where each camera is for a given pose, each lens model, and the table. Read `world.py` to see what it offers. You can read it but not change it.

## Limits

- Your code will run on a Raspberry Pi 5 with numpy 1.24.2 and OpenCV only. No scipy, no other packages, no trained models. Your terminal's `python3` is Python 3.11 with numpy 1.24.2 and OpenCV 5.0.0, the same versions as the Pi.
- Write only inside `untagged/`. Photos arrive in `data/`.
- Your terminal has no network. That is on purpose.
- Your code can't contain network code. Before it runs on the arm, it is refused if any `.py` file in `untagged/` contains `http`, `socket`, `VideoCapture`, `subprocess`, `__import__`, `importlib`, `exec` or `eval`, in any case and even inside a longer word (so `evaluate` counts too). Don't spend attempts on that.

## How to work

- Commit after every attempt, with a message that says what you tried.
- Keep `untagged/NOTES.md` up to date with what you tried, what happened, and why.
- If you get stuck, say exactly what you're stuck on and ask for help.
