import sys, json, glob, cv2, numpy as np
sys.path.insert(0, 'vendor')
from world import World, project
W = World('vendor/world.json')

def load(f):
    return cv2.imread(f), json.load(open(f[:-4] + '.json'))['pose']

def kw(p):
    return dict(base_offset=p.get('base_offset') or 0.0, dq=p.get('slack'))

def labmaps(im):
    lab = cv2.cvtColor(im, cv2.COLOR_BGR2Lab).astype(np.float32)
    L, a, b = lab[..., 0], lab[..., 1], lab[..., 2]
    sel = L > np.percentile(L, 90)
    return L, a - np.median(a[sel]), b - np.median(b[sel]), np.median(L[sel])

if __name__ == '__main__' and sys.argv[1] != 'heat':
    for f in sys.argv[1:]:
        im, p = load(f)
        cam = f.split('_')[-1][:-4]
        L, da, db, Lw = labmaps(im)
        # grid on table
        xs, ys = np.meshgrid(np.arange(-150, 600, 8.0), np.arange(-550, 550, 8.0))
        X = np.stack([xs.ravel(), ys.ravel()], 1)
        z = W.table_height(X[:, 0], X[:, 1]) + 50.8
        P = np.column_stack([X, z])
        R, t = W.camera_pose(cam, p['joints'], p['base'], **kw(p))
        pc = P @ R.T + t
        uv = project(pc, W.cams[cam]['K'], W.cams[cam]['dist'])
        h, w = L.shape
        ok = (pc[:, 2] > 50) & (uv[:, 0] >= 0) & (uv[:, 0] < w) & (uv[:, 1] >= 0) & (uv[:, 1] < h)
        print(cam, ok.sum())
        vis = im.copy()
        for (u, v) in uv[ok]:
            cv2.circle(vis, (int(u), int(v)), 1, (0, 255, 0), -1)
        cv2.imwrite('untagged/scratch/grid_' + f.split('/')[-1], cv2.resize(vis, None, fx=0.5, fy=0.5))

def cream(im):
    L, da, db, Lw = labmaps(im)
    s = np.clip((db - 3.0) / 4.0, 0, 1) * np.clip((24.0 - db) / 6.0, 0, 1)
    s *= np.clip((8.0 - np.abs(da - 1.5)) / 3.0, 0, 1)
    s *= np.clip((L / Lw - 0.45) / 0.15, 0, 1)
    return s.astype(np.float32)

def cmain(files):
    for f in files:
        im = cv2.imread(f)
        c = cream(im)
        c = cv2.blur(c, (5, 5))
        out = np.hstack([im, cv2.cvtColor((c * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)])
        cv2.imwrite('untagged/scratch/cream_' + f.split('/')[-1], cv2.resize(out, None, fx=0.4, fy=0.4))

def inner_pts():
    pts = []
    for z in (50.8, 38, 25, 12):
        for r, n in ((0, 1), (9, 6), (16, 8)):
            for k in range(n):
                a = 2 * np.pi * k / n
                pts.append((r * np.cos(a), r * np.sin(a), z - 50.8))
    return np.array(pts)

def heat(f):
    im = cv2.imread(f); p = json.load(open(f[:-4] + '.json'))['pose']
    cam = f.split('_')[-1][:-4]
    c = cv2.blur(cream(im), (3, 3))
    h, w = c.shape
    xs, ys = np.meshgrid(np.arange(-150, 650, 6.0), np.arange(-600, 600, 6.0))
    X = np.stack([xs.ravel(), ys.ravel()], 1)
    z = W.table_height(X[:, 0], X[:, 1]) + 50.8
    C = np.column_stack([X, z])
    Q = inner_pts()
    P = (C[:, None, :] + Q[None]).reshape(-1, 3)
    R, t = W.camera_pose(cam, p['joints'], p['base'], **kw(p))
    pc = P @ R.T + t
    uv = project(pc, W.cams[cam]['K'], W.cams[cam]['dist'])
    ok = (pc[:, 2] > 50) & (uv[:, 0] >= 0) & (uv[:, 0] < w - 1) & (uv[:, 1] >= 0) & (uv[:, 1] < h - 1)
    v = np.zeros(len(P)); ui = uv[ok].astype(int); v[ok] = c[ui[:, 1], ui[:, 0]]
    v = v.reshape(len(C), len(Q)); okc = ok.reshape(len(C), len(Q)).all(1)
    s = np.where(okc, v.mean(1), 0).reshape(xs.shape)
    return xs, ys, s

if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == 'heat':
    for f in sys.argv[2:]:
        xs, ys, s = heat(f)
        img = cv2.resize((s * 255).astype(np.uint8), None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST)
        cv2.imwrite('untagged/scratch/heat_' + f.split('/')[-1], img)
        m = s == cv2.dilate(s, np.ones((9, 9))); idx = np.argwhere(m & (s > 0.3)); print(f, [(xs[i,j], ys[i,j], round(s[i,j],2)) for i,j in idx])
