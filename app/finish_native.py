"""Join a native export pair with a local project after full-frame and visible-track checks."""
from native_review import *
from timeline_capture import measure
def confirm(key,folder,before,after,screen,repeat):
 current=call('read',key=key)
 s=current['plan'];rev=current['rev']
 if s.get('nativeReview',{}).get('after')==after.name:return current
 if not current['delivery'] or current['delivery']['name']!=before.stem or after.stem!=before.stem+'(1)':raise ValueError('非对应工程导出')
 ledger=folder/'result.json'
 if not ledger.exists() or ledger.stat().st_mtime<max(before.stat().st_mtime,after.stat().st_mtime):run(before,after,folder)
 record=check_layout(s,key,rev,folder,before,after,screen,repeat)
 dest=root/'.stories'/'.aicut'/key/'checks';dest.mkdir(exist_ok=True)
 (dest/(rev+'.json')).write_text(json.dumps(record,ensure_ascii=False,indent=2),'utf8')
 return call('verified',key=key,rev=rev)
def check_layout(s,key,rev,folder,before,after,screen,repeat):
 metric=json.loads((folder/'result.json').read_text())
 if (metric['count'],metric['firstLarge'],metric['changedFrames'])!=(450,360,90) or metric['preMax']>1 or metric['audioCorr'][0]<.999 or metric['black']:raise ValueError('返修范围异常')
 draft=root.parent/'AI-Cut-Director-Studio/work/builds'/before.stem/'draft_content.json'
 doc=json.loads(draft.read_text('utf8'))
 expected={}
 for track in doc['tracks']:
  spans=[x['target_timerange'] for x in track['segments']]
  expected[track['name']]=[[round(v['start']*.00003),round((v['start']+v['duration'])*.00003)] for v in spans]
 expected['Sub'][0][0]=metric['captionFirst']
 tracks=measure(screen,450)
 for detected in (tracks,measure(repeat,450)):
  if set(detected)!=set(expected):raise ValueError('轨道集合有差异')
  for k,spans in expected.items():
   if len(spans)!=len(detected[k]) or np.max(np.abs(np.array(spans)-detected[k]))>1:raise ValueError('可见区间未通过 '+k)
 if tracks['Sub'][0][0]!=metric['captionFirst']:raise ValueError('首字幕与实际导出不符')
 choice=suggest(s,s['shots'][-1]['id'])
 a=next(a for a in s['assets'] if a['id']==choice['assetId'])
 errors=np.abs(thumbs(a['path'],choice['start'])-thumbs(after,12)).mean((1,2))
 if len(errors)!=90 or max(errors)>15:raise ValueError('替换镜头与原片不匹配')
 return dict(key=key,rev=rev,choice=choice,delay=metric['captionFirst'],before=before.name,after=after.name,frames=450,first=360,sourceError=float(errors.mean()),draft=before.stem,mode='native',visible=tracks,method='时间线测量 + 逐帧核验')
if __name__=='__main__':
 key=sys.argv[1];folder,before,after,screen,repeat=map(Path,sys.argv[2:])
 done=confirm(key,folder,before,after,screen,repeat)
 print(done['rev'],done['plan']['nativeReview'])
