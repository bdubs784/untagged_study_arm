import sys, json, cv2, numpy as np
sys.path.insert(0, 'vendor'); sys.path.insert(0, 'untagged')
from world import World, PARTS
import find_block as fb
W = World('vendor/world.json')
CAPS = [  # part, p0, p1, radius (mm)
    ('T', (0, 0, -60), (0, 0, 40), 75),
    ('U', (-30, 0, 0), (125, 0, 0), 50),
    ('F', (-10, -10, 15), (100, -10, 15), 50),
    ('H', (0, -10, 0), (40, -70, 0), 45),
    ('G', (0, -10, 0), (200, -16, 0), 50),
    ('G', (60, -10, 40), (110, -12, 110), 40),
]
def draw(f):
    im = cv2.imread(f); p = json.load(open(f[:-4] + '.json'))['pose']; cam = f.split('_')[-1][:-4]
    C = fb.Cam(W, cam, p, im.shape)
    kw = dict(base_offset=p['base_offset'], dq=p['slack'])
    parts = W.parts(p['joints'], p['base'], **kw)
    for part, a, b, r in CAPS:
        R, o = parts[PARTS.index(part)]
        for s in np.linspace(0, 1, 12):
            q = R @ (np.array(a) + s * (np.array(b) - np.array(a))) + o
            uv, z = C.proj(q[None])
            if uv[0, 0] < -1e5: continue
            rad = C.K[0, 0] * r / z[0]
            cv2.circle(im, tuple(uv[0].astype(int)), int(rad), (255, 0, 255), 2)
    cv2.imwrite('untagged/scratch/arm_' + f.split('/')[-1], cv2.resize(im, None, fx=0.5, fy=0.5))
for f in sys.argv[1:]: draw(f)
