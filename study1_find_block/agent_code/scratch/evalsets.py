import sys, json, glob, time, cv2, numpy as np
sys.path.insert(0, 'vendor'); sys.path.insert(0, 'untagged')
from world import World; import find_block as fb
cv2.setNumThreads(1)
W = World('vendor/world.json')
def gt_of(st):
    if st < '20261116_1239': return None
    spec = ((123, 0), (128, 45), (117, 0)) if st < '20261116_1300' else ((474, 0), (129, 0), (106, 45))
    return [(W.tags[t]['t'][0], W.tags[t]['t'][1], np.degrees(np.arctan2(W.tags[t]['R'][1, 0], W.tags[t]['R'][0, 0])) + d) for t, d in spec]
def secs(f):
    b = f.split('/')[-1]; hh, mm, ss, ms = int(b[9:11]), int(b[11:13]), int(b[13:15]), int(b[16:19]); return hh * 3600 + mm * 60 + ss + ms / 1000
allf = sorted(glob.glob('data/2026*.jpg'))
sets = {}
for g in [f for f in allf if 'gripper' in f]:
    sets[g.split('/')[-1][:15]] = [f for f in allf if abs(secs(f) - secs(g)) < 1.5]
stamps = sorted(sets)
worst = {}
for st in stamps:
    G = gt_of(st)
    if G is None: continue
    fs = sets[st]
    ims = {f.split('_')[-1][:-4]: cv2.imread(f) for f in fs}
    pose = json.load(open(glob.glob('data/' + st + '*gripper.json')[0]))['pose']
    hover = pose['joints'][0] != 51.0
    line = st + (' hover' if hover else ' look ')
    for name, sub in (('towers', ['torre', 'webcam']), ('gripper', ['gripper']), ('all', ['torre', 'webcam', 'gripper'])):
        I = {k: ims[k] for k in sub if k in ims}
        t = time.time(); r = fb.find_block(I, pose, W); dt = time.time() - t
        if r is None:
            line += ' | %s: None %.2fs' % (name, dt); continue
        k = min(range(3), key=lambda k: np.hypot(r['xyz'][0] - G[k][0], r['xyz'][1] - G[k][1]))
        e = np.hypot(r['xyz'][0] - G[k][0], r['xyz'][1] - G[k][1]); dy = (r['yaw_deg'] - G[k][2] + 45) % 90 - 45
        line += ' | %s: b%d %.1fmm %+.1f° %s %.2fs' % (name, k + 1, e, dy, ''.join(c[0] for c in r['cams']), dt)
        worst.setdefault(name + (' hover' if hover else ' look'), []).append((e, abs(dy)))
    print(line)
for k, v in worst.items():
    v = np.array(v); print(k, 'n=%d  err max %.1f mean %.1f | yaw max %.1f mean %.1f' % (len(v), v[:, 0].max(), v[:, 0].mean(), v[:, 1].max(), v[:, 1].mean()))
