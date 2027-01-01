from visual import *
from concurrent.futures import ThreadPoolExecutor
def audit(s,i):
 v=s['shots'][i]
 assets={a['id']:a for a in s['assets']}
 q=words(w,[v['text']])[0]
 n=round(v['duration']*30)
 def sample(item):
  a=assets[item['id']]
  if stamp(a['path'])!=a['stamp']:raise ValueError('原片已变动')
  start=round(item['start']*30)
  if start<0 or n<1 or start+n>int(a['duration']*30):return
  frames=[start+round((n-1)*r) for r in (.08,.5,.92)]
  k=cache/(key(Path(a['path']))+'_'+str(start)+'_'+str(n)+'.npy')
  if k.exists():x=np.load(k,allow_pickle=False)
  else:
   samples=[]
   for f in frames:
    data=extract(w,'-ss',f/30,'-i',a['path'],'-frames:v',1,'-vf','scale=224:224:force_original_aspect_ratio=increase,crop=224:224','-pix_fmt','rgb24','-f','rawvideo','-').stdout
    if len(data)!=224*224*3:return
    rgb=np.frombuffer(data,np.uint8).reshape(224,224,3)/255
    samples.append(((rgb-[.48145466,.4578275,.40821073])/[.26862954,.26130258,.27577711]).transpose(2,0,1))
   x=infer(w,'vision',dict(pixel_values=np.array(samples,np.float32)))
   np.save(k,x)
  scores=x@q
  repeats=[(j,b) for j,b in enumerate(s['shots']) if j!=i and b['assetId']==a['id']]
  overlap=any(max(round(b['start']*30),start)<min(round((b['start']+b['duration'])*30),start+n) for j,b in repeats)
  adjacent=any(abs(i-j)==1 for j,b in repeats)
  rank=float(.7*scores.mean()+.3*scores.min())-.08*overlap-.025*adjacent
  return dict(id=a['id'],frames=frames,start=start/30,score=round(rank,4),similarity=[round(float(z),3) for z in scores],warning='源区间重叠' if overlap else '相邻镜重复原片' if adjacent else '同源不同段' if repeats else '独立原片')
 rows=[sample(r) for r in v.get('ranking',[])[:6] if r['id'] in assets and assets[r['id']]['type']=='video']
 return sorted(filter(None,rows),key=lambda x:-x['score'])
