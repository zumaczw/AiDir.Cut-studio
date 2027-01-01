from core import *
import ctypes as c,ctypes.wintypes as w
from PIL import ImageGrab,Image
import numpy as np
u=c.windll.user32
u.SetProcessDPIAware()
def require(ok,reason):
 if not ok:raise RuntimeError(reason)
def apply(h):
 p=DB/'pending42.json';job=read(p);base=read(DB/'bound42.json')
 meta=read(DB/'m3.json')
 live=Path(meta['path'])/'draft_content.json'
 require(job['status']=='pending' and job['draft']==meta['name'] and sha(live)==job['digest'],'draft changed')
 require(base['shots']==read(project(job['project']))['shots'],'plan changed')
 i=job['index'];v=base['shots'][i]
 require(not v['locked'] and v['assetId']==job['old'] and v['id']==job['shot'],'locked or stale')
 a=next(t for t in base['assets'] if t['id']==job['uid'])
 require(stamp(a['path'])==a['stamp'],'media changed')
 doc=read(DB/'builds'/job['draft']/'draft_content.json')
 j=[Path(m['path']) for m in doc['materials']['videos']].index(Path(a['path']))
 require(j<9 and i<8 and all(x['duration']==2.5 for x in base['shots']),'layout unsupported')
 u.SetForegroundWindow(h);time.sleep(.6)
 r=w.RECT();u.GetWindowRect(h,c.byref(r))
 bounds=(r.left,r.top,r.right,r.bottom)
 require(u.GetForegroundWindow()==h and bounds==(-11,-11,3851,2099),'window')
 im=ImageGrab.grab(bbox=bounds,all_screens=True).resize((1931,1055))
 im.thumbnail((960,600))
 prior=Image.open(DB/'after4.png')
 for region in [(424,3,500,14),(46,58,294,138),(71,375,790,477)]:
  err=np.abs(np.array(im.crop(region),float)-np.array(prior.crop(region),float)).mean()
  print('layout',err)
  require(err<2,'unexpected layout')
 x0,y0=round((69+50.5*(j%5))*4.023)-11,round((74+42*(j//5))*4.023)-11
 x1,y1=round((71+99*(i+.5))*4.023)-11,1679
 u.SetCursorPos(x0,y0);time.sleep(.35)
 require(u.GetForegroundWindow()==h,'focus')
 job['status']='review';save(p,job)
 u.mouse_event(2,0,0,0,0)
 try:
  for t in range(1,51):
   u.SetCursorPos(round(x0+(x1-x0)*t/50),round(y0+(y1-y0)*t/50));time.sleep(.02)
  time.sleep(.6)
 finally:u.mouse_event(4,0,0,0,0)
 time.sleep(1)
