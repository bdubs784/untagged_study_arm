import sys, json, glob, cv2, numpy as np
sys.path.insert(0, 'vendor'); sys.path.insert(0, 'untagged')
from world import World, _robust_fit, project; import find_block as fb
W = World('vendor/world.json'); T = fb.Table(W)
det = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11), cv2.aruco.DetectorParameters())
data = []
for f in sorted(glob.glob('data/*gripper.jpg')):
    im = cv2.imread(f); p = json.load(open(f[:-4] + '.json'))['pose']
    cs, ids, _ = det.detectMarkers(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY))
    if ids is None: continue
    X, U = [], []
    for c, i in zip(cs, ids.ravel()):
        t = W.tags.get(int(i))
        if t is None or t['part'] != 0: continue
        h = t['size'] / 2; loc = np.array([[-h, h, 0], [h, h, 0], [h, -h, 0], [-h, -h, 0.]])
        X.append(loc @ t['R'].T + t['t']); U.append(c.reshape(4, 2))
    if len(X) < 3: continue
    data.append((f, p, np.vstack(X), np.vstack(U)))
c0 = W.cams['gripper']; R0, t0, K, D = c0['R'].copy(), c0['t'].copy(), c0['K'], c0['dist']
MODE = sys.argv[1] if len(sys.argv) > 1 else 'mount+dq'

def campose(x, p):
    Rd = cv2.Rodrigues(np.radians(x[:3]).reshape(3, 1))[0]
    Rc, tc = Rd @ R0, Rd @ t0 + x[3:6]
    dq = np.array(p['slack'] or [0] * 5, float)
    if MODE.endswith('dq'): dq = dq + np.r_[x[6:10], 0.0]
    if MODE.endswith('dqs'): dq = dq * (1 + x[10]) + np.r_[x[6:10], 0.0]
    Rp, op = W.frame('G', p['joints'], p['base'], base_offset=p['base_offset'] or 0.0, dq=dq)
    R = Rc @ Rp.T
    return R, tc - R @ op

def res_img(x, d):
    f, p, X, U = d
    R, t = campose(x, p)
    return (project(X @ R.T + t, K, D) - U).ravel()

def fit(ds):
    n = {'mount': 6, 'mount+dq': 10, 'mount+dqs': 11}[MODE]
    reg = lambda x: x * np.r_[[0.3] * 3, [0.05] * 3, [0.3] * (n - 6)]   # weak prior toward the model
    return _robust_fit(lambda x: np.concatenate([res_img(x, d) for d in ds] + [reg(x)]), np.zeros(n), iters=60)

def xy_err(x, d, uv=(576, 380)):
    f, p, X, U = d
    # truth: PnP pose from this picture's tags; model: corrected pose. Compare table points at block-top height.
    R, t = campose(x, p)
    ok, rv, tv = cv2.solvePnP(X, U, K, D, cv2.Rodrigues(R)[0], t.reshape(3, 1).copy(), True)
    Rt, tt = cv2.Rodrigues(rv)[0], tv.ravel()
    def hit(R, t):
        nn = cv2.undistortPoints(np.array([[uv]], np.float64), K, D).ravel()
        dd = R.T @ np.array([nn[0], nn[1], 1.0]); o = -R.T @ t
        z = T.z(o[0], o[1]) + fb.HEIGHT; s = (z - o[2]) / dd[2]; return (o + s * dd)[:2]
    return np.linalg.norm(hit(R, t) - hit(Rt, tt))

base = [xy_err(np.zeros(11), d) for d in data]
xall = fit(data)
print(MODE, 'params', np.round(xall, 2))
loo = []
for i in range(len(data)):
    x = fit(data[:i] + data[i + 1:])
    loo.append(xy_err(x, data[i]))
for d, b, l in zip(data, base, loo):
    print(d[0][-24:], 'model %.1f mm -> LOO corrected %.1f mm' % (b, l))
print('mean model %.2f  max %.2f | LOO mean %.2f max %.2f' % (np.mean(base), np.max(base), np.mean(loo), np.max(loo)))
