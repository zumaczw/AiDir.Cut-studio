from pathlib import Path
import sys,subprocess,json,os,uuid,http.client
root=Path(__file__).resolve().parent
studio=root.parent/'AI-Cut-Director-Studio'
sys.path.insert(0,str(studio))
from core import DB,project,read,save,stamp,sha,ident
from visual import recommend
from review31 import audit
jobs=root/'wip'/'decisions'
jobs.mkdir(exist_ok=True,parents=True)
def version(s):return ident(json.dumps(s,sort_keys=True))
def local_cut():
 from publish import generate
 key=project(read(DB/'active.json'));s=read(key);before=version(s)
 if not s['shots'] or not any(not v['locked'] for v in s['shots']):raise ValueError('请先拆镜，并保留待选镜头')
 recommend(s)
 for i,v in enumerate(s['shots']):
  if v['locked']:continue
  opts=[o for o in audit(s,i) if o['warning']!='源区间重叠']
  if not opts:raise ValueError(v['id']+' 没有不重叠的候选，请补素材')
  best=opts[0]
  v.update(assetId=best['id'],start=best['start'],ranking=opts,candidates=[x['id'] for x in opts],visionReason='本地三帧复核 %.3f'%best['score'])
 if version(read(key))!=before or project(read(DB/'active.json'))!=key:raise ValueError('计划已变更')
 s['name']=s['name'][:30]+' 本地粗剪 '+uuid.uuid4().hex[:6]
 result=generate(s)
 save(project(s['name']),s)
 return result

