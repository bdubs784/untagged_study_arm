import sys, json, glob, time, cv2, numpy as np
sys.path.insert(0, 'vendor'); sys.path.insert(0, 'untagged')
from world import World; import find_block as fb
W = World('vendor/world.json'); T = fb.Table(W)
DICT = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
MK = {}
def marker(i):
    if i not in MK:
        m = np.full((100, 100), 255, np.uint8)            # 8 cells of 10 px + one white cell around
        m[10:90, 10:90] = cv2.aruco.generateImageMarker(DICT, i, 80, 1)
        MK[i] = m
    return MK[i]
TABLE_TAGS = [(i, g) for i, g in W.tags.items() if g['part'] == 0 and i < 1000]

def render(Ks, R, t, w, h):
    tmpl = np.full((h, w), 128, np.uint8); msk = np.zeros((h, w), np.uint8)
    for i, g in TABLE_TAGS:
        hh = g['size'] / 2 * 1.25
        loc = np.array([[-hh, hh, 0], [hh, hh, 0], [hh, -hh, 0], [-hh, -hh, 0.]])
        X = loc @ g['R'].T + g['t']
        pc = X @ R.T + t
        if (pc[:, 2] < 20).any(): continue
        uv = (pc[:, :2] / pc[:, 2:]) @ Ks[:2, :2].T + Ks[:2, 2]
        if uv[:, 0].max() < 0 or uv[:, 1].max() < 0 or uv[:, 0].min() > w or uv[:, 1].min() > h: continue
        H = cv2.getPerspectiveTransform(np.float32([[0, 0], [100, 0], [100, 100], [0, 100]]), uv.astype(np.float32))
        cv2.warpPerspective(marker(i), H, (w, h), tmpl, cv2.INTER_LINEAR, cv2.BORDER_TRANSPARENT)
        cv2.fillConvexPoly(msk, np.round(uv).astype(np.int32), 255)
    return tmpl, msk

UND = {}
def undist(gray, K, D, s):
    h, w = gray.shape
    key = (w, h, s)
    if key not in UND:
        Ks = K.copy(); Ks[:2] *= s; Ks[2, 2] = 1
        m1, m2 = cv2.initUndistortRectifyMap(K, D, None, Ks, (int(w * s), int(h * s)), cv2.CV_16SC2)
        UND[key] = (Ks, m1, m2)
    Ks, m1, m2 = UND[key]
    return cv2.remap(gray, m1, m2, cv2.INTER_LINEAR), Ks

def hand_mask(w, h, s):
    m = np.full((h, w), 255, np.uint8)
    m[int(540 * s):, :] = 0
    m[:int(520 * s), :int(210 * s)] = 0
    m[:int(520 * s), int(940 * s):] = 0
    return m

def ecc_pose(cam, gray, block_xy=None, s=0.5):
    U, Ks = undist(gray, cam.K, cam.dist, s)
    h, w = U.shape
    tmpl, tm = render(Ks, cam.R, cam.t, w, h)
    im_m = hand_mask(w, h, s)
    if block_xy is not None:
        x, y = block_xy
        P = fb.box_corners(x, y, 0, T.z(x, y) + fb.HEIGHT)
        pc = P @ cam.R.T + cam.t; uv = (pc[:, :2] / pc[:, 2:]) @ Ks[:2, :2].T + Ks[:2, 2]
        hull = cv2.convexHull(uv.astype(np.float32)).astype(np.int32)
        bm = np.zeros_like(tm); cv2.fillConvexPoly(bm, hull, 255); bm = cv2.dilate(bm, np.ones((41, 41), np.uint8))
        im_m[bm > 0] = 0; tm = tm.copy(); tm[bm > 0] = 0
    tm = tm & im_m          # the hand is where the camera is: both pictures share it
    if tm.sum() / 255 < 2000: return None
    Wm = np.eye(3, dtype=np.float32)
    # coarse shift: the model can be half a tag pitch out, and the tag grid repeats; search it at quarter size
    q = 0.5; R0 = 24
    a = cv2.resize(tmpl, None, fx=q, fy=q, interpolation=cv2.INTER_AREA).astype(np.float32) - 128
    ma = cv2.resize(tm, None, fx=q, fy=q, interpolation=cv2.INTER_NEAREST)
    a[ma == 0] = 0
    b = cv2.resize(U, None, fx=q, fy=q, interpolation=cv2.INTER_AREA).astype(np.float32)
    b = (b - cv2.blur(b, (15, 15))) * (cv2.resize(im_m, None, fx=q, fy=q, interpolation=cv2.INTER_NEAREST) > 0)
    a = a - cv2.blur(a, (15, 15)) * (ma > 0)
    ys, xs = np.nonzero(ma)
    if len(xs) == 0: return None
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    bp = cv2.copyMakeBorder(b, R0, R0, R0, R0, cv2.BORDER_CONSTANT, value=0)
    res = cv2.matchTemplate(bp[y0:y1 + 2 * R0, x0:x1 + 2 * R0], a[y0:y1, x0:x1], cv2.TM_CCORR)
    # the best few shifts (the grid repeats): each gets a coarse ECC, the best one the fine ECC
    peaks = []
    r2 = res.copy()
    for _ in range(3):
        _, v, _, mx = cv2.minMaxLoc(r2)
        peaks.append(mx)
        cv2.circle(r2, mx, 8, -1e12, -1)
    crit = (cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 50, 1e-4)
    lvl = 0.5
    S = np.diag([lvl, lvl, 1]).astype(np.float32)
    a2 = cv2.resize(tmpl, None, fx=lvl, fy=lvl, interpolation=cv2.INTER_AREA).astype(np.float32)
    b2 = cv2.resize(U, None, fx=lvl, fy=lvl, interpolation=cv2.INTER_AREA).astype(np.float32)
    ma2 = cv2.resize(tm, None, fx=lvl, fy=lvl, interpolation=cv2.INTER_NEAREST)
    mb2 = cv2.resize(im_m, None, fx=lvl, fy=lvl, interpolation=cv2.INTER_NEAREST)
    best = None
    for mx in peaks:
        W0 = np.eye(3, dtype=np.float32); W0[0, 2] = (mx[0] - R0) / q; W0[1, 2] = (mx[1] - R0) / q
        try:
            cc, Wl = cv2.findTransformECCWithMask(a2, b2, ma2, mb2, S @ W0 @ np.linalg.inv(S), cv2.MOTION_HOMOGRAPHY, crit, 5)
        except cv2.error:
            continue
        if best is None or cc > best[0]:
            best = (cc, (np.linalg.inv(S) @ Wl @ S).astype(np.float32))
    if best is None:
        return None
    Wm = best[1]
    try:
        cc, Wm = cv2.findTransformECCWithMask(tmpl.astype(np.float32), U.astype(np.float32), tm, im_m, Wm, cv2.MOTION_HOMOGRAPHY, crit, 5)
    except cv2.error:
        return None
    # table points seen under the template mask -> where they really are -> PnP
    ys, xs = np.nonzero(tm[::8, ::8]); pm = np.column_stack([xs * 8, ys * 8]).astype(np.float64)
    if len(pm) < 20: return None
    # back-project model pixels to the table plane with the model pose
    o = -cam.R.T @ cam.t
    d = (np.column_stack([(pm - Ks[:2, 2]) / [Ks[0, 0], Ks[1, 1]], np.ones(len(pm))])) @ cam.R
    a, b, c = T.a, T.b, T.c
    sc = (c + a * o[0] + b * o[1] - o[2]) / (d[:, 2] - a * d[:, 0] - b * d[:, 1])
    X = o + sc[:, None] * d
    q = np.column_stack([pm, np.ones(len(pm))]) @ Wm.T.astype(np.float64); pa = q[:, :2] / q[:, 2:]
    rv0 = cv2.Rodrigues(cam.R)[0]
    ok, rv, tv = cv2.solvePnP(X, pa, Ks, None, rv0.copy(), cam.t.reshape(3, 1).copy(), True)
    return cv2.Rodrigues(rv)[0], tv.ravel(), cc

if __name__ == '__main__':
    GT = {123: W.tags[123]['t'][:2], 128: W.tags[128]['t'][:2]}
    det = cv2.aruco.ArucoDetector(DICT, cv2.aruco.DetectorParameters())
    for f in sorted(glob.glob('data/*gripper.jpg')):
        im = cv2.imread(f); p = json.load(open(f[:-4] + '.json'))['pose']
        if p['joints'][0] == 51.0: continue    # look pose: sees no table
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        cam = fb.Cam(W, 'gripper', p, im.shape)
        # first pass block estimate for the mask
        r = fb.find_block({'gripper': im}, p, W)
        bxy = r['xyz'][:2] if r else None
        t0 = time.time(); e = ecc_pose(cam, g, bxy); dt = time.time() - t0
        line = f[-24:] + ' ecc %.0fms' % (dt * 1000)
        if e is None: print(line, 'FAILED'); continue
        R2, t2, cc = e; line += ' cc %.2f' % cc
        # compare against PnP truth from tags if available
        cs, ids, _ = det.detectMarkers(g)
        X, Uu = [], []
        if ids is not None:
            for c, i in zip(cs, ids.ravel()):
                tg = W.tags.get(int(i))
                if tg is None or tg['part'] != 0: continue
                hh = tg['size'] / 2; loc = np.array([[-hh, hh, 0], [hh, hh, 0], [hh, -hh, 0], [-hh, -hh, 0.]])
                X.append(loc @ tg['R'].T + tg['t']); Uu.append(c.reshape(4, 2))
        def hit(R, t, uv=(576, 380)):
            nn = cv2.undistortPoints(np.array([[uv]], np.float64), cam.K, cam.dist).ravel()
            dd = R.T @ np.array([nn[0], nn[1], 1.0]); o = -R.T @ t
            z = T.z(o[0], o[1]) + fb.HEIGHT; s = (z - o[2]) / dd[2]; return (o + s * dd)[:2]
        if len(X) >= 3:
            X = np.vstack(X); Uu = np.vstack(Uu)
            ok, rv, tv = cv2.solvePnP(X, Uu, cam.K, cam.dist, cv2.Rodrigues(cam.R)[0], cam.t.reshape(3, 1).copy(), True)
            Rt, tt = cv2.Rodrigues(rv)[0], tv.ravel()
            line += ' | vs tags: model %.1fmm  ecc %.1fmm' % (np.linalg.norm(hit(cam.R, cam.t) - hit(Rt, tt)), np.linalg.norm(hit(R2, t2) - hit(Rt, tt)))
        if r:
            k = min(GT, key=lambda k: np.linalg.norm(np.array(r['xyz'][:2]) - GT[k]))
            cam2 = fb.Cam(W, 'gripper', p, im.shape); shift = hit(R2, t2) - hit(cam.R, cam.t)
            line += ' | block err model %.1f -> ecc-shifted %.1f' % (np.linalg.norm(np.array(r['xyz'][:2]) - GT[k]), np.linalg.norm(np.array(r['xyz'][:2]) + shift - GT[k]))
        print(line)
