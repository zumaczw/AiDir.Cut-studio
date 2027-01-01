from core import *
import numpy as np
w=types.SimpleNamespace(tools=Path(os.environ.get('AIDIR_TOOLS',ROOT/'.director-tools')))
cache=DB/'vision'
cache.mkdir(exist_ok=True)
def check(x,msg):
 if not x:raise ValueError(msg)
def extract(w,*args):
 return subprocess.run([str(ff),'-v','error','-threads','2',*map(str,args)],capture_output=True,timeout=30)
infer=fn('studio','infer',models={},np=np,sys=sys)
words=fn('studio','words',infer=infer,np=np,re=re,check=check)
features=fn('studio','features',index_dir=lambda w:cache,sound=types.SimpleNamespace(ff=extract),infer=infer,np=np,check=check)
key=fn('studio','media_key',hashlib=hashlib)
def recommend(s):
 shots=s['shots']
 check(shots,'请先拆镜')
 q=words(w,[v['text'] for v in shots])
 pool=[]
 for a in s['assets']:
  if a['type']=='audio':continue
  f=Path(a['path'])
  check(stamp(f)==a['stamp'],'源文件已变动，请重新扫描')
  k=key(f)
  old=ROOT/'.director-projects/index-v2'/(k+'.npz')
  if old.exists():
   with np.load(old,allow_pickle=False) as db:t,x=db['time'],db['feats']
  else:t,x=features(w,f,k,a['duration'] if a['type']=='video' else 0)
  pool.append((a,t,q@x.T))
 used={v['assetId'] for v in shots if v['locked']}
 for i,v in enumerate(shots):
  if v['locked']:continue
  n=round(v['duration']*30)
  opts=[]
  for a,t,m in pool:
   end=int(a['duration']*30)-n
   if a['type']=='video' and end<0:continue
   j=int(m[i].argmax());score=float(m[i,j])
   start=max(0,min(end,round(t[j]*30-n/2))) if a['type']=='video' else 0
   opts.append(dict(id=a['id'],score=round(score,5),start=start/30,at=float(t[j])))
  opts.sort(key=lambda r:r['score']-.035*(r['id'] in used),reverse=True)
  check(opts,'没有足够长的候选 '+v['id'])
  best=opts[0];used.add(best['id'])
  v.update(assetId=best['id'],start=best['start'],candidates=[o['id'] for o in opts[:6]],ranking=opts[:6],visionReason='中文 CLIP · 相似度 %.3f · 命中 %.2fs'%(best['score'],best['at']))
 return s
