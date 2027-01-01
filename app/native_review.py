"""Local visual readback of a single title trim and a replacement in the 15s test layout."""
from verify_native import *
from handoff import call
from decision import suggest
def read_delay(screenshot):
 im=np.asarray(Image.open(screenshot).convert('RGB')).astype(float)
 if im.shape[:2]!=(1392,2560):raise ValueError('时间线布局未校准')
 r,g,b=im[1006].T
 xs=np.where((r>100)&(r>g*1.4)&(r>b*1.4)&(np.arange(len(r))>175))[0]
 groups=[v for v in np.split(xs,np.where(np.diff(xs)>8)[0]+1) if len(v)>40]
 # Determine boundaries from the five caption cells, ignoring text holes.
 print('caption pixels',xs.min(),xs.max(),[(x.min(),x.max()) for x in groups])
 if not 2295<xs.max()<2315 or not 180<xs.min()<500:raise ValueError('字幕轨范围不符')
 return round((xs.min()-183)*450/(xs.max()-183))
def thumbs(path,start):
 data=ffread(path,'-ss',str(start),'-t','3','-vf','fps=30,scale=160:90','-pix_fmt','gray','-f','rawvideo')
 return np.frombuffer(data,np.uint8).reshape(-1,90,160)[:90,4:68,4:-4].astype(float)
def check(key,rev,shot,folder,before,after):
 d=call('read',key=key)
 if rev!=d['rev']:raise ValueError('原计划版本变化')
 s=d['plan'];choice=suggest(s,shot)
 a=next(a for a in s['assets'] if a['id']==choice['assetId'])
 metric=json.loads((folder/'result.json').read_text())
 ds=[read_delay(folder.parent/f) for f in ('reopen9.jpg','final9.jpg')]
 if ds[0]!=ds[1] or ds[0]!=metric['captionFirst']:raise ValueError('时间线和成片字幕不一致')
 x=thumbs(a['path'],choice['start']);y=thumbs(after,12)
 errors=np.abs(x-y).mean((1,2))
 print('source error',len(errors),errors.mean(),np.quantile(errors,.95),errors.max())
 if len(errors)!=90 or np.quantile(errors,.95)>15:raise ValueError('尾镜原片不符')
 if metric['firstLarge']!=360 or metric['changedFrames']!=90 or metric['count']!=450 or metric['preMax']>1 or metric['black']:raise ValueError('改动超出计划')
 if len(s['shots'])!=5 or s['shots'][-1]['id']!=shot or any(v['duration']!=3 for v in s['shots']):raise ValueError('非本轮布局')
 return dict(key=key,rev=rev,choice=choice,delay=ds[0],before=before.name,after=after.name,frames=450,first=360,sourceError=float(errors.mean()),draft=before.stem)
if __name__=='__main__':
 key,rev,shot=sys.argv[1:4];folder,before,after=map(Path,sys.argv[4:7])
 run(before,after,folder)
 record=check(key,rev,shot,folder,before,after)
 print(record)
 payload=json.dumps(record,ensure_ascii=False,indent=2)
 (folder/'verified.json').write_text(payload,'utf8')
 if '--apply' in sys.argv:
  dest=root/'.stories'/'.aicut'/key/'checks'
  dest.mkdir(exist_ok=True)
  (dest/(rev+'.json')).write_text(payload,'utf8')
  print(call('verified',key=key,rev=rev)['rev'])


