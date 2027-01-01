"""Frame-based timeline operations. No editor, file copies or network calls."""
import uuid
from writer import layer_frames

FPS=30
def frames(t):
    return round(float(t)*FPS)

def spans(s):
    t=0
    out={}
    for v in s['shots']:
        n=frames(v['duration'])
        out[v['id']]=(t,n)
        t+=n
    return out,t

def occupied(s, skip=None):
    total=spans(s)[1]
    tbl={}
    def add(track,start,length):
        if any(b>start and a<start+length for a,b in tbl.get(track,())):
            raise ValueError(track+' 已占用，请换轨或移动到空白时间段')
        tbl.setdefault(track,[]).append((start,start+length))
    for field,k in [('overlay','V2'),('sfx','A2')]:
        if s.get(field):
            v=s[field]
            add(k,frames(v['start']),frames(v['duration']))
    for field,k in [('musicId','A3'),('voiceId','A1')]:
        if s.get(field):
            a=next(a for a in s['assets'] if a['id']==s[field])
            add(k,0,min(total,frames(a['duration'])))
    for l in s.get('layers',[]):
        if l['uid']!=skip:add(l['track'],frames(l['start']),frames(l['duration']))
    return tbl

def validate(s):
    total=spans(s)[1]
    assets={a['id']:a for a in s['assets']}
    seen=set()
    for item in s.get('layers',[]):
        key=item['uid']
        if not key or key in seen:raise ValueError('片段 ID 冲突')
        seen.add(key)
        a=assets.get(item['assetId'])
        if not a:raise ValueError('轨道素材未登记')
        channel=item['track']
        audio=a['type']=='audio'
        if not channel.startswith('A' if audio else 'V') or not channel[1:].isdigit() or int(channel[1:])<(1 if audio else 2):
            raise ValueError('轨道与媒体类型不匹配')
        if not 0<=item.get('gain',1)<=1.5:raise ValueError('音量越界')
        layer_frames(item,total,a,channel)
    occupied(s)

def place(s,item,a,frame,length,preferred=None):
    tbl=occupied(s,item['uid'])
    audio=a['type']=='audio'
    prefix='A' if audio else 'V'
    number=({'voice':1,'sfx':2,'music':3}.get(item.get('role'),4) if audio else 2)
    def busy(track):
        return any(y>frame and x<frame+length for x,y in tbl.get(track,()))
    if preferred:
        if busy(preferred):raise ValueError('目标时间已占用，可选择自动分轨')
        track=preferred
    else:
        while busy(prefix+str(number)):number+=1
        track=prefix+str(number)
    item.update(track=track,start=frame/FPS,duration=length/FPS)

def apply(s,b,catalog):
    op=b['op']
    slots,total=spans(s)
    assets={a['id']:a for a in s['assets']}
    if op=='insert':
        uid=b['uid']
        asset=assets.get(uid) or next((a for a in catalog['items'] if a['id']==uid),None)
        if not asset:raise ValueError('素材尚未登记')
        shot=next(v for v in s['shots'] if v['id']==b['id'])
        if shot['locked']:raise ValueError('此镜已锁定')
        start,n=slots[shot['id']]
        at=int(b.get('frame',start))
        if not 0<=at<total:raise ValueError('插入点超出时间线')
        role=b.get('role','sfx' if asset['type']=='audio' else 'visual')
        if asset['type']=='audio' and b.get('anchorShot'):
            if shot['slateId']!=b['anchorShot']:raise ValueError('镜头归属已变化')
            at=start
        size=int(asset['duration']*FPS+.001) if asset['type']!='image' else n
        if role=='voice' and (size>n or at!=start):
            raise ValueError('配音超过本镜或起点不符，保留候选，不覆盖相邻台词')
        source=int(b.get('sourceFrame',0))
        length=min(size-source,total-at,int(b.get('frames',size)))
        if uid not in assets:s['assets'].append(asset)
        l=dict(uid=uuid.uuid4().hex,assetId=uid,role=role,inSec=source/FPS,gain=1,
               full=bool(asset.get('alphaTitle') or b.get('full')))
        if role == "voice" and asset["type"] != "audio":
            raise ValueError("旁白轨仅接收音频")
        if role == "voice":
            l["voiceShot"] = shot["slateId"]
        place(s, l, asset, at, length, "A1" if role == "voice" else None)
        s.setdefault('layers',[]).append(l)
    elif op in ('moveLayer','removeLayer'):
        l=next((v for v in s.get('layers',[]) if v['uid']==b['uid']),None)
        if not l:raise ValueError('片段已不存在')
        if op=='removeLayer':s['layers'].remove(l)
        else:
            l['inSec']=int(b.get('sourceFrame',frames(l['inSec'])))/FPS
            l['gain']=float(b.get('gain',l.get('gain',1)))
            place(s,l,assets[l['assetId']],int(b['frame']),int(b.get('frames',frames(l['duration']))),b.get('track'))
    else:
        shots=s['shots']
        i=next(i for i,x in enumerate(shots) if x['id']==b['id'])
        v=shots[i]
        if v['locked']:raise ValueError('镜头已锁定')
        if op=='reorder':
            j=int(b['index'])
            if not 0<=j<len(shots):raise ValueError('镜序超出范围')
            s.setdefault('scriptOrder',[x['slateId'] for x in shots])
            shots.insert(j,shots.pop(i))
        elif op=='ripple':
            n=int(b['frames'])
            if n<1:raise ValueError('至少保留一帧')
            v['duration']=n/FPS
            v['start']=int(b.get('sourceFrame',frames(v['start'])))/FPS
        else:raise ValueError('未知时间线操作')
        updated,end=spans(s)
        for x in shots:
            if x['locked'] and slots[x['id']]!=updated[x['id']]:
                raise ValueError('会移动已锁镜头 '+x['id'])
        # Short inserts follow their original shot. Global music stays at its absolute time.
        for l in [*s.get('layers',[]),s.get('overlay'),s.get('sfx')]:
            if not l or l.get('role')=='music':continue
            pos=frames(l['start'])
            for key,(old,n) in slots.items():
                if old<=pos<old+n:
                    dest,new=updated[key]
                    if pos-old>=new or (l.get('role')=='voice' and pos-old+frames(l['duration'])>new):
                        raise ValueError('剪点会挤掉关联片段，请先调整包装或旁白')
                    l['start']=(dest+pos-old)/FPS
                    break
        # Reuse existing lanes when possible. A long insert can cross a new cut after a reorder.
        pending=[]
        assigned=[]
        arranged=dict(s,layers=assigned)
        for item in s.get('layers',[]):
            pos=frames(item['start'])
            length=frames(item['duration'])
            if any(y>pos and x<pos+length for x,y in occupied(arranged).get(item['track'],())):
                pending.append(item)
            else:assigned.append(item)
        for item in pending:
            place(arranged,item,assets[item['assetId']],frames(item['start']),frames(item['duration']))
            assigned.append(item)
    validate(s)

