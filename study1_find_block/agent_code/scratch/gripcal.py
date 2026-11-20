import sys, json, glob, cv2, numpy as np
sys.path.insert(0, 'vendor'); sys.path.insert(0, 'untagged')
from world import World; import find_block as fb
W = World('vendor/world.json'); T = fb.Table(W)
P = cv2.aruco.DetectorParameters()
det = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11), P)
rows = []
for f in sorted(glob.glob('data/*gripper.jpg')):
    im = cv2.imread(f); p = json.load(open(f[:-4] + '.json'))['pose']
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    cs, ids, _ = det.detectMarkers(g)
    if ids is None: continue
    X, U = [], []
    for c, i in zip(cs, ids.ravel()):
        t = W.tags.get(int(i))
        if t is None or t['part'] != 0: continue
        h = t['size'] / 2; loc = np.array([[-h, h, 0], [h, h, 0], [h, -h, 0], [-h, -h, 0.]])
        X.append(loc @ t['R'].T + t['t']); U.append(c.reshape(4, 2))
    if len(X) < 3: continue
    X = np.vstack(X); U = np.vstack(U)
    C = fb.Cam(W, 'gripper', p, im.shape)
    rv0 = cv2.Rodrigues(C.R)[0]
    ok, rv, tv = cv2.solvePnP(X, U, C.K, C.dist, rv0.copy(), C.t.reshape(3, 1).copy(), True, cv2.SOLVEPNP_ITERATIVE)
    Rt = cv2.Rodrigues(rv)[0]; tt = tv.ravel()
    uvp = cv2.projectPoints(X, rv, tv, C.K, C.dist)[0].reshape(-1, 2); rms = np.sqrt(((uvp - U) ** 2).sum(1).mean())
    # error where it matters: the table point at block-top height seen at the image centre-ish (where a hovered block is)
    def hit(R, t, uv):
        n = cv2.undistortPoints(np.array([[uv]], np.float64), C.K, C.dist).ravel()
        d = R.T @ np.array([n[0], n[1], 1.0]); o = -R.T @ t
        z = T.z(o[0], o[1]) + fb.HEIGHT
        s = (z - o[2]) / d[2]; return (o + s * d)[:2]
    errs = [hit(C.R, C.t, uv) - hit(Rt, tt, uv) for uv in [(576, 380), (450, 300), (700, 450)]]
    dR = Rt @ C.R.T; drv = np.degrees(cv2.Rodrigues(dR)[0].ravel())
    cen_m = -C.R.T @ C.t; cen_t = -Rt.T @ tt
    rows.append((f, p, drv, cen_t - cen_m, errs[0]))
    print(f[-24:], 'tags %2d rms %.1f' % (len(X) // 4, rms), 'rot(deg, cam)', drv.round(2), 'centre shift (table mm)', (cen_t - cen_m).round(1),
          'xy err @ctr', errs[0].round(1), 'base %.1f slack' % p['base'], np.round(p['slack'] or [], 1))
np.save('untagged/scratch/gripcal.npy', np.array([(r[2].tolist() + r[3].tolist() + r[4].tolist() + [r[1]['base']] + list(r[1]['joints']) + list(r[1]['slack'] or [0]*5)) for r in rows]))
