import sys, json, glob, time, cv2, numpy as np
sys.path.insert(0, 'vendor'); sys.path.insert(0, 'untagged')
from world import World; import find_block as fb
cv2.setNumThreads(1)
W = World('vendor/world.json'); T = fb.Table(W)
det = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11), cv2.aruco.DetectorParameters())
s = float(sys.argv[1])
errs = []; times = []
for f in sorted(glob.glob('data/20261116_125[234]*gripper.jpg')):
    im = cv2.imread(f); p = json.load(open(f[:-4] + '.json'))['pose']
    if p['joints'][0] == 51.0: continue
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    cs, ids, _ = det.detectMarkers(g); X, Uu = [], []
    for c, i in zip(cs, [] if ids is None else ids.ravel()):
        tg = W.tags.get(int(i))
        if tg is None or tg['part'] != 0: continue
        hh = tg['size'] / 2; loc = np.array([[-hh, hh, 0], [hh, hh, 0], [hh, -hh, 0], [-hh, -hh, 0.]])
        X.append(loc @ tg['R'].T + tg['t']); Uu.append(c.reshape(4, 2))
    if len(X) < 3: continue
    X = np.vstack(X); Uu = np.vstack(Uu)
    cam = fb.Cam(W, 'gripper', p, im.shape)
    ok, rv, tv = cv2.solvePnP(X, Uu, cam.K, cam.dist, cv2.Rodrigues(cam.R)[0], cam.t.reshape(3, 1).copy(), True)
    Rt, tt = cv2.Rodrigues(rv)[0], tv.ravel()
    def hit(R, t, uv=(576, 380)):
        nn = cv2.undistortPoints(np.array([[uv]], np.float64), cam.K, cam.dist).ravel()
        dd = R.T @ np.array([nn[0], nn[1], 1.0]); o = -R.T @ t
        z = T.z(o[0], o[1]) + fb.HEIGHT; sc = (z - o[2]) / dd[2]; return (o + sc * dd)[:2]
    grid = [(u, v) for u in (350, 576, 800) for v in (200, 380, 520)]
    E = lambda R, t: max(np.linalg.norm(hit(R, t, uv) - hit(Rt, tt, uv)) for uv in grid)
    e0 = E(cam.R, cam.t)
    fb.ecc_refine(W, T, cam, g, [], s=s)            # warm the undistort cache
    cam = fb.Cam(W, 'gripper', p, im.shape)
    t0 = time.time(); cc = fb.ecc_refine(W, T, cam, g, [], s=s); dt = time.time() - t0
    e1 = E(cam.R, cam.t)
    errs.append(e1); times.append(dt)
    print(f[-24:], 'model %.1f -> ecc %.1f mm  cc %s  %.0f ms' % (e0, e1, cc and round(cc, 2), dt * 1000))
print('s=%.2f mean %.2f max %.2f mm, time mean %.0f max %.0f ms' % (s, np.mean(errs), np.max(errs), 1000 * np.mean(times), 1000 * np.max(times)))
