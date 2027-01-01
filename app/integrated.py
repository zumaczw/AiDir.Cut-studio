"""Local project versions, delivery comparison and non-destructive legacy import."""
from auto6 import DB,read,save,version,root,stamp
from publish import drafts
from writer import layer_frames
from pathlib import Path
import json,http.client,time,re

def library(b):
 files={f.stem:f for f in (DB/'projects').glob('*.json')}
 if not b.get('uid'):
  return dict(items=[dict(id=k,name=s['name'],count=len(s['shots']),key=s.get('slateProject'),rev=version(s)) for k,f in files.items() if (s:=read(f)).get('shots')])
 s=read(files[b['uid']])
 if version(s)!=b['rev']:raise ValueError('旧计划已改变，请刷新')
 folder=root/'.stories'/'.aicut'
 folder.mkdir(exist_ok=True)
 journal=folder/('import-'+version(s)+'.json')
 if journal.exists():
  data=read(journal)
  if not data.get('key'):raise ValueError('上次导入状态未确认，请检查作品库')
  return data
 for v in s['shots']:
  v.setdefault('zoom',1);v.setdefault('caption',v['text']);v.setdefault('captionY',-.7)
  v.setdefault('ranking',[]);v.setdefault('scene','现场纪实')
  v.setdefault('locked',False)
 validate(s)
 title='迁入 · '+s['name']
 payload=dict(title=title,aspect_ratio='16:9',director_plan_markdown='# '+title+'\n'+(s.get('script') or '\n'.join(v['text'] for v in s['shots'])),narration_languages=['zh'],local_cut=dict(shots=s['shots'],assets=[dict(name=a['name'],id=a['id']) for a in s['assets']]))
 save(journal,dict(pending=True))
 import os
 conn=http.client.HTTPConnection('127.0.0.1',int(os.environ.get('AIDIR_PORT','18842'))-1,timeout=45)
 conn.request('POST','/api/projects',json.dumps(payload).encode(),{'Content-Type':'application/json'})
 res=conn.getresponse();obj=json.loads(res.read());conn.close()
 if res.status!=201:
  journal.unlink()
  raise ValueError(str(obj.get('error')))
 key=obj['project']['id']
 doc=read(next((root/'.stories').glob('*'+key+'/project.json')))
 shots=[x for scene in doc['structured_director']['director_script']['scenes'] for x in scene['shots']]
 for v,x in zip(s['shots'],shots,strict=True):v['slateId']=x['id']
 s.update(name=title,slateProject=key,revision=doc['revision'],legacyVersion=b['rev'],legacyName=s['name'])
 (folder/key).mkdir(exist_ok=True)
 save(folder/key/'cut.json',s)
 save(journal,dict(key=key))
 return dict(key=key)

def validate(s):
 import desk_captions
 desk_captions.validate(s)
 import edit_grid
 edit_grid.validate(s)
 assets={a['id']:a for a in s['assets']}
 used={};total=0
 for v in s['shots']:
  a=assets[v['assetId']]
  start,n=[round(v[k]*30) for k in ('start','duration')]
  speed=float(v.get('speed22',1))
  if not .25<=speed<=4:raise ValueError('变速超出范围')
  if not 1<=n:raise ValueError('无效片段时长')
  n=round(n*speed)
  if a['type']=='audio' or n<1 or start<0 or (a['type']=='video' and start+n>int(a['duration']*30+.001)):raise ValueError(v['id']+' 超出原片')
  import post_tools
  source_n=n;n=round(v['duration']*30)
  post_tools.validate(v,n)
  if not 0<=v.get('captionDelayFrames',0)<n:raise ValueError('字幕延迟越界')
  if a['type']=='video':
   ranges=used.setdefault(a['id'],[])
   if any(start<y and start+source_n>x for x,y in ranges):raise ValueError(v['id']+' 原片重叠')
   ranges.append((start,start+source_n))
  total+=n
 for k in ('sfx','overlay'):
  if s.get(k):
   a=assets[s[k]['assetId']]
   if (a['type']=='audio')!=(k=='sfx'):raise ValueError('轨道类型错误')
   layer_frames(s[k],total,a,k)
 for k in ('musicId','voiceId'):
  if s.get(k) and assets[s[k]]['type']!='audio':raise ValueError('音轨类型错误')
 mix=s.get('mix') or {}
 for k in ('music','fx','inSec','outSec'):
  if not 0<=float(mix.get(k,0))<=150:raise ValueError('混音参数越界')
 duration=min(total/30,assets[s['musicId']]['duration']) if s.get('musicId') else total/30
 if sum(mix.get(k,0) for k in ('inSec','outSec'))>duration:raise ValueError('淡入淡出越界')
 for a in assets.values():
  if stamp(a['path'])!=a['stamp']:raise ValueError('原素材已变化 '+a['name'])

def apply(s,b):
 for row in b.get('shots',[]):
  v=next(x for x in s['shots'] if x['id']==row['id'])
  if v['locked']:raise ValueError(v['id']+' 已锁定')
  if 'assetId' in row:v['assetId']=row['assetId']
  for k in ('start','duration'):
   if k in row:v[k]=round(float(row[k])*30)/30
  if 'delay' in row:v['captionDelayFrames']=int(row['delay'])
  if 'reason' in row:v['visionReason']=str(row['reason'])[:300]
  if 'brief' in row:v['visualBrief']=str(row['brief'])[:300]
  if 'zoom' in row:
   v['zoom']=float(row['zoom'])
   if not 1<=v['zoom']<=1.5:raise ValueError('缩放越界')
  if b['op']=='direct':v['decisionSource']='Agent'
  else:v['decisionSource']='手动'
 for k in ('overlay','sfx'):
  if k in b:
   x=b[k]
   s[k]=dict(assetId=x['assetId'],**{f:round(float(x[f])*30)/30 for f in ('start','duration','inSec')}) if x else None
 for k in ('musicId','voiceId'):
  if k in b:s[k]=b[k]
 if 'mix' in b:s['mix']={k:float(b['mix'][k]) for k in ('music','fx','inSec','outSec')}
 if b.get('notes'):
  allowed={a['id'] for a in s['assets']}
  s.setdefault('notes',{}).update({k:str(v)[:250] for k,v in b['notes'].items() if k in allowed})
 validate(s)

def history(p):
 return [dict(id=f.stem,**read(f)['meta']) for f in sorted(p.parent.glob('versions/*.json'),key=lambda x:-x.stat().st_mtime_ns)[:40]]
def checkpoint(p,s,op):
 d=p.parent/'versions';d.mkdir(exist_ok=True)
 save(d/(version(s)+'.json'),dict(meta=dict(date=time.strftime('%m-%d %H:%M:%S'),op=op),plan=s))
def legacy_drafts(s):
 if not s.get('legacyVersion'):return []
 name=s.get('legacyName') or s['name'].removeprefix('迁入 · ')
 return [f.name for f in drafts.iterdir() if f.name.startswith(name+'_') and re.fullmatch('[a-f0-9]{8}',f.name[len(name)+1:]) and (DB/'builds'/f.name/'draft_content.json').is_file()]
def compare(receipt):
 name=read(receipt)['name']
 return compare_name(name)
def compare_name(name):
 original=read(DB/'builds'/name/'draft_content.json')
 f=drafts/name/'draft_content.json'
 try:current=read(f)
 except (ValueError,UnicodeError):return dict(changed=True,unreadable=True,changes=[],materials=None,tracks=None)
 return differences(original,current)

def differences(original,current):
 def index(doc):
  out={}
  for t in doc['tracks']:
   for i,x in enumerate(t['segments']):
    out[x['id']]=(t['name'],i+1,x)
  return out
 a=index(original);b=index(current)
 changes=[]
 for k in sorted(a.keys()|b.keys()):
  if a.get(k)==b.get(k):continue
  track,num,x=a.get(k) or b[k]
  label=track+' #'+str(num)
  if k not in a or k not in b:
   changes.append(label+(' 新增' if k in b else ' 移除'));continue
  y=b[k][2]
  fields=[]
  if a[k][:2]!=b[k][:2]:fields.append('位置')
  for key,title in [('target_timerange','时间线'),('source_timerange','源区间')]:
   if x.get(key)!=y.get(key):
    for prop,desc in [('start','起点'),('duration','时长')]:
     left=(x.get(key) or {}).get(prop,0);right=(y.get(key) or {}).get(prop,0)
     if left!=right:fields.append(f'{title}{desc} {round(left*.00003)}→{round(right*.00003)} 帧')
  for key,title in [('clip','变换'),('volume','音量'),('common_keyframes','关键帧'),('material_id','素材')]:
   if x.get(key)!=y.get(key):fields.append(title)
  changes.append(label+' '+('、'.join(fields) or '片段属性'))
 return dict(changes=changes,materials=version(original['materials'])!=version(current['materials']),tracks=len(current['tracks']),changed=version(original)!=version(current))


