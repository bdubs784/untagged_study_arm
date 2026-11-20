import cv2,numpy as np,json,sys
sys.path.insert(0,'vendor'); from world import World
W=World('vendor/world.json')
det=cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11),cv2.aruco.DetectorParameters())
for f in sys.argv[1:]:
  im=cv2.imread(f); g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY); cam=f.split('_')[-1][:-4]
  p=json.load(open(f[:-4]+'.json'))['pose']
  c,ids,_=det.detectMarkers(g)
  if ids is None: print(f,'none'); continue
  for mode,kw in [('raw',{}),('slack',dict(base_offset=p['base_offset'],dq=p['slack']))]:
    errs=[]
    for cc,i in zip(c,ids.ravel()):
      i=int(i)
      if i not in W.tags or W.tags[i]['part']!=0: continue
      pr=W.predict_tag(i,cam,p['joints'],p['base'],**kw)
      errs.append((pr-cc.reshape(4,2)).mean(0))
    e=np.array(errs).reshape(-1,2)
    if not len(e): print(f,mode,"no table tags"); continue
    print(f.split('/')[-1],mode,len(e),'mean dxdy',e.mean(0).round(1),'rms',np.sqrt((e**2).sum(1).mean()).round(1))
