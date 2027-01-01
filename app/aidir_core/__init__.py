"""AiDir.Cut Core 2.2 · pure planning functions shared by the studio hosts."""
from .craft import brief
import json,hashlib
from pathlib import Path

def signature(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()[:24]

def versions(plan):
    rows=plan.get('shots',[])
    return dict(timeline=signature(plan),edit=signature([[[v.get(k) for k in ('slateId','id','assetId','start','duration','locked','speech')] for v in rows],plan.get('layers')]),
                cast=signature([plan.get('cast'),[v.get('voiceRole') for v in rows]]),
                candidates=signature([v.get('candidates') for v in rows]),
                media=signature([(a['id'],a.get('stamp')) for a in plan.get('assets',[])]),
                script=signature([plan.get('script'),[(v.get('text'),v.get('caption')) for v in rows]]))

def changes(base,local,remote):
    if local==remote:return '相同'
    if base==remote:return '工作台'
    if base==local:return '剪映'
    return '冲突'

def controls(code):
    import re
    axes=[k for k in ('设计变化','运动强度','信息密度') if re.search(r'(?:params|props)(?:\.'+k+r'\b|\[[\x22\x27]'+k+r'[\x22\x27]\])',code)]
    return dict(schema=1,axes=axes,sourceHash=signature(code),manual=False)


def merge(base,local,remote):
    import copy
    result=copy.deepcopy(local)
    for field,key in [('shots','slateId'),('layers','uid')]:
        groups=[x.get(field,[]) for x in (base,local,remote,result)]
        ids=[[x[key] for x in g] for g in groups]
        if field=='shots' and ids[2]!=ids[0] and ids[0]==ids[1]:
            if any(len(x)!=len(set(x)) for x in ids):raise ValueError('镜号重复')
            by={x[key]:x for x in groups[2]}
            for old,mine in zip(groups[0],groups[1]):
                if old==mine:continue
                if old[key] not in by or mine.get('locked') or any(z.get('splitParent')==old[key] for z in groups[2]):raise ValueError('被拆分或锁定的镜头有本地修改')
                target=by[old[key]]
                for k in mine.keys()|old.keys():
                    if mine.get(k)==old.get(k):continue
                    if k in ('assetId','start','duration','speed22') or target.get(k) not in (old.get(k),mine.get(k)):raise ValueError('人工修改冲突 '+k)
                    if k in mine:target[k]=mine[k]
                    else:target.pop(k,None)
            result['shots']=copy.deepcopy(groups[2])
            result['scriptOrder']=remote['scriptOrder']
            result['variant']=True
            continue
        if len(set(ids[0]))!=len(ids[0]) or any(x!=ids[0] for x in ids):
            raise ValueError('轨道结构已变化，仅供核对')
        for old,mine,theirs,target in zip(*groups):
            for k,value in theirs.items():
                if value==old.get(k):continue
                if mine.get('locked') or mine.get('assetId')!=old.get('assetId') or (mine.get(k)!=old.get(k) and mine.get(k)!=value):
                    raise ValueError('人工修改冲突 '+str(mine.get('id',mine[key]))+' / '+k)
                target[k]=value
    for key in ('mix','overlay','sfx'):
        for k,val in (remote.get(key) or {}).items():
            before=(base.get(key) or {}).get(k)
            if before==val:continue
            mine=local.get(key) or {}
            if mine.get(k) not in (before,val) or (key!='mix' and mine.get('assetId')!=(base.get(key) or {}).get('assetId')):raise ValueError('人工修改冲突 '+key)
            result.setdefault(key,{})[k]=val
    return result
