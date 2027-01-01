"""Local continuity across reorders. Never infer identity from a new row number."""
from collections import defaultdict
from copy import deepcopy
import hashlib,json
def origin(c):
 return c.get('originId') or str(c.get('parentId') or c.get('sourceShot') or c['id'])+'#'+str(c.get('part',1))
def bind_parts(items,original):
 counts=defaultdict(int)
 reserved={c.get('pieceId') or origin(c) for c in original.values()}
 used=set()
 for item in items:
  sid=item['sourceShot'];prev=original.get(sid,item)
  key=origin(prev)
  item['originId']=key
  base=prev.get('pieceId') or key
  name=base
  while name in used or (name!=base and name in reserved):
   counts[sid]+=1
   name=base+'/'+str(counts[sid])
  item['pieceId']=name
  used.add(name)
def rebind(s,items,original):
 import cast
 bind_parts(items,original)
 old=s['shots']
 bypiece=defaultdict(list);byorigin=defaultdict(list)
 for i,c in enumerate(items):
  bypiece[c['pieceId']].append(i);byorigin[c['originId']].append(i)
 links={}
 pool=s.setdefault('unassigned',[])
 for i,c in enumerate(old):
  key=origin(c)
  hits=bypiece.get(c.get('pieceId',key),[])
  if not hits and not c.get('pieceId'):hits=byorigin.get(key,[])[:1]
  if len(hits)==1:links[i]=hits[0]
  for field in ('options','audioOptions'):
   keys=[k for k in c.get(field,[]) if k in s['library'] and (field=='audioOptions' or s['library'][k].get('created') or s['library'][k].get('relayKind') or k==c.get('pick'))]
   dest=items[links[i]].setdefault(field,[]) if i in links else pool
   for k in keys:
    if k not in dest:dest.append(k)
  if i not in links:continue
  new=items[links[i]]
  if c.get('pinned') and c.get('pick')==new.get('pick') and abs(c.get('offset',0)-new.get('offset',0))<.0001:new['pinned']=True
  if c.get('turns') and new.get('turns')!=[] and all(c.get(k,'')==new.get(k,'') for k in ('line','voice','role')):
   new['turns']=deepcopy(c['turns'])
 for job in s.get('relayJobs',{}).values():
  i=job.get('index',-1)
  if i in links and old[i]['id']==job.get('shot') and (not job.get('pieceId') or job['pieceId']==old[i].get('pieceId')):
   j=links[i];job.update(index=j,shot=items[j]['id'],pieceId=items[j].get('pieceId'))
  else:job['index']=-1
 if not (s.get('voiceHistory') or s.get('voiceResults')):return
 def signature(t):return (t['text'],tuple(t['roles']),t.get('field'))
 fresh={t['key']:signature(t) for t in cast.turns(dict(shots=items))}
 mapping={}
 for t in cast.turns(s):
  i=t['index']
  if i not in links:continue
  k=str(links[i])+'.'+t['key'].split('.')[1]
  if fresh.get(k)==signature(t):mapping[t['key']]=k
 for field in ('voiceResults','voiceHistory'):
  source=s.get(field,{})
  kept={}
  for key,r in source.items():
   if key in mapping:
    value=deepcopy(r)
    for take in (value if isinstance(value,list) else [value]):
     if isinstance(take,dict):
      for attr in ('placed','applied'):take.pop(attr,None)
    kept[mapping[key]]=value
   else:s.setdefault('savedTakes',[]).append(dict(field=field,turn=key,takes=r))
  s[field]=kept
def fingerprint(s):
 # Candidate arrival and voice binding alone do not change the editorial basis.
 shots=s['shots']
 # Derive the same speaker rows before/after first opening the voice desk.
 if any('turns' not in c for c in shots) and all('original' in c and 'desc' in c and 'line' in c and 'voice' in c for c in shots):
  import cast
  shots=[dict(c) for c in shots]
  cast.turns(dict(shots=shots))
 data=[s.get('targetFrames'),s.get('cutEpoch'),s.get('source'),s.get('directorDraft'),[{k:v for k,v in c.items() if k not in ('options','audioOptions','centers')} for c in shots]]
 return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def same(snapshot,s):
 return snapshot['rev']==s['rev'] or (snapshot.get('basis')==fingerprint(s) and s.get('candidateBase',s['rev'])<=snapshot['rev'])
