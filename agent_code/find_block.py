"""Find a plain cream block (39.7 x 39.7 top, 50.8 tall) on the table from one or more camera photos.

How it works (see NOTES.md for why):
  1. cream map: per pixel, how much it looks like the block's cream colour, judged against the image's own white
     (Lab b* above the brightest pixels' b*, little a*, bright enough).
  2. coarse search: a grid of block positions on the table plane; each scores the mean cream over points inside the
     block's volume (an inner cylinder, so yaw does not matter). Local maxima are candidates.
  3. fit: per candidate, (x, y, yaw) is fitted so the projected box silhouette covers cream and nothing else.
  4. the cameras' fits are merged by position; the best supported block is returned.
"""
import time

import numpy as np
import cv2

TOP = 39.7
HEIGHT = 50.8
HALF = TOP / 2.0

# where blocks can be: the table around the arm (table mm)
X_RANGE = (-200.0, 680.0)
Y_RANGE = (-650.0, 650.0)
TABLE_MARGIN = 80.0               # mm around the table tags
R_MIN = 110.0                     # closer than this to the base axis is the tower itself


_DETECTOR = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11),
                                    cv2.aruco.DetectorParameters())


def detect_tags(gray, rects=None):
    """Tags in the picture, or only inside rects [(u0, v0, u1, v1)] (full-size pixels): ([4x2 corners], [ids]).
    Searching only around the candidates is most of the time saved: a whole tower picture holds 50+ tags and
    takes 150-200 ms on one core."""
    h, w = gray.shape[:2]
    if rects is None:
        rects = [(0, 0, w, h)]
    seen = {}
    for u0, v0, u1, v1 in rects:
        u0, v0 = max(0, int(u0)), max(0, int(v0))
        u1, v1 = min(w, int(u1)), min(h, int(v1))
        if u1 - u0 < 20 or v1 - v0 < 20:
            continue
        cs, ids, _ = _DETECTOR.detectMarkers(gray[v0:v1, u0:u1])
        if ids is None:
            continue
        for c, i in zip(cs, ids.ravel()):
            i = int(i)
            if i not in seen:
                seen[i] = c.reshape(4, 2) + [u0, v0]
    return list(seen.values()), list(seen.keys())


def _merge_rects(rects):
    """Union overlapping rectangles so no tag is searched twice."""
    rects = [list(r) for r in rects]
    changed = True
    while changed:
        changed = False
        out = []
        for r in rects:
            for o in out:
                if r[0] < o[2] and o[0] < r[2] and r[1] < o[3] and o[1] < r[3]:
                    o[:] = [min(r[0], o[0]), min(r[1], o[1]), max(r[2], o[2]), max(r[3], o[3])]
                    changed = True
                    break
            else:
                out.append(r)
        rects = out
    return rects


def _pose(pose):
    if isinstance(pose, dict) and "joints" not in pose and "pose" in pose:
        pose = pose["pose"]
    return pose


# ------------------------------------------------------------------------------------------------ geometry
class Cam:
    def __init__(self, world, cam, pose, shape):
        kw = {"base_offset": float(pose.get("base_offset") or 0.0)}
        if pose.get("slack") is not None:
            kw["dq"] = [float(v) for v in pose["slack"]]
        self.R, self.t = world.camera_pose(cam, pose["joints"], pose["base"], **kw)
        c = world.cams[cam]
        self.K = np.array(c["K"], float)
        self.dist = np.array(c["dist"], float)
        self.h, self.w = shape[:2]
        self.name = cam
        self.center = -self.R.T @ self.t           # camera position, table frame

    def scaled(self, s):
        """This camera for the picture resized by s (cv2.INTER_AREA: pixel centres map as u' = s (u + 0.5) - 0.5)."""
        c = Cam.__new__(Cam)
        c.__dict__.update(self.__dict__)
        K = self.K.copy()
        K[0, 0] *= s
        K[1, 1] *= s
        K[0, 2] = s * (K[0, 2] + 0.5) - 0.5
        K[1, 2] = s * (K[1, 2] + 0.5) - 0.5
        c.K = K
        c.h, c.w = int(round(self.h * s)), int(round(self.w * s))
        return c

    def refine_from_tags(self, world, gray, rects=None, prior_deg=3.0, prior_mm=15.0):
        """Correct this camera's pose with the table tags it sees (their table positions are in the world file).
        A damped fit of a small turn and shift of the camera, pulled toward the model pose by a prior so a single
        tag cannot drag it far. Sets self.tag_rms (px, after) and self.n_tags; leaves the pose alone if unsure."""
        self.n_tags, self.tag_rms, self.tag_rms0 = 0, None, None
        corners, ids = detect_tags(gray, rects)
        if not ids:
            return
        X, U = [], []
        for c, i in zip(corners, ids):
            g = world.tags.get(int(i))
            if g is None or g["part"] != 0:
                continue
            h = g["size"] / 2.0
            local = np.array([[-h, h, 0.0], [h, h, 0.0], [h, -h, 0.0], [-h, -h, 0.0]])
            X.append(local @ g["R"].T + g["t"])
            U.append(c.reshape(4, 2))
        if not X:
            return
        X = np.vstack(X)
        U = np.vstack(U).astype(float)
        R0, t0 = self.R.copy(), self.t.copy()
        sr, st = np.radians(prior_deg), prior_mm

        def pose_of(d):
            Rd = cv2.Rodrigues(np.asarray(d[:3], float).reshape(3, 1))[0]
            return Rd @ R0, Rd @ t0 + d[3:]

        def res(d):
            self.R, self.t = pose_of(d)
            uv, _ = self.proj(X)
            r = (uv - U).ravel()
            r = np.where(np.abs(r) > 1e5, 0.0, r)
            return np.concatenate([r, d[:3] / sr * 2.0, d[3:] / st * 2.0])

        d = np.zeros(6)
        r = res(d)
        n = len(U)
        self.tag_rms0 = float(np.sqrt(np.mean(r[:2 * n] ** 2) * 2))
        f_scale = 4.0
        lam = 1e-2
        steps = np.array([1e-4] * 3 + [1e-2] * 3)

        def cost(r):
            rr = r[:2 * n]
            return float(np.sum(2 * f_scale ** 2 * (np.sqrt(1 + (rr / f_scale) ** 2) - 1)) + np.sum(r[2 * n:] ** 2))
        c = cost(r)
        for _ in range(25):
            J = np.column_stack([(res(d + e) - r) / e.max() for e in np.diag(steps)])
            w = np.ones(len(r))
            w[:2 * n] = 1.0 / np.sqrt(np.sqrt(1 + (r[:2 * n] / f_scale) ** 2))
            Jw, rw = J * w[:, None], r * w
            A = Jw.T @ Jw
            step = np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-9), -Jw.T @ rw)
            dn = d + step
            rn = res(dn)
            cn = cost(rn)
            if cn < c:
                d, r, c, lam = dn, rn, cn, max(lam / 3, 1e-6)
                if np.abs(step).max() < 1e-7:
                    break
            else:
                lam *= 10
                if lam > 1e6:
                    break
        self.R, self.t = pose_of(d)
        self.n_tags = len(X) // 4
        self.tag_rms = float(np.sqrt(np.mean(r[:2 * n] ** 2) * 2))
        self.tag_delta = d
        self.center = -self.R.T @ self.t

    def arm_mask(self, world, pose):
        """uint8 mask (1 = the arm may be there) from a rough capsule model of the arm, for the tower cameras.
        The gripper camera rides on the hand, so only the parts of the hand right in front of it would matter;
        for it no mask is drawn."""
        m = np.zeros((self.h, self.w), np.uint8)
        if self.name == "gripper":
            return m
        kw = {"base_offset": float(pose.get("base_offset") or 0.0)}
        if pose.get("slack") is not None:
            kw["dq"] = [float(v) for v in pose["slack"]]
        parts = world.parts(pose["joints"], pose["base"], **kw)
        f = float(self.K[0, 0])
        for part, a, b, r in ARM_CAPSULES:
            R, o = parts[PARTS.index(part)]
            a = np.asarray(a, float)
            b = np.asarray(b, float)
            n = max(2, int(np.linalg.norm(b - a) / (0.5 * r)) + 1)
            Q = (a[None] + np.linspace(0, 1, n)[:, None] * (b - a)[None]) @ R.T + o
            uv, z = self.proj(Q)
            for (u, v), zz in zip(uv, z):
                if u < -1e5 or zz < 20:
                    continue
                rad = f * r / zz
                if rad > 4 * max(self.w, self.h):
                    continue
                cv2.circle(m, (int(u), int(v)), int(rad), 1, -1)
        return m

    def proj(self, P):
        """table points (N,3) -> (uv (N,2), depth (N,))"""
        pc = np.atleast_2d(P) @ self.R.T + self.t
        z = pc[:, 2]
        zz = np.maximum(z, 1e-6)
        x, y = pc[:, 0] / zz, pc[:, 1] / zz
        k1, k2, p1, p2, k3 = (list(self.dist[:5]) + [0.0] * 5)[:5]
        r2 = x * x + y * y
        rad = 1 + k1 * r2 + k2 * r2 * r2 + k3 * r2 ** 3
        xd = x * rad + 2 * p1 * x * y + p2 * (r2 + 2 * x * x)
        yd = y * rad + p1 * (r2 + 2 * y * y) + 2 * p2 * x * y
        uv = np.stack([self.K[0, 0] * xd + self.K[0, 2], self.K[1, 1] * yd + self.K[1, 2]], axis=-1)
        # the lens polynomial folds back far outside the field: treat those as not seen
        bad = (r2 > 1.0) | (z < 20.0)
        uv[bad] = -1e6
        return uv, z


class Table:
    def __init__(self, world):
        world.table_height(0.0, 0.0)
        self.a, self.b, self.c = [float(v) for v in world._plane]
        # where the table is: around every tag on it, plus a margin. A chair leg beyond the far edge was taken
        # for a block 430 mm out.
        P = np.array([g["t"][:2] for i, g in world.tags.items() if g["part"] == 0 and i < 1000], np.float32)
        self.hull = cv2.convexHull(P) if len(P) >= 3 else None

    def inside(self, X, Y, margin=TABLE_MARGIN):
        H = self.hull.reshape(-1, 2).astype(float)
        n = len(H)
        # signed distance to each edge of the (convex) hull; inside by margin if every edge says so
        ok = np.ones(np.shape(X), bool)
        area = 0.0
        for i in range(n):
            x0, y0 = H[i]
            x1, y1 = H[(i + 1) % n]
            area += x0 * y1 - x1 * y0
        sgn = 1.0 if area > 0 else -1.0
        for i in range(n):
            x0, y0 = H[i]
            x1, y1 = H[(i + 1) % n]
            ex, ey = x1 - x0, y1 - y0
            L = np.hypot(ex, ey)
            d = sgn * (ex * (np.asarray(Y) - y0) - ey * (np.asarray(X) - x0)) / L      # > 0 inside
            ok &= d > -margin
        return ok

    def z(self, x, y):
        return self.a * np.asarray(x) + self.b * np.asarray(y) + self.c


def box_corners(x, y, yaw_deg, zt):
    """8 corners, top face first (z = zt), then bottom (zt - HEIGHT)."""
    a = np.radians(yaw_deg)
    c, s = np.cos(a), np.sin(a)
    sq = np.array([[HALF, HALF], [-HALF, HALF], [-HALF, -HALF], [HALF, -HALF]])
    xy = sq @ np.array([[c, s], [-s, c]]) + [x, y]
    top = np.column_stack([xy, np.full(4, zt)])
    bot = np.column_stack([xy, np.full(4, zt - HEIGHT)])
    return np.vstack([top, bot])


# ------------------------------------------------------------------------------------------------ colour
def cream_map(im):
    """0..1 per pixel: how cream it looks. Judged against the picture's own white (the brightest 10%), so it holds
    for the warm webcam and the cool tower camera alike."""
    lab = cv2.cvtColor(im, cv2.COLOR_BGR2Lab)
    L = lab[..., 0].astype(np.float32)
    a = lab[..., 1].astype(np.float32)
    b = lab[..., 2].astype(np.float32)
    sub = L[::4, ::4]
    thr = np.percentile(sub, 90)
    sel = sub >= thr
    Lw = max(float(np.median(sub[sel])), 1.0)
    aw = float(np.median(a[::4, ::4][sel]))
    bw = float(np.median(b[::4, ::4][sel]))
    # colour per unit brightness: a cream face in the hand's shadow is darker and its b* drops with it
    rel = L / Lw
    k = 1.0 / np.maximum(rel, 0.75) if not DIM_NORM else 0.8 / np.clip(rel, 0.3, 0.8)
    db = (b - bw) * k
    da = (a - aw) * k
    s = np.clip((db - 3.0) * 0.25, 0, 1) * np.clip((24.0 - db) / 6.0, 0, 1)
    s *= np.clip((8.0 - np.abs(da - 1.5)) / 3.0, 0, 1)
    s *= np.clip((rel - LMIN) / 0.12, 0, 1)
    return cv2.blur(s, (3, 3))


# ------------------------------------------------------------------------------------------------ search
def _inner_pts():
    pts = []
    for z in (0.0, -20.0, -40.0):
        for r, n in ((0.0, 1), (14.0, 6)):
            for k in range(n):
                a = 2 * np.pi * k / n
                pts.append((r * np.cos(a), r * np.sin(a), z))
    return np.array(pts)


_INNER = _inner_pts()


def _sample(img, uv):
    h, w = img.shape[:2]
    u = uv[:, 0]
    v = uv[:, 1]
    ok = (u >= 0) & (u < w - 1) & (v >= 0) & (v < h - 1)
    out = np.zeros(len(uv), np.float32)
    ui = u[ok].astype(np.int32)
    vi = v[ok].astype(np.int32)
    out[ok] = img[vi, ui]
    return out, ok


def coarse_candidates(cam, table, cm, step=8.0, thr=0.45, max_n=8):
    xs, ys = np.meshgrid(np.arange(X_RANGE[0], X_RANGE[1], step), np.arange(Y_RANGE[0], Y_RANGE[1], step))
    X = xs.ravel()
    Y = ys.ravel()
    # keep only grid points whose top centre lands in the picture
    Zt = table.z(X, Y) + HEIGHT
    uv, _ = cam.proj(np.column_stack([X, Y, Zt]))
    keep = (uv[:, 0] >= 0) & (uv[:, 0] < cam.w) & (uv[:, 1] >= 0) & (uv[:, 1] < cam.h)
    keep &= np.hypot(X - AXIS[0], Y - AXIS[1]) > R_MIN
    if table.hull is not None:
        keep &= table.inside(X, Y)
    if not keep.any():
        return []
    idx = np.nonzero(keep)[0]
    C = np.column_stack([X[idx], Y[idx], Zt[idx]])
    P = (C[:, None, :] + _INNER[None]).reshape(-1, 3)
    uvp, _ = cam.proj(P)
    v, ok = _sample(cm, uvp)
    v = v.reshape(len(C), len(_INNER))
    ok = ok.reshape(len(C), len(_INNER))
    s = np.where(ok.all(1), v.mean(1), 0.0)
    S = np.zeros(X.shape, np.float32)
    S[idx] = s
    S = S.reshape(xs.shape)
    peak = (S == cv2.dilate(S, np.ones((5, 5), np.uint8))) & (S > thr)
    ij = np.argwhere(peak)
    out = sorted(((float(S[i, j]), float(xs[i, j]), float(ys[i, j])) for i, j in ij), reverse=True)
    # drop peaks within one block of a stronger one
    kept = []
    for sc, x, y in out:
        if all(np.hypot(x - k[1], y - k[2]) > 30.0 for k in kept):
            kept.append((sc, x, y))
    return kept[:max_n]


AXIS = (0.0, 0.0)
USE_TAGS = True
USE_ARM = True
USE_EDGES = True
USE_ECC = True
SCALE = 0.5
TIME_BUDGET = 0.7         # s: once something is found, stop starting new work after this long
TAG_PAD = 1.5             # tags are looked for this many block-sizes around each candidate
DIM_NORM = True
LMIN = 0.28
ARM_WEIGHTS = False
PARTS = ("W", "U", "F", "H", "T", "G")
# The arm as capsules in each part's own frame (mm): part, one end, other end, radius. Generous on purpose: the arm
# carries white printed parts and tag holders that look a lot like a block.
ARM_CAPSULES = [
    ("T", (0, 0, -70), (0, 0, 40), 60),
    ("U", (-30, 0, 0), (125, 0, 0), 38),
    ("F", (-10, -10, 15), (100, -10, 15), 38),
    ("H", (15, -35, 0), (50, -70, -5), 24),
    ("G", (0, -10, 0), (200, -16, 0), 38),
    ("G", (60, -10, 40), (110, -12, 110), 30),
]


# the box's 12 edges as corner pairs, and its 5 faces that can be seen (bottom rests on the table):
# corners 0-3 top (counter-clockwise from +x+y), 4-7 bottom below them
_EDGES = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]
# side faces: (corner a, corner b) of the top edge; the face is the quad a, b, b+4, a+4
_SIDES = [(0, 1), (1, 2), (2, 3), (3, 0)]


class Fitter:
    """Fit of one block in one camera, in a region of interest around it: first the silhouette against the cream
    map, then the box's visible edges against the picture's gradients (that is what pins the yaw)."""

    def __init__(self, cam, table, cm, gray, wmask, x, y):
        self.cam, self.table = cam, table
        uv, _ = cam.proj(box_corners(x, y, 0.0, table.z(x, y) + HEIGHT))
        self.ok = not (uv < -1e5).any()
        if not self.ok:
            return
        lo = uv.min(0)
        hi = uv.max(0)
        size = float(max(hi - lo))
        pad = 0.8 * size + 10
        u0 = int(max(0, lo[0] - pad))
        v0 = int(max(0, lo[1] - pad))
        u1 = int(min(cam.w, hi[0] + pad))
        v1 = int(min(cam.h, hi[1] + pad))
        self.ok = u1 - u0 > 8 and v1 - v0 > 8
        if not self.ok:
            return
        self.off = np.array([u0, v0], float)
        self.roi = cm[v0:v1, u0:u1]
        self.arm = wmask[v0:v1, u0:u1].astype(np.float32) if wmask is not None else np.zeros(self.roi.shape,
                                                                                                    np.float32)
        self.w = 1.0 - self.arm if ARM_WEIGHTS else np.ones(self.roi.shape, np.float32)
        self.size = size
        self.buf = np.zeros(self.roi.shape, np.uint8)
        g = cv2.GaussianBlur(gray[v0:v1, u0:u1], (5, 5), 0).astype(np.float32)
        self.gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3) / 8.0
        self.gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3) / 8.0
        self.area0 = None

    def corners(self, p):
        x, y, yaw = p
        return box_corners(x, y, yaw, self.table.z(x, y) + HEIGHT)

    def _fill(self, uv):
        self.buf[:] = 0
        cv2.fillConvexPoly(self.buf, cv2.convexHull(((uv - self.off) * 16).astype(np.int32)), 1, cv2.LINE_8, 4)
        return self.buf.astype(bool)

    def sil(self, p, tau=0.5):
        """sum over the silhouette of (cream - tau), arm pixels left out; per pixel of the silhouette."""
        uv, _ = self.cam.proj(self.corners(p))
        if (uv < -1e5).any():
            return -1e9
        self.buf[:] = 0
        cv2.fillConvexPoly(self.buf, cv2.convexHull(((uv - self.off) * 16).astype(np.int32)), 1, cv2.LINE_8, 4)
        n = cv2.countNonZero(self.buf)
        if n == 0:
            return -1e9
        # per pixel of the whole silhouette, so sliding off the picture's edge does not pay
        full = max(float(cv2.contourArea(cv2.convexHull(uv.astype(np.float32)))), float(n))
        src = self.roi if not ARM_WEIGHTS else self.roi * self.w + tau * (1 - self.w)
        return (cv2.mean(src, mask=self.buf)[0] - tau) * n / full

    def visible_edges(self, P):
        """indices into _EDGES of the edges that can be seen, as (edge, is_outline)."""
        c = self.cam.center
        ctr = P.mean(0)
        vis_face = {}
        vis_face["top"] = (c[2] - P[0, 2]) > 0
        for k, (a, b) in enumerate(_SIDES):
            mid = (P[a] + P[b]) / 2.0
            nrm = mid - ctr
            nrm[2] = 0.0
            vis_face[k] = float(nrm @ (c - mid)) > 0
        out = []
        for k, (a, b) in enumerate(_SIDES):          # top edges: between the top and side k
            if vis_face["top"] or vis_face[k]:
                out.append(((a, b), vis_face["top"] != vis_face[k]))
            if vis_face[k]:                          # bottom edge of a visible side: outline against the table
                out.append(((a + 4, b + 4), True))
        for a in range(4):                           # vertical edge at corner a: between side (a-1) and side a
            s0, s1 = vis_face[(a - 1) % 4], vis_face[a]
            if s0 or s1:
                out.append(((a, a + 4), s0 != s1))
        return out

    _S = np.linspace(0.15, 0.85, 12)

    def edge(self, p):
        """mean gradient across the visible edges (grey levels per px), arm pixels left out (when ARM_WEIGHTS).
        Edges between two visible faces count double: they are the ones that pin the yaw."""
        P = self.corners(p)
        uv, _ = self.cam.proj(P)
        if (uv < -1e5).any():
            return 0.0
        uv = uv - self.off
        ed = self.visible_edges(P)
        if not ed:
            return 0.0
        A = np.array([e[0][0] for e in ed])
        B = np.array([e[0][1] for e in ed])
        wt = np.array([1.0 if e[1] else 2.0 for e in ed])
        d = uv[B] - uv[A]                                            # (E, 2)
        L = np.hypot(d[:, 0], d[:, 1])
        keep = L >= 4
        if not keep.any():
            return 0.0
        d, L, A, wt = d[keep], L[keep], A[keep], wt[keep]
        nx, ny = -d[:, 1] / L, d[:, 0] / L
        q = uv[A][:, None, :] + self._S[None, :, None] * d[:, None, :]  # (E, n, 2)
        qi = np.rint(q).astype(np.int32)
        hh, ww = self.gx.shape
        ok = (qi[..., 0] >= 0) & (qi[..., 0] < ww) & (qi[..., 1] >= 0) & (qi[..., 1] < hh)
        qx = np.clip(qi[..., 0], 0, ww - 1)
        qy = np.clip(qi[..., 1], 0, hh - 1)
        g = np.abs(self.gx[qy, qx] * nx[:, None] + self.gy[qy, qx] * ny[:, None])
        w = ok * self.w[qy, qx]
        cnt = float((w / wt[:, None] * 1.0).sum())
        if cnt <= 0:
            return 0.0
        return float((g * w).sum()) / cnt

    def quality(self, p):
        """(fill, leak, seen): mean cream inside the silhouette, in a band just outside it, and the share of the
        silhouette not hidden by the arm."""
        uv, _ = self.cam.proj(self.corners(p))
        m = self._fill(uv)
        k = max(3, int(0.15 * self.size)) | 1
        dil = cv2.dilate(self.buf, np.ones((k, k), np.uint8))
        ero = cv2.erode(self.buf, np.ones((3, 3), np.uint8)).astype(bool)
        band = (dil > 0) & ~m
        wi = self.w[ero]
        wb = self.w[band]
        fill = float((self.roi[ero] * wi).sum() / max(wi.sum(), 1e-6))
        leak = float((self.roi[band] * wb).sum() / max(wb.sum(), 1e-6))
        full = cv2.contourArea(cv2.convexHull(uv.astype(np.float32)))
        seen = float(m.sum()) / max(full, 1.0)                     # share inside the picture
        clear = float((1.0 - self.arm[m]).sum()) / max(full, 1.0)  # ... and not where the arm may be
        return fill, leak, min(seen, 1.0), min(clear, 1.0)


def _pattern_search(f, p0, steps, min_steps, iters=300):
    p = np.array(p0, float)
    best = f(p)
    st = np.array(steps, float)
    mn = np.array(min_steps, float)
    n = 0
    while n < iters:
        improved = False
        for i in range(len(p)):
            if st[i] == 0:
                continue
            for sgn in (1, -1):
                q = p.copy()
                q[i] += sgn * st[i]
                v = f(q)
                n += 1
                if v > best:
                    best, p, improved = v, q, True
                    break
        if not improved:
            if (st <= mn).all():
                break
            st = np.maximum(st / 2, mn)
    return p, best


def fold_yaw(y):
    return (y + 45.0) % 90.0 - 45.0


EDGE_SCALE = 30.0        # grey levels per px of edge contrast that count as much as a fully cream silhouette


def fit_candidate(cam, table, cm, gray, wmask, cand):
    sc0, x0, y0 = cand
    F = Fitter(cam, table, cm, gray, wmask, x0, y0)
    if not F.ok:
        return None
    # position first at a few yaws, then the best of those refined
    best = None
    for yaw0 in (0.0, 30.0, 60.0):
        p, sc = _pattern_search(F.sil, (x0, y0, yaw0), (6.0, 6.0, 0.0), (1.5, 1.5, 0.0), iters=40)
        if best is None or sc > best[1]:
            best = (p, sc)
    p, _ = _pattern_search(F.sil, best[0], (3.0, 3.0, 10.0), (1.0, 1.0, 2.0))
    fill, leak, seen, clear = F.quality(p)
    if fill < 0.45 or leak > 0.4 or seen < 0.5:
        return None                       # plainly not a block: not worth the edge fit
    if USE_EDGES:
        # the edges pin the yaw; the silhouette says little about it, so a second start 45 deg away
        def J(q):
            return F.sil(q) + F.edge(q) / EDGE_SCALE
        starts = [np.array([p[0], p[1], p[2] + dy]) for dy in (0.0, 45.0)]
        cands = [_pattern_search(J, q0, (2.0, 2.0, 8.0), (0.25, 0.25, 0.5)) for q0 in starts]
        p, _ = max(cands, key=lambda c: c[1])
    fill, leak, seen, clear = F.quality(p)
    x, y, yaw = p
    return {"xyz": np.array([x, y, float(table.z(x, y)) + HEIGHT]), "yaw": fold_yaw(yaw), "fill": fill, "leak": leak,
            "seen": seen, "clear": clear, "edge": F.edge(p), "sil": F.sil(p), "coarse": sc0, "px": F.size}


def good_fit(f):
    # close up, the hand camera sees the block's sides as a cream strip just outside the top: more leak is normal
    if f.get("cam") == "gripper":
        return f["fill"] > 0.6 and f["leak"] < 0.4 and f["seen"] > 0.6
    # tower cameras, from 60 labelled fits: true blocks leak <= 0.19, false ones (wood, floor, white plastic) >= 0.23
    # with weaker edges. Blocks mostly hidden (fill 0.43-0.55) were found 5-35 mm off with yaw up to 35 deg wrong:
    # better to say nothing and let another view find it
    return f["fill"] > 0.6 and f["leak"] < 0.21 and f["edge"] > 4.0 and f["seen"] > 0.6


def merge(found, tol=30.0):
    groups = []
    for f in sorted(found, key=lambda f: -f["fill"]):
        for g in groups:
            if np.hypot(*(g[0]["xyz"][:2] - f["xyz"][:2])) < tol:
                g.append(f)
                break
        else:
            groups.append([f])
    blocks = []
    for g in groups:
        w = np.array([max(1e-3, f["fill"] - f["leak"]) * (0.1 + f["clear"]) * CAM_WEIGHT.get(f["cam"], 1.0)
                      for f in g])
        xyz = (np.array([f["xyz"] for f in g]) * w[:, None]).sum(0) / w.sum()
        ang = np.radians([4 * f["yaw"] for f in g])
        yaw = np.degrees(np.arctan2((w * np.sin(ang)).sum(), (w * np.cos(ang)).sum())) / 4
        # best single view, counted by how clearly it saw the block, and a little for each camera agreeing: a clean
        # view of one block beats a block half behind the arm
        q = [max(0.0, f["fill"] - f["leak"]) * (0.3 + 0.7 * f["clear"]) for f in g]
        conf = float(max(q) + 0.1 * (len({f["cam"] for f in g}) - 1))
        blocks.append({"xyz": xyz, "yaw": float(yaw), "cams": sorted({f["cam"] for f in g}), "conf": conf,
                       "fits": g})
    # a block the hand camera sees is the one under the hand: the grasp is about to take that one
    blocks.sort(key=lambda b: (-("gripper" in b["cams"]), -b["conf"]))
    return blocks


CAM_WEIGHT = {"gripper": 10.0}          # close up and nearly straight down: when it sees the block it decides


# ------------------------------------------------------------------------------------------------ hand camera vs table
# At the hover the hand camera sees few whole tags (big ones cut off by the frame, blurred), and the arm model alone
# puts it 0-8 mm out at block height, varying from hover to hover. So the table itself is the reference: the tags'
# patterns and table positions are known, so the expected view is drawn from the model pose and the photo is aligned
# to it with a homography (ECC: whole and partial tags both count). The homography gives where table points really
# are, and those give the camera's pose. Against the pose from all detected tags it is 0.3-1.3 mm off at block height
# in 12 hovers, where the model alone was up to 8.2 mm off.
_DICT = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
_MARKERS = {}
_UNDIST = {}
ECC_MIN_CC = 0.8           # correlation below this: not trusted, the pose stays as it was
ECC_MAX_SHIFT = 25.0       # mm at block height: a bigger correction than this is a wrong lock, not a fix


def _marker(i):
    m = _MARKERS.get(i)
    if m is None:
        m = np.full((100, 100), 255, np.uint8)            # the 8x8-cell tag and one white cell around it
        m[10:90, 10:90] = cv2.aruco.generateImageMarker(_DICT, i, 80, 1)
        _MARKERS[i] = m
    return m


def _render_table(world, Ks, R, t, w, h):
    tmpl = np.full((h, w), 128, np.uint8)
    msk = np.zeros((h, w), np.uint8)
    src = np.float32([[0, 0], [100, 0], [100, 100], [0, 100]])
    for i, g in world.tags.items():
        if g["part"] != 0 or i >= 1000:
            continue
        hh = g["size"] / 2 * 1.25
        loc = np.array([[-hh, hh, 0], [hh, hh, 0], [hh, -hh, 0], [-hh, -hh, 0.0]])
        pc = (loc @ g["R"].T + g["t"]) @ R.T + t
        if (pc[:, 2] < 20).any():
            continue
        uv = (pc[:, :2] / pc[:, 2:]) @ Ks[:2, :2].T + Ks[:2, 2]
        if uv[:, 0].max() < 0 or uv[:, 1].max() < 0 or uv[:, 0].min() > w or uv[:, 1].min() > h:
            continue
        H = cv2.getPerspectiveTransform(src, uv.astype(np.float32))
        cv2.warpPerspective(_marker(i), H, (w, h), tmpl, cv2.INTER_LINEAR, cv2.BORDER_TRANSPARENT)
        cv2.fillConvexPoly(msk, np.round(uv).astype(np.int32), 255)
    return tmpl, msk


def _undistort(gray, K, D, s):
    h, w = gray.shape
    key = (w, h, s, K.tobytes(), D.tobytes())
    got = _UNDIST.get(key)
    if got is None:
        Ks = K.copy()
        Ks[:2] *= s
        Ks[2, 2] = 1.0
        m1, m2 = cv2.initUndistortRectifyMap(K, D, None, Ks, (int(w * s), int(h * s)), cv2.CV_16SC2)
        got = _UNDIST[key] = (Ks, m1, m2)
    Ks, m1, m2 = got
    return cv2.remap(gray, m1, m2, cv2.INTER_LINEAR), Ks


def _hand_mask(w, h, s):
    """Where the hand itself shows in the hand camera (full size 1152 x 864): its frame along the bottom and the
    finger blocks on either side."""
    m = np.full((h, w), 255, np.uint8)
    m[int(540 * s):, :] = 0
    m[:int(520 * s), :int(210 * s)] = 0
    m[:int(520 * s), int(940 * s):] = 0
    return m


ECC_CENTRE_SIGMA = 1.0     # mm: how far the camera centre may leave the arm model's (measured 4-10 mm out)


def _pose_with_prior(X, pa, Ks, R0, t0, sigma_c, sigma_px=1.0):
    """Camera pose from table points X seen at pixels pa (undistorted, Ks), its centre held near the model's by a
    prior. One plane leaves the centre's sideways shift and the tilt nearly traded off; where there is little
    texture a free solve walked the centre 15-36 mm off. The centre's error reaches the block top only by about a
    quarter, so holding it is the safer side. Parameters: small turn (rad) and centre shift (mm)."""
    c0 = -R0.T @ t0

    def res(d):
        Rd = cv2.Rodrigues(d[:3].reshape(3, 1))[0]
        R = Rd @ R0
        c = c0 + d[3:]
        pc = (X - c) @ R.T
        uv = pc[:, :2] / pc[:, 2:] * [Ks[0, 0], Ks[1, 1]] + Ks[:2, 2]
        return np.concatenate([((uv - pa) / sigma_px).ravel(), d[3:] / sigma_c])

    d = np.zeros(6)
    r = res(d)
    lam = 1e-3
    for _ in range(15):
        J = np.column_stack([(res(d + e) - r) / e.max() for e in np.diag([1e-5] * 3 + [1e-3] * 3)])
        A = J.T @ J
        step = np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-9), -J.T @ r)
        rn = res(d + step)
        if rn @ rn < r @ r:
            d, r, lam = d + step, rn, lam / 3
            if np.abs(step).max() < 1e-7:
                break
        else:
            lam *= 10
    R = cv2.Rodrigues(d[:3].reshape(3, 1))[0] @ R0
    return R, -R @ (c0 + d[3:])


def ecc_refine(world, table, cam, gray, blocks_xy, s=0.25):
    """Align the hand camera's picture to the drawn table (see above). Updates cam's pose in place; returns the
    correlation reached, or None when it was not trusted (cam left alone)."""
    U, Ks = _undistort(gray, cam.K, cam.dist, s)
    h, w = U.shape
    tmpl, tm = _render_table(world, Ks, cam.R, cam.t, w, h)
    im_m = _hand_mask(w, h, s)
    for x, y in blocks_xy:                       # blocks hide the table: leave them (and their shadow) out
        P = box_corners(x, y, 0.0, float(table.z(x, y)) + HEIGHT)
        pc = P @ cam.R.T + cam.t
        if (pc[:, 2] < 20).any():
            continue
        uv = (pc[:, :2] / pc[:, 2:]) @ Ks[:2, :2].T + Ks[:2, 2]
        bm = np.zeros_like(tm)
        cv2.fillConvexPoly(bm, cv2.convexHull(uv.astype(np.float32)).astype(np.int32), 255)
        k = int(80 * s) | 1
        bm = cv2.dilate(bm, np.ones((k, k), np.uint8))
        im_m[bm > 0] = 0
    tm = tm & im_m
    if cv2.countNonZero(tm) < 8000 * s * s:
        return None
    # coarse shift first: the model can be half a tag pitch out and the small-tag grid repeats
    q, R0 = 0.5, max(6, int(96 * s))
    a = cv2.resize(tmpl, None, fx=q, fy=q, interpolation=cv2.INTER_AREA).astype(np.float32) - 128
    ma = cv2.resize(tm, None, fx=q, fy=q, interpolation=cv2.INTER_NEAREST)
    a[ma == 0] = 0
    kb = max(5, int(30 * s)) | 1
    a = a - cv2.blur(a, (kb, kb)) * (ma > 0)
    b = cv2.resize(U, None, fx=q, fy=q, interpolation=cv2.INTER_AREA).astype(np.float32)
    b = (b - cv2.blur(b, (kb, kb))) * (cv2.resize(im_m, None, fx=q, fy=q, interpolation=cv2.INTER_NEAREST) > 0)
    ys, xs = np.nonzero(ma)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    bp = cv2.copyMakeBorder(b, R0, R0, R0, R0, cv2.BORDER_CONSTANT, value=0)
    res = cv2.matchTemplate(bp[y0:y1 + 2 * R0, x0:x1 + 2 * R0], a[y0:y1, x0:x1], cv2.TM_CCORR)
    peaks = []
    for _ in range(3):
        _, _, _, mx = cv2.minMaxLoc(res)
        peaks.append(mx)
        cv2.circle(res, mx, max(3, int(16 * s)), -1e12, -1)
    # each shift gets a coarse ECC; the best of them the fine one
    crit = (cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 50, 1e-4)
    S = np.diag([0.5, 0.5, 1.0]).astype(np.float32)
    Si = np.linalg.inv(S)
    a2 = cv2.resize(tmpl, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA).astype(np.float32)
    b2 = cv2.resize(U, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA).astype(np.float32)
    ma2 = cv2.resize(tm, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_NEAREST)
    mb2 = cv2.resize(im_m, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_NEAREST)
    best = None
    for mx in peaks:
        W0 = np.eye(3, dtype=np.float32)
        W0[0, 2], W0[1, 2] = (mx[0] - R0) / q, (mx[1] - R0) / q
        try:
            cc, Wl = cv2.findTransformECCWithMask(a2, b2, ma2, mb2, S @ W0 @ Si, cv2.MOTION_HOMOGRAPHY, crit, 5)
        except cv2.error:
            continue
        if best is None or cc > best[0]:
            best = (cc, (Si @ Wl @ S).astype(np.float32))
    if best is None:
        return None
    try:
        cc, Wm = cv2.findTransformECCWithMask(tmpl.astype(np.float32), U.astype(np.float32), tm, im_m, best[1],
                                              cv2.MOTION_HOMOGRAPHY, crit, 5)
    except cv2.error:
        return None
    if cc < ECC_MIN_CC:
        return None
    # table points under the mask: where the model puts them -> where they are -> the camera pose
    st = max(2, int(16 * s))
    ys, xs = np.nonzero(tm[::st, ::st])
    pm = np.column_stack([xs * st, ys * st]).astype(np.float64)
    if len(pm) < 20:
        return None
    o = -cam.R.T @ cam.t
    d = np.column_stack([(pm - Ks[:2, 2]) / [Ks[0, 0], Ks[1, 1]], np.ones(len(pm))]) @ cam.R
    sc = (table.c + table.a * o[0] + table.b * o[1] - o[2]) / (d[:, 2] - table.a * d[:, 0] - table.b * d[:, 1])
    X = o + sc[:, None] * d
    qh = pm @ Wm[:2, :2].T.astype(np.float64) + Wm[:2, 2]
    qz = pm @ Wm[2, :2].astype(np.float64) + Wm[2, 2]
    pa = qh / qz[:, None]
    if ECC_CENTRE_SIGMA is None:
        ok, rv, tv = cv2.solvePnP(X, pa, Ks, None, cv2.Rodrigues(cam.R)[0], cam.t.reshape(3, 1).copy(), True)
        if not ok:
            return None
        R2, t2 = cv2.Rodrigues(rv)[0], tv.ravel()
    else:
        R2, t2 = _pose_with_prior(X, pa, Ks, cam.R, cam.t, ECC_CENTRE_SIGMA)
    # sanity: how far the correction moves the table point under the picture centre at block height
    def hit(R, t):
        dd = R.T @ np.array([0.0, 0.0, 1.0])
        oo = -R.T @ t
        z = float(table.z(oo[0], oo[1])) + HEIGHT
        return (oo + (z - oo[2]) / dd[2] * dd)[:2]
    if np.linalg.norm(hit(R2, t2) - hit(cam.R, cam.t)) > ECC_MAX_SHIFT:
        return None
    cam.R, cam.t = R2, t2
    cam.center = -R2.T @ t2
    return float(cc)


def detect(images, pose, world):
    global AXIS
    pose = _pose(pose)
    AXIS = (float(world.axis[0]), float(world.axis[1]))
    table = Table(world)
    found = []
    t0 = time.monotonic()
    # the hand camera first: at a hover it is the one that counts, and the time guard must not starve it
    order = sorted(images, key=lambda n: (n != "gripper", n))
    for name in order:
        im = images[name]
        if im is None or name not in world.cams:
            continue
        if found and time.monotonic() - t0 > TIME_BUDGET:
            break
        cam_full = Cam(world, name, pose, im.shape)
        gray_full = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        small = cv2.resize(im, None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_AREA) if SCALE != 1.0 else im
        gray = cv2.resize(gray_full, None, fx=SCALE, fy=SCALE, interpolation=cv2.INTER_AREA) if SCALE != 1.0 \
            else gray_full
        cam = cam_full.scaled(SCALE)
        cm = cream_map(small)
        cands = coarse_candidates(cam, table, cm, max_n=6)
        if not cands:
            continue
        cam_full.ecc = None
        if name == "gripper" and USE_ECC:
            cam_full.ecc = ecc_refine(world, table, cam_full, gray_full, [(x, y) for _, x, y in cands[:3]])
            if cam_full.ecc is not None:
                cam = cam_full.scaled(SCALE)
        if USE_TAGS and cam_full.ecc is None:
            # correct the pose with the tags around the candidates
            rects = []
            for sc, x, y in cands[:3]:
                uv, _ = cam_full.proj(box_corners(x, y, 0.0, float(table.z(x, y)) + HEIGHT))
                if (uv < -1e5).any():
                    continue
                lo, hi = uv.min(0), uv.max(0)
                pad = max(TAG_PAD * float((hi - lo).max()), 150.0)
                rects.append([lo[0] - pad, lo[1] - pad, hi[0] + pad, hi[1] + pad])
            cam_full.refine_from_tags(world, gray_full, _merge_rects(rects))
            if cam_full.n_tags:
                cam = cam_full.scaled(SCALE)
        wmask = cam.arm_mask(world, pose) if USE_ARM else None
        for c in cands:
            if found and time.monotonic() - t0 > TIME_BUDGET:
                break
            if wmask is not None and wmask.any():
                C = np.array([c[1], c[2], float(table.z(c[1], c[2])) + HEIGHT])
                mv, ok = _sample(wmask.astype(np.float32), cam.proj(C[None] + _INNER)[0])
                if ok.any() and mv[ok].mean() > 0.97:
                    continue                     # behind the arm: nothing to judge it by
            f = fit_candidate(cam, table, cm, gray, wmask, c)
            if f is not None:
                f["cam"] = name
                found.append(f)
    return found


def find_block(images, pose, world):
    try:
        found = detect(images, pose, world)
    except Exception:
        return None
    blocks = merge([f for f in found if good_fit(f)])
    if not blocks:
        return None
    b = blocks[0]
    return {"xyz": [float(v) for v in b["xyz"]], "yaw_deg": float(b["yaw"]), "cams": list(b["cams"])}
