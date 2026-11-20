import sys, json, glob, time, cv2, numpy as np
sys.path.insert(0, 'vendor'); sys.path.insert(0, 'untagged')
from world import World
import find_block as fb
cv2.setNumThreads(1)
W = World('vendor/world.json')
import os
LAYOUT = os.environ.get('LAYOUT', 'A')
SPEC = {'A': ((123, 1, 0), (128, 2, 45), (117, 3, 0)), 'B': ((474, 1, 0), (129, 2, 0), (106, 3, 45))}[LAYOUT]
GT = {}
for t, k, turn in SPEC:
    g = W.tags[t]; GT[k] = (g['t'][0], g['t'][1], np.degrees(np.arctan2(g['R'][1, 0], g['R'][0, 0])) + turn)
def match(xyz, yaw):
    k = min(GT, key=lambda k: np.hypot(xyz[0] - GT[k][0], xyz[1] - GT[k][1]))
    d = np.hypot(xyz[0] - GT[k][0], xyz[1] - GT[k][1]); dy = (yaw - GT[k][2] + 45) % 90 - 45
    return k, d, dy
files = sorted(sum([glob.glob(a) for a in sys.argv[1:]], []))
for f in files:
    im = cv2.imread(f); p = json.load(open(f[:-4] + '.json'))['pose']; cam = f.split('_')[-1][:-4]
    t = time.time(); found = fb.detect({cam: im}, p, W); dt = time.time() - t
    res = fb.find_block({cam: im}, p, W)
    s = f.split('/')[-1] + ' %.2fs' % dt
    for d in found:
        if not fb.good_fit(d): continue
        k, e, dy = match(d['xyz'], d['yaw'])
        s += '\n   blk%d err %5.1fmm yaw %+5.1f  (%.1f,%.1f) clear %.2f edge %.1f' % (k, e, dy, d['xyz'][0], d['xyz'][1], d['clear'], d['edge'])
    if res:
        k, e, dy = match(res['xyz'], res['yaw_deg']); s += '\n   => RESULT blk%d err %.1fmm yaw %+.1f z %.1f' % (k, e, dy, res['xyz'][2])
    print(s)
