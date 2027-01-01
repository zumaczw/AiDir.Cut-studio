"""Frame-based reconciliation for readable Jianying V1 and timed captions."""
from copy import deepcopy
from pathlib import Path
import json, math, uuid
def frames(us):return round(us*.00003)
def span(x):
 r=x['target_timerange']
 return frames(r['start']),frames(r['start']+r['duration'])
def segments(d,name):
 return next((t['segments'] for t in d['tracks'] if t['name']==name),[])
def reshape(src,doc,out):
 old=segments(src,'V1');new=segments(doc,'V1')
 def signature(rows):return [(x['id'],span(x)) for x in rows]
 rebuild=signature(old)!=signature(new)
 retime=signature(segments(src,'Sub'))!=signature(segments(doc,'Sub'))
 if not (rebuild or retime):return False
 if not new or any(v.get('locked') for v in out['shots']):raise ValueError('结构变化涉及锁定镜头，请先核对')
 if len(set(x['id'] for x in new))!=len(new):raise ValueError('镜头编号重复')
 pairs={x['id']:(x,v) for x,v in zip(old,out['shots'],strict=True)}
 assigned=[];before=[];cursor=0
 out.setdefault('scriptOrder',[v['slateId'] for v in out['shots'] if not v.get('splitParent')])
 for z in new:
  a,b=span(z)
  if a!=cursor or b<=a:raise ValueError('主轨存在间隙或重叠')
  cursor=b
  pair=pairs.get(z['id'])
  if not pair:
   u=z['source_timerange']
   options=[(x,v) for x,v in pairs.values() if x['material_id']==z['material_id'] and x['source_timerange']['start']-1000<=u['start'] and u['start']+u['duration']<=sum(x['source_timerange'][k] for k in ('start','duration'))+1000]
   if len(options)!=1:raise ValueError('拆镜来源不唯一，保留原稿')
   pair=options[0]
  x,v=map(deepcopy,pair)
  if z['id'] not in pairs:
   suffix=uuid.uuid5(uuid.NAMESPACE_URL,z['id']).hex[:10]
   v.update(splitParent=v.get('splitParent') or v['slateId'],id=v['id']+'.'+suffix,slateId=v['slateId']+'.'+suffix,speech='')
  v.update(duration=(b-a)/30,captionDelayFrames=0,captionParts=[],decisionSource='剪映人工调整')
  x['id']=z['id'];x['target_timerange']=z['target_timerange']
  x['source_timerange']['duration']=z['source_timerange']['duration']
  assigned.append(v);before.append(x)
 old[:]=before
 out['shots']=assigned
 if rebuild:out['variant']=True
 texts={x['id']:json.loads(x['content'])['text'] for x in doc['materials']['texts']}
 for c in segments(doc,'Sub'):
  ca,cb=span(c)
  if not 0<=ca<cb<=cursor:raise ValueError('字幕超出主轨')
  for z,v in zip(new,assigned):
   a,b=span(z)
   if ca<b and cb>a:v['captionParts'].append(dict(start=max(0,ca-a),end=min(b,cb)-a,text=texts[c['material_id']],y=c['clip']['transform']['y']))
 for v in assigned:
  v.setdefault('captionBase',v.get('caption',''))
  v['caption']=v['customCaption']=' '.join(x['text'] for x in v['captionParts'])
 return True
def animation(v,z):
 result=[]
 for group in z.get('common_keyframes') or []:
  kind=group['property_type']
  if kind not in ('KFTypeScaleX','KFTypeRotation','KFTypePositionX','KFTypePositionY','KFTypeAlpha'):raise ValueError('不支持该属性的动画')
  points=[]
  for k in group['keyframe_list']:
   f=frames(k['time_offset']);value=k['values'][0]
   if k['curveType']!='Line' or not math.isfinite(value) or not 0<=f<round(v['duration']*30) or (points and points[-1][0]>=f):raise ValueError('曲线或关键帧时间无法无损还原')
   if kind=='KFTypeScaleX' and not 1<=value<=1.5:raise ValueError('缩放超出范围')
   points.append([f,value])
  if points:result.append([kind,points])
 if len(result)!=len(set(g[0] for g in result)):raise ValueError('重复动画通道')
 for k in ('endX','rotation','fade','startZoom','zoom'):v.pop(k,None)
 v['zoom']=1
 for kind,points in result:
  if kind=='KFTypeScaleX':v.update(startZoom=points[0][1],zoom=points[-1][1])
 v['nativeKeys22']=result
def restore(doc,state):
 for z,v in zip(segments(doc,'V1'),state['shots'],strict=True):
  if 'nativeKeys22' not in v:continue
  keys=[]
  for prop,pts in v['nativeKeys22']:
   points=[]
   for i,(f,val) in enumerate(pts):
    if f>=round(v['duration']*30):raise ValueError('修剪将丢失人工关键帧')
    if prop=='KFTypeScaleX':
     if i==0:val=v.get('startZoom',val)
     if i==len(pts)-1:val=v.get('zoom',val)
    points.append(dict(curveType='Line',graphID='',left_control=dict(x=0.,y=0.),right_control=dict(x=0.,y=0.),id=uuid.uuid4().hex,time_offset=round(f*1e6/30),values=[val]))
   keys.append(dict(id=uuid.uuid4().hex,keyframe_list=points,material_id='',property_type=prop))
  z['common_keyframes']=keys
