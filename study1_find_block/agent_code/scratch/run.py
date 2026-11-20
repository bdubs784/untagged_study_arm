import sys, json, time, cv2, numpy as np
sys.path.insert(0, 'vendor'); sys.path.insert(0, 'untagged')
from world import World
import find_block as fb
W = World('vendor/world.json')
for f in sys.argv[1:]:
    im = cv2.imread(f); p = json.load(open(f[:-4] + '.json'))['pose']; cam = f.split('_')[-1][:-4]
    t = time.time(); found = fb.detect({cam: im}, p, W); dt = time.time() - t
    res = fb.find_block({cam: im}, p, W)
    print(f.split('/')[-1], '%.2fs' % dt, 'RESULT', res and (np.round(res['xyz'], 1).tolist(), round(res['yaw_deg'], 1)))
    C = fb.Cam(W, cam, p, im.shape); T = fb.Table(W)
    if fb.USE_TAGS: C.refine_from_tags(W, cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)); print("   tags", C.n_tags, "rms", C.tag_rms0 and round(C.tag_rms0,1), "->", C.tag_rms and round(C.tag_rms,1), "delta", None if not C.n_tags else (np.degrees(C.tag_delta[:3]).round(2).tolist(), C.tag_delta[3:].round(1).tolist()))
    for d in found:
        x, y, z = d['xyz']
        print('   %7.1f %7.1f yaw %6.1f fill %.2f leak %.2f seen %.2f clear %.2f edge %.1f coarse %.2f px %.0f' % (x, y, d['yaw'], d['fill'], d['leak'], d['seen'], d['clear'], d['edge'], d['coarse'], d['px']))
        uv, _ = C.proj(fb.box_corners(x, y, d['yaw'], z))
        good = fb.good_fit(d)
        col = (0, 255, 0) if good else (0, 0, 255)
        for a, b in [(0,1),(1,2),(2,3),(3,0),(4,5),(5,6),(6,7),(7,4),(0,4),(1,5),(2,6),(3,7)]:
            cv2.line(im, tuple(uv[a].astype(int)), tuple(uv[b].astype(int)), col, 2)
        cv2.putText(im, '%.0f,%.0f' % (x, y), tuple(uv[0].astype(int)), 0, 1, col, 2)
    cv2.imwrite('untagged/scratch/fit_' + f.split('/')[-1], cv2.resize(im, None, fx=0.6, fy=0.6))
