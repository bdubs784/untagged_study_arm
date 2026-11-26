#!/usr/bin/env python3
"""
fig_setup.png: the arm and what its three cameras see, 2 x 2, one IEEE column (3.5 in).
(a) a frame of docs/images/arm_round.mp4 from the public arm repo (side view; an earlier video, older open-frame
block, not the study's cream block);
(b)-(d) one hover of the study 1 agent's own session (Nov 16, 12:41:18 local), all three cameras within 5 ms:
tower, webcam (a person's arm cropped off the top left), gripper over the block. This was the agent's first data
request, so three blocks were on the table (tags 123, 128, 117): the webcam crop keeps the second block in view.
The agent's photos are in untagged_study_secrets/study1_agent_repo_recovered.tar (untagged_agent/data/).

    python report/scripts/make_setup_fig.py --photos <extracted>/untagged_agent/data \
        --arm-video <robot-arm-public>/docs/images/arm_round.mp4
"""
import argparse
import os

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "figures", "fig_setup.png")
ASPECT = 4 / 3
STAMP = "20261116_124118"
CROPS = {"arm": (60, 30, 1120), "torre": (0, 0, 1280), "webcam": (560, 60, 1360),
         "gripper": (0, 0, 1152)}                                                    # (left, top, width)

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
                     "font.size": 7, "savefig.dpi": 300})


def crop(im, box):
    """box = (left, top, width) in pixels; height follows from ASPECT so all four panels match."""
    x, y, w = box
    return im.crop((x, y, x + w, y + round(w / ASPECT)))


def photo(folder, cam):
    name = next(n for n in sorted(os.listdir(folder)) if n.startswith(STAMP) and n.endswith(f"_{cam}.jpg"))
    return crop(Image.open(os.path.join(folder, name)).convert("RGB"), CROPS[cam])


def video_frame(path, i):
    cap = cv2.VideoCapture(path)
    cap.set(cv2.CAP_PROP_POS_FRAMES, i)
    ok, frame = cap.read()
    if not ok:
        raise SystemExit(f"could not read frame {i} of {path}")
    return crop(Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)), CROPS["arm"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--photos", required=True, help="the study 1 agent's data/ folder")
    ap.add_argument("--arm-video", required=True, help="docs/images/arm_round.mp4 from the public arm repo")
    ap.add_argument("--frame", type=int, default=0, help="frame of the arm video")
    a = ap.parse_args()

    panels = [("(a) the arm", video_frame(a.arm_video, a.frame)),
              ("(b) tower camera", photo(a.photos, "torre")),
              ("(c) webcam", photo(a.photos, "webcam")),
              ("(d) gripper camera", photo(a.photos, "gripper"))]
    fig, axs = plt.subplots(2, 2, figsize=(3.5, 3.5 / ASPECT + 0.22))
    fig.subplots_adjust(left=0, right=1, bottom=0, top=1, wspace=0.03, hspace=0.12)
    for ax, (label, im) in zip(axs.flat, panels):
        ax.imshow(im)
        ax.set_title(label, fontsize=7, pad=1.5)
        ax.axis("off")
    tmp = OUT + ".tmp.png"
    fig.savefig(tmp, bbox_inches="tight", pad_inches=0.01, facecolor="white")
    os.replace(tmp, OUT)
    print("wrote", os.path.normpath(OUT))


if __name__ == "__main__":
    main()
