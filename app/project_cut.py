from auto6 import *
from core import ff
from publish import generate
import re, integrated, copy, decision, timeline_sync
def load(key):
 if not re.fullmatch('[a-f0-9]{32}',key):raise ValueError('项目编号无效')
 f=next((root/'.stories').glob('*'+key+'/project.json'))
 doc=read(f)
 if doc['project_id']!=key:raise ValueError('项目不符')
 folder=root/'.stories'/'.aicut'/key
 folder.mkdir(parents=True,exist_ok=True)
 path=folder/'cut.json'
 if not path.exists():
  matches=[]
  for file in (DB/'projects').glob('*.json'):
   candidate=read(file)
   if candidate.get('slateProject')==key:
    matches.append(candidate)
  if len(matches)>1:raise ValueError('存在多个旧版本，请从作品库的旧项目迁入中选择具体计划')
  if matches:save(path,matches[0])
 if not path.exists():return path,None
 s=read(path)
 if s.get('slateProject')!=key:raise ValueError('素材绑定冲突')
 proof=s.get('nativeReview')
 if proof and 'retired' not in proof and re.fullmatch('[a-f0-9]{20}',proof['rev']):
  baseline=folder/'versions'/(proof['rev']+'.json')
  if baseline.exists():
   proof['retired']=[x['assetId'] for x in read(baseline)['plan']['shots'] if x['id']==proof['choice']['id']]
 scenes=doc['structured_director']['director_script']['scenes']
 clips=[(scene['title'],v) for scene in scenes for v in scene['shots']]
 order=[v['slateId'] for v in s['shots'] if not v.get('splitParent')]
 script=[x['id'] for _,x in clips]
 kept={v.get('splitParent') or v['slateId'] for v in s['shots']}
 valid=(bool(kept) and kept.issubset(script)) if s.get('variant') else sorted(order)==sorted(script)
 if script!=s.get('scriptOrder',order) or not valid:
     raise ValueError('脚本结构已改变，已暂停写入')
 by_id={x['id']:(scene,x) for scene,x in clips}
 for v in s['shots']:
  scene,x=by_id[v.get('splitParent') or v['slateId']]
  v['scene']=scene
  if not v['locked'] and not v.get('splitParent'):
   original=x['action'].split(' · ',1)[-1]
   v['caption']=v['customCaption'] if v.get('captionBase')==original and 'customCaption' in v else original
 s['revision']=doc['revision']
 return path,s
def still(key,uid,frame):
 from desk_media import lookup
 a=lookup(key,uid)
 return still_source(a,frame)
def still_source(a,frame):
 if a['type'] not in ('video','image'):raise ValueError('请选择图片或视频')
 if stamp(a['path'])!=a['stamp']:raise ValueError('素材已变动')
 if a['type']=='image':return subprocess.check_output([str(ff),'-v','error','-i',a['path'],'-frames:v','1','-vf','scale=480:-2','-f','image2pipe','-vcodec','mjpeg','-'],timeout=20)
 return subprocess.check_output([str(ff),'-v','error','-threads','2','-ss',str(max(0,min(frame/30,a['duration']-.1))),'-i',a['path'],'-frames:v','1','-vf','scale=480:-2','-f','image2pipe','-vcodec','mjpeg','-'],timeout=20)
def edit(b):
 if b.get('op')=='library':return integrated.library(b)
 p,s=load(b['key'])
 if not s:return dict(empty=True)
 op=b.get('op','read');rev=version(s)
 if op!='read' and rev!=b.get('rev'):raise ValueError('工程内容已更新，请刷新页面')
 from desk_session import guard
 if op in ('plan','direct','alternate'):
     guard(b)
 before=copy.deepcopy(s)
 def response(**extra):
  from screened import local_preview
  digest=version(s)
  rec=p.parent/(digest+'.json')
  return dict(plan=s,rev=digest,sync=timeline_sync.state(p),preview=bool(local_preview(b['key'],digest)),legacyDrafts=integrated.legacy_drafts(s),versions=integrated.history(p),delivery=read(rec) if rec.exists() else None,**extra)
 if op=='verified':
  proof=read(p.parent/'checks'/(rev+'.json'))
  if proof['rev']!=rev or proof['key']!=b['key']:raise ValueError('核验与当前项目不符')
  match=decision.suggest(s,proof['choice']['id'])
  if match!=proof['choice'] or s['shots'][0]['locked']:raise ValueError('选片或锁定状态已改变')
  if not (integrated.drafts/proof['draft']/'draft_content.json').is_file():raise ValueError('原生副本不存在')
  integrated.apply(s,dict(op='direct',shots=[match,dict(id=s['shots'][0]['id'],delay=proof['delay'])]))
  s['shots'][0].update(locked=True,decisionSource='人工 · 已锁定',visionReason='剪映保存重开与成片核验 · 首字幕延后 %d 帧'%proof['delay'])
  prior=next(x for x in before['shots'] if x['id']==match['id'])
  s['nativeReview']=dict(proof,retired=[prior['assetId']])
 elif op=='suggest':
  choice=decision.suggest(s,b['id'])
  return response(suggestion=choice)
 elif op=='adopt':
  choice=decision.suggest(s,b['id'])
  if choice['assetId']!=b['uid']:raise ValueError('候选已更新')
  target=next(x for x in s['shots'] if x['id']==choice['id'])
  target.setdefault('retired',[]).append(target['assetId'])
  integrated.apply(s,dict(op='timeline',shots=[choice]))
  next(v for v in s['shots'] if v['id']==choice['id'])['decisionSource']='本机候选审核'
 elif op in ('insert','moveLayer','removeLayer','reorder','ripple'):
  import edit_grid,desk_media
  edit_grid.apply(s,b,desk_media.catalog(b['key']))
 elif op=='useGraphic':
  from desk_media import catalog
  item=next((x for x in catalog(b['key'])['items'] if x['id']==b['uid'] and x['type']=='video'),None)
  if not item:raise ValueError('未找到对应图形素材')
  i=next(i for i,v in enumerate(s['shots']) if v['id']==b['id'])
  if s['shots'][i]['locked']:raise ValueError('请先解锁镜头')
  if s.get('overlay') and not b.get('replace'):raise ValueError('V2 上已有素材，请先确认替换')
  if not any(a['id']==item['id'] for a in s['assets']):s['assets'].append(item)
  integrated.apply(s,dict(op='timeline',overlay=dict(assetId=item['id'],start=sum(v['duration'] for v in s['shots'][:i]),
   duration=min(item['duration'],s['shots'][i]['duration']),inSec=0)))
 elif op=='importLinks':
  from desk_media import catalog
  known={x['id'] for x in s['assets']}
  additions=[x for x in catalog(b['key'])['items'] if x['id'] not in known and x['id'] in b['ids']]
  if not additions:return response()
  s['assets'].extend(additions)
 elif op=='register':
  from studio_flow import media_path
  import core
  core.probe=__import__('pathlib').Path(__import__('shutil').which('ffprobe') or 'ffprobe.exe')
  a=core.media(Path(media_path(b['path'])))
  if not a:raise ValueError('无法读取媒体')
  from desk_media import catalog
  if any(item['id']==a['id'] and item.get('alphaTitle') for item in catalog(b['key'])['items']):
   a.update(alphaTitle=True,origin='generated')
  if not any(x['id']==a['id'] for x in s['assets']):s['assets'].append(a)
  if b.get('id'):
   target=next(x for x in s['shots'] if x['id']==b['id'])
   if a['type']=='audio':raise ValueError('声音请登记后在音乐音效中采用')
   choices=target['ranking']
   if not any(x['id']==a['id'] for x in choices):choices.append(dict(id=a['id'],start=0,score=0,warning=''))
   target.setdefault('candidates',[])
   if a['id'] not in target['candidates']:target['candidates'].append(a['id'])
 elif op=='captions':
  for item in b['rows']:
   v=next(x for x in s['shots'] if x['id']==item['id'])
   if v['locked']:raise ValueError(v['id']+' 已锁定')
   if v.get('customCaption')!=v['caption'] or 'captionBase' not in v:v['captionBase']=v['caption']
   v.pop('captionParts',None)
   v['customCaption']=v['caption']=str(item['text'])[:500]
 elif op in ('direct','timeline'):integrated.apply(s,b)
 elif op=='oldCompare':
  if b['name'] not in integrated.legacy_drafts(s):raise ValueError('旧草稿不匹配')
  return response(diff=integrated.compare_name(b['name']))
 elif op in ('voiceSpan','replaceAudio','artPlace','graphicPlace','placeBatch',
     'placeFree','replaceLine','foley','supplement'):
  import desk_media
  import desk_timeline

  desk_timeline.apply(p,s,b,desk_media.catalog(b['key']))
 elif op=='voiceMapApply':
  import desk_soundmap
  desk_soundmap.apply(s,b)
 elif op=='captionTrack':
  import desk_captions
  desk_captions.apply(s,b)
 elif op in ('adjustShot','effects','directorFields','retime','soundMode'):
  import post_tools,desk_media
  post_tools.apply(s,b,desk_media.catalog(b['key']))
 elif op=='linkDelivery':
  timeline_sync.adopt(p,s,b)
  return response()
 elif op=='syncLinks':
  return dict(links=timeline_sync.links(p,s))
 elif op=='syncTicket':
  return response(result=timeline_sync.redeem(p,s,b))
 elif op=='syncStudio':
  return response(result=timeline_sync.sync(p,s,b))
 elif op=='pullStudio':
  s=timeline_sync.pull(p,s,b)
 elif op=='inspectDraft' and timeline_sync.state(p):
  return response(savedDraft=timeline_sync.inspect(p))
 elif op in ('inspectDraft','swapDraft'):
  import draft_sync
  rec=p.parent/(rev+'.json')
  if not rec.exists():raise ValueError('请先交付当前版本')
  branch=p.parent/(rev+'.branch.json')
  active=branch if branch.exists() and not b.get('base') else rec
  if op=='inspectDraft':return response(savedDraft=draft_sync.view(active))
  result=draft_sync.replace(active,s,b)
  save(branch,result)
  return response(result=result,savedDraft=draft_sync.view(branch))
 elif op=='compare':
  rec=p.parent/(rev+'.json')
  if not rec.exists():raise ValueError('此版本还未交付')
  return response(diff=integrated.compare(rec))
 elif op=='applyPrecision':
  import desk_precision
  desk_precision.apply(p,s,b)
 elif op=='edition':
  import desk_session
  s=desk_session.restore(p,s,b)
 elif op=='alternate':
  import desk_session
  if b.get('confirmed') is not True:
      raise ValueError('请先预览并确认新版本')
  picks=desk_session.suggest(s,int(b['index']))
  if picks!=b['shots']:
      raise ValueError('候选已变化，请重新预览')
  integrated.apply(s,dict(op='timeline',shots=picks))
  for v in s['shots']:
   if any(item['id']==v['id'] for item in picks):
       v['decisionSource']='本机 · 候选重排'
  desk_session.record(p,before,'候选重排前')
 elif op=='restore':
  if b['id'] not in [x['id'] for x in integrated.history(p)]:raise ValueError('版本不存在')
  s=read(p.parent/'versions'/(b['id']+'.json'))['plan']
  if s['revision']!=before['revision'] or s['slateProject']!=b['key']:raise ValueError('脚本版本不匹配')
 elif op in ('use','lock','trim'):
  v=next(v for v in s['shots'] if v['slateId']==b['shot'])
  if op=='lock':v['locked']=not v['locked']
  elif v['locked']:raise ValueError('请先解锁')
  elif op=='use':
   x=next(x for x in v['ranking'] if x['id']==b['uid'])
   if x.get('warning')=='源区间重叠':raise ValueError('源区间重叠')
   v.update(assetId=x['id'],start=x['start'],decisionSource='手动',visionReason='候选审核选定')
  else:
   a=next(x for x in s['assets'] if x['id']==v['assetId'])
   start=round(float(b['start'])*30)/30;zoom=float(b['zoom'])
   if not 0<=start<=a['duration']-v['duration']+.001 or not 1<=zoom<=1.5:raise ValueError('源入点或缩放越界')
   y=float(b.get('y',v.get('captionY',-.7)))
   if not -1<=y<=1:raise ValueError('字幕位置越界')
   v.update(start=start,zoom=zoom,captionY=y)
 elif op=='plan':
  for v in s['shots']:
   if not v['locked']:v['text']=v.setdefault('visualBrief',v['text'])+' '+v['caption']
  from production import v1_pool
  pool=v1_pool(s)
  recommend(pool)
  for i,v in enumerate(s['shots']):
   if v['locked']:continue
   opts=[x for x in audit(pool,i) if x['warning']!='源区间重叠']
   if not opts:raise ValueError(v['id']+' 无可用选段')
   v.update(decisionSource='本机 CLIP',visionReason='三帧复核 %.3f'%opts[0]['score'],assetId=opts[0]['id'],start=opts[0]['start'],ranking=opts,candidates=[o['id'] for o in opts])
 elif op=='export':
  integrated.validate(s)
  receipt=p.parent/(rev+'.json')
  if not receipt.exists() or not (Path(read(receipt)['path'])/'draft_content.json').exists():save(receipt,generate(s))
  return response(result=read(receipt))
 elif op!='read':raise ValueError('未知操作')
 if op!='read':
  if version(load(b['key'])[1])!=rev:raise ValueError('脚本已改变，请刷新')
  integrated.validate(s)
  if op not in ('verified','restore','lock') and before!=s:s.pop('nativeReview',None)
  integrated.checkpoint(p,before,op)
  save(p,s)
 return response()






