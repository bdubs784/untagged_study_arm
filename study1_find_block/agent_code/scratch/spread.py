import sys, json, glob, cv2, numpy as np
sys.path.insert(0, 'vendor'); sys.path.insert(0, 'untagged')
from world import World; import find_block as fb
W = World('vendor/world.json')
groups = {'A1': ['20261116_124118', '20261116_124146'], 'A2': ['20261116_124132'],
          'B1': ['20261116_130719', '20261116_130729', '20261116_130739'], 'B2': ['20261116_130756', '20261116_130806', '20261116_130816']}
for mode in sys.argv[1:]:

    fb.USE_ECC = mode != 'model'
    if mode.startswith('sig'): fb.ECC_CENTRE_SIGMA = float(mode[3:]) if mode[3:] != 'None' else None
    out = []
    for gname, stamps in groups.items():
        P = []
        for st in stamps:
            f = glob.glob('data/' + st + '*gripper.jpg')[0]
            r = fb.find_block({'gripper': cv2.imread(f)}, json.load(open(f[:-4] + '.json'))['pose'], W)
            if r: P.append(r['xyz'][:2])
        P = np.array(P)
        out.append('%s %s' % (gname, ' '.join('(%.1f,%.1f)' % tuple(q) for q in P)) + ('  spread %.1f' % np.max(np.linalg.norm(P - P.mean(0), axis=1)) if len(P) > 1 else ''))
    print(mode, '|', ' | '.join(out))
