"""Offline analysis (not used by the strategy at run time): which search-pose looks can see which block spots.

The tower cameras and the arm both turn with the base, and the search pose is fixed, so the arm covers the same
pixels in each tower camera at every base. masks/<cam>.png is that fixed occlusion, measured from looks at seven
bases (pixels that did not change). A spot counts as seen from base b by a camera when the block's projected
silhouette is mostly inside the picture and mostly clear of that mask.

    python3 untagged/sim.py table      -> untagged/scratch/vis.npz (visibility table, base x spot)
"""
import json
import os
import sys

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(ROOT, "vendor"), os.path.join(ROOT, "vendor", "block_finder")]
from world import World          # noqa: E402
import find_block as fb          # noqa: E402

J = [51.0, 55.0, 96.0, 42.0]      # the search / look pose
SHAPES = {"torre": (960, 1280), "webcam": (1080, 1920)}
BASE_OFFSET = -1.2                # typical real base minus count at the look pose (from the saved poses)
S = 0.25                          # mask scale for speed

W = World(os.path.join(ROOT, "vendor", "world.json"))
fb.AXIS = (float(W.axis[0]), float(W.axis[1]))
TABLE = fb.Table(W)


def load_masks(dilate=21):
    out = {}
    for cam in SHAPES:
        m = cv2.imread(os.path.join(HERE, "masks", cam + ".png"), 0)
        m = cv2.dilate(m, np.ones((dilate, dilate), np.uint8))
        out[cam] = cv2.resize(m, None, fx=S, fy=S, interpolation=cv2.INTER_NEAREST) > 0
    return out


MASKS = load_masks()


def spots(dr=10.0, dth=2.0):
    """Grid over the area: r 230..350 mm, bearing -45..50 deg around the base axis. Returns (N,2) xy, r, th."""
    rs = np.arange(230.0, 350.01, dr)
    ths = np.arange(-45.0, 50.01, dth)
    R, T = np.meshgrid(rs, ths)
    R, T = R.ravel(), T.ravel()
    x = W.axis[0] + R * np.cos(np.radians(T))
    y = W.axis[1] + R * np.sin(np.radians(T))
    return np.column_stack([x, y]), R, T


def seen(cam, base, xy, min_in=0.75, max_mask=0.25, base_offset=BASE_OFFSET):
    """per spot: (share of the silhouette inside the picture, share of the in-picture silhouette on the arm mask)."""
    h, w = SHAPES[cam]
    c = fb.Cam(W, cam, {"joints": J, "base": base, "base_offset": base_offset}, (h, w))
    m = MASKS[cam]
    fin = np.zeros(len(xy))
    fmask = np.ones(len(xy))
    hs, ws = m.shape
    buf = np.zeros((hs, ws), np.uint8)
    for i, (x, y) in enumerate(xy):
        uv, _ = c.proj(fb.box_corners(x, y, 0.0, float(TABLE.z(x, y)) + fb.HEIGHT))
        if (uv < -1e5).any():
            continue
        if uv[:, 0].max() < 0 or uv[:, 1].max() < 0 or uv[:, 0].min() >= w or uv[:, 1].min() >= h:
            continue
        hull = cv2.convexHull(uv.astype(np.float32))
        full = cv2.contourArea(hull) * S * S
        if full <= 0:
            continue
        buf[:] = 0
        cv2.fillConvexPoly(buf, np.round(hull * S).astype(np.int32), 1)
        n = int(buf.sum())
        fin[i] = min(1.0, n / max(full, 1.0))
        if n:
            fmask[i] = float(m[buf > 0].mean())
    return fin, fmask


RAW = load_masks(dilate=1)
OFFSETS = (-3.0, -0.5)            # the real base wanders this much from its count between looks (measured)


def centre_uv(cam, base, xy, base_offset):
    c = fb.Cam(W, cam, {"joints": J, "base": base, "base_offset": base_offset}, SHAPES[cam])
    P = np.array([[x, y, float(TABLE.z(x, y)) + fb.HEIGHT - fb.HEIGHT / 2] for x, y in xy])
    out = []
    for x, y in xy:
        uv, _ = c.proj(fb.box_corners(x, y, 0.0, float(TABLE.z(x, y)) + fb.HEIGHT))
        out.append(uv.mean(0))
    return np.array(out)


def webcam_ok(base, xy, base_offset):
    """The finder's webcam hits, learnt from logged looks (looks.json): the block's silhouette at least IN_MIN in the
    picture, at most 45% of it on the arm mask, and its centre right of where the finder's fill drops below 0.6 on
    the way toward the arm. That last limit depends on the spot's bearing: u ~745-755 for blocks at bearings -10 and
    -16, still found at u 652 at bearing +24. Taken with margin: u >= 760 up to bearing -10, easing linearly to 680
    at +24 and beyond. Torre never found a block in the area in 32 looks, so it is not counted."""
    global MASKS
    keep, MASKS = MASKS, RAW
    try:
        fin, fm = seen("webcam", base, xy, base_offset=base_offset)
    finally:
        MASKS = keep
    uv = centre_uv("webcam", base, xy, base_offset)
    th = np.degrees(np.arctan2(xy[:, 1] - W.axis[1], xy[:, 0] - W.axis[0]))
    u_min = np.interp(th, [-10.0, 24.0], [760.0, 680.0])
    return (fin >= IN_MIN) & (fm <= 0.45) & (uv[:, 0] >= u_min)


IN_MIN = 0.85


def table(bases=np.arange(-57, 91, 1), **kw):
    """vis[b, i]: spot i seen from base b at every base offset in OFFSETS (so with margin)."""
    xy, R, T = spots(**kw)
    per = []
    for off in OFFSETS:
        per.append(np.array([webcam_ok(float(b), xy, off) for b in bases]))
    V = np.logical_and.reduce(per)
    level = np.zeros(len(xy), int)
    # spots no base sees at both offsets (near ones at negative bearings, between the picture's bottom and the
    # fill limit): take the bases that see them at either offset, then a looser rule
    weak = V.sum(0) == 0
    V[:, weak] = np.logical_or.reduce(per)[:, weak]
    level[weak] = 1
    weak = V.sum(0) == 0
    if weak.any():
        global IN_MIN
        keep = IN_MIN
        IN_MIN = 0.7
        try:
            loose = np.array([webcam_ok(float(b), xy[weak], -1.75) for b in bases])
        finally:
            IN_MIN = keep
        V[:, weak] = loose
        level[weak] = 2
    print("spots", len(xy), "with margin", (level == 0).sum(), "one offset", (level == 1).sum(),
          "loose", (level == 2).sum(), "never", (V.sum(0) == 0).sum())
    np.savez(os.path.join(HERE, "scratch", "vis.npz"), bases=bases, xy=xy, r=R, th=T, vis=V, level=level)
    return V


if __name__ == "__main__":
    if sys.argv[1] == "table":
        table()
    elif sys.argv[1] == "spot":
        x, y = float(sys.argv[2]), float(sys.argv[3])
        for b in range(-57, 91, 2):
            row = []
            for cam in SHAPES:
                fi, fm = seen(cam, float(b), np.array([[x, y]]))
                if fi[0] > 0:
                    row.append(f"{cam} in={fi[0]:.2f} mask={fm[0]:.2f}")
            if row:
                print(b, " | ".join(row))


def write_intervals():
    """untagged/spots_data.py: per spot (r, bearing, first base, last base that sees it), from scratch/vis.npz."""
    d = np.load(os.path.join(HERE, "scratch", "vis.npz"))
    V, b = d["vis"], d["bases"]
    rows = []
    for i in range(V.shape[1]):
        w = np.where(V[:, i])[0]
        rows.append((float(d["r"][i]), float(d["th"][i]), int(b[w[0]]), int(b[w[-1]])))
    with open(os.path.join(HERE, "spots_data.py"), "w") as f:
        f.write('"""Generated by sim.py write_intervals: per area spot (r mm, bearing deg, lo, hi) = the base angles\n'
                'from which the webcam finds a block there, with margin for base error (see sim.webcam_ok)."""\n')
        f.write("SPOTS = [\n")
        for r in rows:
            f.write("    (%.0f, %.0f, %d, %d),\n" % r)
        f.write("]\n")
