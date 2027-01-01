import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from core import *
import writer
drafts=Path(os.environ.get('AICUT_DRAFTS') or Path.home()/'AppData/Local/JianyingPro/User Data/Projects/com.lveditor.draft')
def generate(s,publish=True):
 t=time.perf_counter();assets={a['id']:a for a in s['assets']}
 if not s['shots']:raise ValueError('请先添加镜头')
 rows=[];cur=0
 for v in s['shots']:
  a=assets[v['assetId']];n=round(30*v['duration']);s0=round(30*v['start'])
  if a['type']=='image':s0=0
  if n<1 or s0<0 or (a['type']!='image' and (s0+n*v.get('speed22',1))/30>a['duration']+.001):raise ValueError(v['id']+' 的入点或时长越界')
  rows.append(['V1',cur/30,(cur+n)/30,v['id'],s0/30,'online',a['path'],v['id']]);cur+=n
 groups,mode=match(s,rows)
 if len(groups)!=len(rows):raise ValueError('镜号有误')
 ids=set([x['assetId'] for x in s['shots']]+([s['musicId']] if s.get('musicId') else []))
 if s.get('voiceId'):ids.add(s['voiceId'])
 layers={}
 for key,track,label in [('overlay','V2','画中画'),('sfx','A2','音效')]:
  layer=s.get(key)
  if not layer:continue
  a=assets.get(layer.get('assetId'))
  if not a or (a['type']=='audio')!=(key=='sfx'):raise ValueError(label+' 素材缺失或类型不符')
  start,n,source=writer.layer_frames(layer,cur,a,label)
  layers[track]=dict(assetId=a['id'],startFrame=start,durationFrames=n,sourceFrame=source)
  ids.add(a['id'])
 ids.update(l['assetId'] for l in s.get('layers',[]))
 for k in ids:
  a=assets[k]
  if stamp(a['path'])!=a['stamp']:raise ValueError(a['name']+' 已变更，请重新扫描')
 folder=writer.write(s,DB/'builds')
 dest=drafts/folder.name
 meta=read(folder/'draft_meta_info.json')
 meta.update(draft_fold_path=dest.as_posix(),draft_root_path=drafts.as_posix())
 save(folder/'draft_meta_info.json',meta)
 doc=read(folder/'draft_content.json')
 if [doc['canvas_config'][k] for k in ('width','height')]!=s.get('canvasSize',[1920,1080]):raise ValueError('草稿画幅回查不符')
 m={x['id']:Path(x['path']) for typ in ['videos','audios'] for x in doc['materials'][typ]}
 v=doc['tracks'][0]['segments']
 if set(m.values())!={Path(assets[k]['path']) for k in ids} or len(rows)!=len(v):raise ValueError('工程素材不一致')
 for x,row in zip(v,rows):
  if m[x['material_id']]!=Path(row[6]) or round(x['source_timerange']['start']*.00003)!=round(row[4]*30) or round(x['target_timerange']['start']*.00003)!=round(row[1]*30):raise ValueError('片段回查不符')
 tracks={t['name']:t['segments'] for t in doc['tracks']}
 for name,spec in layers.items():
  segment=next(x for x in tracks[name] if round(x['target_timerange']['start']*.00003)==spec['startFrame'])
  dst=segment['target_timerange'];src=segment['source_timerange']
  actual=[round(t*.00003) for t in [dst['start'],dst['duration'],src['start']]]
  if actual!=[spec['startFrame'],spec['durationFrames'],spec['sourceFrame']] or m[segment['material_id']]!=Path(assets[spec['assetId']]['path']):raise ValueError(name+' 片段回查不符')
 for l in s.get('layers',[]):
  def matches(x):
   a=x['target_timerange'];b=x['source_timerange']
   return m[x['material_id']]==Path(assets[l['assetId']]['path']) and [round(v*.00003) for v in (a['start'],a['duration'],b['start'])]==[round(l[k]*30) for k in ('start','duration','inSec')]
  if sum(matches(x) for x in tracks[l['track']])!=1:raise ValueError(l['track']+' 多段回查不符')
 if s.get('musicId') and m[tracks['A3'][0]['material_id']]!=Path(assets[s['musicId']]['path']):raise ValueError('配乐回查不符')
 for x,shot in zip(v,s['shots']):
  zoom=float(shot.get('zoom',1))
  if zoom>1:
   k=x['common_keyframes'][0]['keyframe_list']
   if len(k)!=2 or k[0]['values']!=[shot.get('startZoom',1.)] or k[-1]['values']!=[zoom]:raise ValueError('缩放关键帧回查不符')
 texts={t['id']:json.loads(t['content'])['text'] for t in doc['materials']['texts']}
 actual=[(texts[x['material_id']],x['clip']['transform']['y'],x['target_timerange']) for x in tracks.get('Sub',[])]
 expected=[]
 for shot,x in zip(s['shots'],v):
  text=(shot.get('caption',shot.get('text')) or '').strip()
  if text:
   span=x['target_timerange'].copy()
   start=round((round(span['start']*.00003)+int(shot.get('captionDelayFrames',0)))*1000000/30)
   span['duration']-=start-span['start'];span['start']=start
   expected.append((text,float(shot.get('captionY',-.76)),span))
 if any("captionParts" in v for v in s["shots"]):
  expected=[]
  for text,start,length,y in writer.caption_rows(s):
   a=round(start*1_000_000/30)
   expected.append((text,y,dict(start=a,duration=round((start+length)*1_000_000/30)-a)))
 if actual!=expected:raise ValueError('字幕内容、位置或时段回查不符')
 if publish:
  if not drafts.is_dir():raise ValueError('未找到配置的剪映草稿根目录')
  if dest.exists():raise FileExistsError(dest)
  dest.mkdir()
  for f in ('draft_content.json','draft_meta_info.json','draft_virtual_store.json'):shutil.copyfile(folder/f,dest/f)
 out=dict(name=folder.name,path=str(dest if publish else folder),tracks=len(doc['tracks']),segments=sum(len(x['segments']) for x in doc['tracks']),assets=len(ids),elapsed=round((time.perf_counter()-t)*1000))
 save(DB/'evidence'/(folder.name+'.json'),dict(result=out,skill=mode,rows=rows,layers=layers,source={k:assets[k] for k in ids}))
 return out
