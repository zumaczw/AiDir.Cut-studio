from auto6 import *
from auto6 import jobs, root
from core import scan,media,empty,shot,ff
from publish import generate,drafts
import os,re,math,shutil
def files(paths):
 out=[]
 for item in paths.splitlines():
  if not item.strip():continue
  p=Path(item.strip().strip('"'))
  if not p.is_absolute() or not p.drive.endswith(':') or not p.exists():raise ValueError('需要有效的本机绝对路径 '+str(p))
  out.extend(sorted(q for q in p.rglob('*') if q.is_file()) if p.is_dir() else [p])
 return list(dict.fromkeys(out))
def source_files(b):
    from pathlib import Path

    paths = files(b["paths"])
    values = b.get("excludePaths") or []
    if not values:
        return paths
    if not isinstance(values, list) or len(values) > 500:
        raise ValueError("参考片排除列表无效")
    blocked = set()
    for text in values:
        if not isinstance(text, str):
            raise ValueError("请检查参考片原始路径")
        p = Path(text.strip().strip('"'))
        if not p.is_absolute() or not p.drive.endswith(":"):
            raise ValueError("参考片须使用本机绝对路径")
        blocked.add(p.resolve())
    paths = [p for p in paths if p.resolve() not in blocked]
    if not paths:
        raise ValueError("排除参考片及替换候选后没有原片，请补充可剪辑视频")
    return paths


def parse(script):
 scene='开场';rows=[]
 for line in script.splitlines():
  line=line.strip()
  if line.startswith('#'):
   scene=line.lstrip('# ').strip() or '现场';continue
  # The first visual can contain punctuation. Only another visual|line starts a new pair.
  head,sep,tail=line.partition('|')
  if sep:
   parts=re.split(r'[。！？](?=[^。！？|]+[|])',tail)
   parts[0]=head+sep+parts[0]
  else:
      parts=re.split('[。！？]',line)
  for part in parts:
   if not part.strip():continue
   visual,separator,caption=part.partition('|')
   if not visual.strip():raise ValueError('画面描述为空')
   rows.append((scene,visual.strip(),caption.strip() if separator else visual.strip()))
 if not rows:raise ValueError('请填写脚本')
 return rows
def boundaries(count,frames,reference):
 # Quantile-map the reference cut curve onto a different number of shots.
 cuts=[0,1] if not reference else [float(x) for x in json.loads(reference)]
 if len(cuts)<2 or cuts[0]!=0 or not all(math.isfinite(x) and x<y and y<=600 for x,y in zip(cuts,cuts[1:])):raise ValueError('参考片剪点无效')
 result=[0]
 for i in range(1,count):
  j,rem=divmod(i*(len(cuts)-1),count)
  t=cuts[j]+(cuts[j+1]-cuts[j])*rem/count
  n=round(frames*t/cuts[-1])
  result.append(max(result[-1]+1,min(n,frames-count+i)))
 return result+[frames]

def v1_pool(s,exclude=()):
 blocked=set(exclude)
 if s.get('overlay'):blocked.add(s['overlay']['assetId'])
 blocked.update(x['assetId'] for x in s.get('layers',[]) if x['track'].startswith('V'))
 # Keep title cards, overlays and stems available to the editor, outside automatic V1 ranking.
 pool=[a for a in s['assets'] if a['type']!='audio' and a['id'] not in blocked and not a.get('alphaTitle') and not re.search(
  r'花字|包装|角标|片尾定版|水印|字幕条|overlay|watermark|lower[-_ ]?third|alpha[-_ ]?title',Path(a['path']).stem,re.I)]
 if not pool:raise ValueError('未找到可用的主画面，请检查原片与包装分类')
 return dict(s,assets=pool)

def rank_shots(s,quick=False,exclude=()):
 s=v1_pool(s,exclude)
 recommend(s)
 used={}
 videos=[a for a in s['assets'] if a['type']=='video']
 # Reserve enough tail for a continuous single-camera recording.
 single=videos[0] if len(videos)==1 and len(s['shots'])>1 else None
 remain=sum(round(v['duration']*30) for v in s['shots'])
 limit=int(single['duration']*30+.001) if single else 0
 if remain>limit:single=None
 previous=0
 for i,v in enumerate(s['shots']):
  if single:
   hit=next((x for x in v['ranking'] if x['id']==single['id']),None)
   if hit:
    at=max(previous,min(round(hit['start']*30),limit-remain))
    hit.update(start=at/30,warning='')
    v.update(assetId=hit['id'],start=at/30)
    previous=at+round(v['duration']*30)
   remain-=round(v['duration']*30)
  opts=v['ranking'] if quick else audit(s,i)
  def free(o):
   return all(round(o['start']*30)>=round(end*30) or round((o['start']+v['duration'])*30)<=round(start*30) for start,end in used.get(o['id'],[]))
  if single:
   # The following rows have not yet been positioned, so use the assigned intervals.
   opts=[dict(o,warning='同源不同段') for o in opts if o['id']==single['id']]
  choices=[o for o in opts if free(o)]
  if not choices and not single:
   # A best-scoring frame may already be taken. Re-evaluate free intervals.
   alternatives=[]
   n=round(v['duration']*30)
   for a in videos:
    at=0
    gaps=[]
    limit=int(a['duration']*30)
    for start,end in sorted(used.get(a['id'],[]))+[(limit/30,limit/30)]:
     if round(start*30)-at>=n:gaps.append((round(start*30)-at,at))
     at=max(at,round(end*30))
    if gaps:
     length,begin=max(gaps)
     alternatives.append(dict(id=a['id'],start=(begin+(length-n)//2)/30))
   if alternatives:
    v['ranking']=alternatives
    opts=audit(s,i)
    choices=[o for o in opts if free(o)]
  if not choices:raise ValueError(v['id']+' 无可用不重复选段，请增加素材或缩短时长')
  hit=choices[0];used.setdefault(hit['id'],[]).append((hit['start'],hit['start']+v['duration']))
  v.update(assetId=hit['id'],start=hit['start'],ranking=opts,candidates=[o['id'] for o in opts],visionReason=('语义匹配 %.3f' if quick else '三帧综合分 %.3f')%hit['score'])

def produce(b,receipt=None):
 import core
 from desk_runtime import checkpoint
 report=checkpoint.get()
 core.probe=__import__('pathlib').Path(__import__('shutil').which('ffprobe') or 'ffprobe.exe')
 import studio22
 b=dict(b,target22=studio22.chat_target(b) if b.get('fromAgentChat') else b.get('target22') or studio22.target())
 title=b['title'].strip();rows=parse(b['script']);frames=round(float(b['seconds'])*30)
 if not title or not 1<=len(rows)<=200 or not len(rows)*30<=frames<=len(rows)*900:raise ValueError('需填写片名，每镜平均 1–30 秒，最多 200 镜')
 spans=boundaries(len(rows),frames,b.get('referenceCuts'))
 paths=source_files(b)
 for k in ['music','voice','fx','overlay']:
  if b.get(k):paths+=files(b[k])
 paths=list(dict.fromkeys(paths))
 signature=version(['studio-first-v2',b,[(str(p),stamp(p)) for p in paths]])
 journal=jobs/(signature+'.json')
 if receipt:
  import studio_ledger
  studio_ledger.track_cut(root,receipt,journal)
 record=read(journal) if journal.exists() else {}
 if 'result' in record:
  if not Path(record['result']['path']).exists():raise ValueError('工作台项目已移走，请修改版本名')
  return dict(record['result'],reused=True)
 report('sources')
 s=empty(title[:30]+' '+signature[:6]);s['script']=b['script'];s['assets']=scan(paths)
 bypath={Path(a['path']):a for a in s['assets']}
 vids=[a for a in s['assets'] if a['type']=='video']
 if not vids:raise ValueError('没有可读视频')
 for i,(scene,text,cap) in enumerate(rows):
  n=spans[i+1]-spans[i]
  brief=' '.join(x for x in (text,b.get('style',''),b.get('note','')[:72]) if x)
  v=shot(i,vids[0],brief,0,n/30,[])
  v['visualBrief']=text
  if not cap:
      v.update(captionBase=text,customCaption='')
  v.update(scene=scene,caption=cap,zoom=1.04 if b.get('push') else 1,captionY=-.7);s['shots'].append(v)
 import aidir_core as ac
 s['target22']=b.get('target22','jy')
 s['direction22']=ac.brief(' '.join(str(b.get(k,'')) for k in ('note','style','referenceGoal')),b['script'],'剪辑')
 report('ranking')
 rank_shots(s,b.get('mode')=='quick',{bypath[p]['id'] for p in files(b.get('overlay') or '') if p in bypath})
 if b.get('mode')=='agent' and not record:
  if b.get('directorConfirmed') is not True:raise ValueError('请先确认 Agent 导演决策使用的脚本和候选范围')
  report('beforeAgent')
  from studio_flow import choose
  import integrated
  picks=choose(s,dict(key='home',confirmed=True,note=b.get('note','')),{},local=True,checkpoints=jobs/(signature+'-batches'))
  if not picks['shots']:raise ValueError('Agent 未选中可用画面，请补充素材或切换本地模式。未自动建稿。')
  integrated.apply(s,dict(op='direct',shots=picks['shots']))
  s['agentSelection22']=dict(selected=[x['id'] for x in picks['shots']],local=[x['id'] for x in s['shots'] if x['id'] not in {a['id'] for a in picks['shots']}])
  s['directorNotes']=picks['notes']
 for k in ['music','voice','fx','overlay']:
  if not b.get(k):continue
  a=bypath.get(files(b[k])[0])
  if not a or a['type']!=('video' if k=='overlay' else 'audio'):raise ValueError('轨道素材类型不符 '+k)
  if k in ('music','voice'):
   if k=='voice' and a['duration']>frames/30+.01:raise ValueError('旁白超过计划时长')
   s[k+'Id']=a['id']
  else:
   start=round(frames*.5) if k=='overlay' else round(frames*.25)
   if k=='overlay' and Path(a['path']).suffix.lower() in ('.mov','.webm','.mkv'):
    import subprocess as proc22, json as json22
    fmt=proc22.check_output([str(core.probe),'-v','error','-select_streams','v:0','-show_entries','stream=pix_fmt:stream_tags=alpha_mode','-of','json',a['path']],timeout=15)
    stream=json22.loads(fmt)['streams'][0]
    if stream.get('pix_fmt','').startswith(('yuva','gbrap','rgba','bgra','argb')) or stream.get('tags',{}).get('alpha_mode')=='1':
     a['alphaTitle']=True
   s['overlay' if k=='overlay' else 'sfx']=dict(assetId=a['id'],start=start/30,inSec=0,duration=min(60,frames-start,int(a['duration']*30))/30)
 s['mix']=dict(music=32,fx=75,inSec=0,outSec=0)
 if b.get('review') or b.get('director'):
  from conform import conform
  conform(s,b.get('director') or {})
 if b.get('visualOnly'):
  # A visual retrieval label describes the shot, it is not a spoken subtitle.
  for v in s['shots']:
   v.update(captionBase=v.get('captionBase') or v['caption'],customCaption='',caption='')
 s['creativeBrief']={k:b.get(k,'') for k in ('style','note','mode','referenceGoal','flow')}
 baseplan='# '+title+'\n'+b['script']
 if b.get('flow'):
  baseplan+='\n\n## 剪辑要求\n'+'\n'.join(x for x in [b.get('style'),b.get('note'),b.get('referenceGoal')] if x)
 if not record and s.get("voiceId") and not b.get("keepAudio") and not b.get("live"):
  import desk_dialogue
  desk_dialogue.initial(s,root/"wip"/"dialogue"/signature)
 if not record:
  import integrated
  integrated.validate(s)
  tracks=1+int(any(x.get('caption') for x in s['shots']))+sum(bool(s.get(k)) for k in ('voiceId','musicId','sfx','overlay'))
  result=dict(name=s['name'],tracks=tracks,studioOnly=True)
  record=dict(stage=result,plan=s);save(journal,record)
 report('selected')
 s=record['plan'];result=record['stage']
 report('beforeCommit')
 if 'pid' not in record:
  if record.get('creating'):raise ValueError('创建状态待核查，已暂停以防重复')
  record['creating']=True;save(journal,record)
  payload=dict(title=title,aspect_ratio=b.get('ratio','16:9'),director_plan_markdown=b.get('originalPlan') or baseplan,narration_languages=b.get('languages') or ['zh'],local_cut=dict(shots=[dict(v,caption=v.get('captionBase',v['caption'])) for v in s['shots']],assets=[dict(name=a['name'],id=a['id']) for a in s['assets']]))
  conn=http.client.HTTPConnection('127.0.0.1',int(os.environ.get('AIDIR_PORT','18842'))-1,timeout=30)
  conn.request('POST','/api/projects',json.dumps(payload).encode(),{'Content-Type':'application/json'})
  response=conn.getresponse();data=json.loads(response.read());conn.close()
  if response.status!=201:raise ValueError(str(data.get('error')))
  record['pid']=data['project']['id'];save(journal,record)
 key=record['pid'];doc=read(next((root/'.stories').glob('*'+key+'/project.json')))
 s.update(slateProject=key,revision=doc['revision'])
 clips=[v for scene in doc['structured_director']['director_script']['scenes'] for v in scene['shots']]
 for a,v in zip(s['shots'],clips,strict=True):a['slateId']=v['id']
 import integrated
 integrated.validate(s)
 folder=root/'.stories'/'.aicut'/key;folder.mkdir(parents=True,exist_ok=True)
 if not (folder/'cut.json').exists():save(folder/'cut.json',s)
 save(journal,record)
 result=dict(result,path=str(folder/'cut.json'),project=key,plan=s['name'],frames=frames,shots=len(clips))
 result.update(rev=version(read(folder/'cut.json')))
 import studio22
 result['draft22']=studio22.draft(folder/'cut.json',read(folder/'cut.json'))
 result['studioOnly']='path' not in result['draft22']
 record['result']=result;save(journal,record)
 return result
