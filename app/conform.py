"""Deterministic, revision-safe review of director choices for new local projects."""
from integrated import validate
from decision import review

def conform(s,packet):
 assets={a['id']:a for a in s['assets']}
 rows={row['id']:row for row in packet.get('shots',[])}
 if len(rows)!=len(packet.get('shots',[])) or rows.keys()-{v['id'] for v in s['shots']}:raise ValueError('导演镜号不匹配')
 s['notes']={k:str(v)[:250] for k,v in packet.get('notes',{}).items() if k in assets}
 changes=[]
 reserved={v['assetId'] for v in rows.values()}
 if s.get('overlay'):reserved.add(s['overlay']['assetId'])
 for v in s['shots']:
  row=rows.get(v['id'])
  if row:
   if v['locked']:raise ValueError('不能修改锁定镜头')
   if row['assetId'] not in assets:raise ValueError('导演选片未登记')
   if v['assetId']!=row['assetId']:changes.append(dict(id=v['id'],old=v['assetId'],new=row['assetId']))
   v.update(assetId=row['assetId'],start=round(float(row['start'])*30)/30,decisionSource='导演方案',visionReason=row['reason'],zoom=float(row.get('zoom',1)),captionDelayFrames=int(row.get('delay',0)))
  elif not v['locked'] and (v['assetId']==(s.get('overlay') or {}).get('assetId') or any(
   r['assetId']==v['assetId'] and max(round(30*v['start']),round(30*float(r['start']))) <
   min(round(30*(v['start']+v['duration'])),round(30*(float(r['start'])+other['duration'])))
   for other in s['shots'] if (r:=rows.get(other['id'])))):
   hit=next((x for x in v['ranking'] if x['id'] not in reserved),None)
   if hit is None:raise ValueError('缺少独立候选 '+v['id'])
   changes.append(dict(id=v['id'],old=v['assetId'],new=hit['id']))
   v.update(assetId=hit['id'],start=hit['start'],visionReason='复核去重，避开已选原片与叠画',decisionSource='本机复核')
  reserved.add(v['assetId'])
 for name in ('overlay','sfx','mix'):
  if s.get(name) and name in packet:
   for k in ('start','duration','inSec','outSec','music','fx'):
    if k in s[name] and k in packet[name]:s[name][k]=float(packet[name][k])
 validate(s)
 s['conform']=dict(changes=changes,review=review(s))
