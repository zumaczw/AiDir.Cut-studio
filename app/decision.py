"""Rank a single alternative without changing approved timings or touching any client."""
def suggest(s,shot):
 v=next((x for x in s['shots'] if x['id']==shot),None)
 if not v or v['locked']:raise ValueError('镜头不存在或已锁定')
 assets={a['id']:a for a in s['assets']}
 used={x['assetId'] for x in s['shots']}
 used.update(v.get('retired',[]))
 used.update((s.get('nativeReview') or {}).get('retired',[]))
 used.add((s.get('overlay') or {}).get('assetId'))
 choices=[]
 for x in v.get('ranking',[]):
  uid=x['id']
  if uid in used or uid not in assets or assets[uid]['type']!='video':continue
  start=round(x['start']*30)
  if start<0 or start+round(v['duration']*30)>int(assets[uid]['duration']*30+.001):continue
  if x.get('warning')=='源区间重叠':continue
  choices.append(x)
 if not choices:raise ValueError('没有未用且足长的候选，请先补充素材或指定镜头重选')
 x=max(choices,key=lambda x:x['score'])
 note=s.get('notes',{}).get(x['id'],'')
 return dict(id=v['id'],assetId=x['id'],start=round(x['start']*30)/30,score=x['score'],reason=f"{note} · 未用候选最高分 {x['score']:.4f}，保留原时长、字幕和混音")


def review(s):
 """Build an advisory worklist for the current Agent session. Never commit on read."""
 result=[]
 for v in s['shots']:
  if v['locked']:
   result.append(dict(id=v['id'],status='人工保护',delay=v.get('captionDelayFrames',0)))
   continue
  hits=v.get('ranking',[])
  selected=next((x for x in hits if x['id']==v['assetId']),None)
  flags=[]
  if selected is None:flags.append('当前原片未参与本轮排序')
  if not s.get('notes',{}).get(v['assetId']):flags.append('缺少视觉描述')
  if selected and abs(selected['start']-v['start'])>1/30:flags.append('入点变化，需要按新入点复核')
  try:
   candidate=suggest(s,v['id'])
   if selected and abs(candidate['score']-selected['score'])<.01:flags.append('候选接近，请比较实际画面')
  except ValueError:candidate=None
  result.append(dict(id=v['id'],flags=flags,alternative=candidate,sourceFrames=[round(30*(v['start']+q*v['duration'])) for q in (.08,.5,.92)]))
 return result
