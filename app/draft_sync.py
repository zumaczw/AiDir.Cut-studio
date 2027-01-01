"""Read clear local drafts and branch an exact V1 source swap from a saved timeline."""
import copy, json, uuid
from pathlib import Path
import integrated
from core import read,save,stamp
from auto6 import version
from publish import generate

FILES=('draft_content.json','draft_meta_info.json','draft_virtual_store.json')

def view(receipt,doc=None):
    folder=Path(read(receipt)['path'])
    if folder.resolve().parent!=integrated.drafts.resolve():raise ValueError('非当前剪映草稿目录')
    try:
        if doc is None:doc=read(folder/FILES[0])
        if not isinstance(doc.get('tracks'),list):raise ValueError()
        media={a['id']:a for arr in doc['materials'].values() if isinstance(arr,list) for a in arr if isinstance(a,dict) and a.get('id')}
        tracks=[]
        for i,track in enumerate(doc['tracks']):
            segments=[]
            for seg in track['segments']:
                actual=media.get(seg.get('material_id'),{})
                text=actual.get('content','')
                if isinstance(text,str) and text.startswith('{'):
                    try:text=json.loads(text).get('text','')
                    except (ValueError,AttributeError):pass
                segments.append(dict(id=seg['id'],speed=seg.get('speed',1),target=seg['target_timerange'],source=seg.get('source_timerange'),
                        path=actual.get('path',''),text=text,clip=seg.get('clip'),volume=seg.get('volume'),keyframes=seg.get('common_keyframes',[])))
            tracks.append(dict(name=track.get('name') or str(i+1),type=track.get('type'),segments=segments))
        return dict(token=version([folder.name,doc,read(folder/FILES[1]),read(folder/FILES[2])]),
                    tracks=tracks,name=folder.name,branch=bool(read(receipt).get('baseline')))
    except (KeyError,ValueError,AttributeError,TypeError,OSError) as e:
        raise ValueError('剪映保存后的文件不可读。保留原稿，无法可靠提取剪点。') from e

def replace(receipt,s,b):
    src=Path(read(receipt)['path'])
    if view(receipt)['token']!=b['token']:raise ValueError('人工保存已变化，重新回读后再替换')
    original,meta,store=[read(src/f) for f in FILES]
    def main(doc):
        v=[t for t in doc['tracks'] if t.get('name')=='V1']
        if len(v)!=1:raise ValueError('需要唯一的 V1 主轨')
        return v[0]['segments']
    seq=main(original)
    base=read(receipt).get('baseline',src.name)
    if base!=Path(base).name:raise ValueError('草稿基线无效')
    baseline=main(read(integrated.DB/'builds'/base/FILES[0]))
    matches=[i for i,v in enumerate(baseline) if v['id']==b['segment']]
    seg=next((x for x in seq if x['id']==b['segment']),None)
    if len(matches)!=1 or not seg or sum(x['id']==b['segment'] for x in seq)!=1 or len(baseline)!=len(s['shots']):raise ValueError('人工拆分或新增镜头无法安全映射，保留原稿')
    target=s['shots'][matches[0]]
    if target['locked']:raise ValueError('原镜头已锁定')
    if seg.get('speed',1)!=1 or seg.get('reverse'):raise ValueError('变速或倒放镜头需人工处理')
    a=next((a for a in s['assets'] if a['id']==b['assetId'] and a['type']=='video'),None)
    if not a or stamp(a['path'])!=a['stamp']:raise ValueError('原片缺失或已更改')
    duration=seg['source_timerange']['duration']
    start=round(int(b['inFrame'])*1e6/30)
    if start<0 or duration+start>round(a['duration']*1e6):raise ValueError('原片不能覆盖保存后的剪点范围')
    if any(t.get('path') and not Path(t['path']).is_absolute() for group in ['videos','audios'] for t in original['materials'].get(group,[])):
        raise ValueError('工程含相对路径，请先核对原素材')
    candidate=copy.deepcopy(s)
    shot=candidate['shots'][matches[0]]
    shot.update(assetId=a['id'],captionDelayFrames=0,start=0,duration=round(duration*30/1e6)/30,caption='',zoom=1)
    candidate.update(shots=[shot],overlay=None,sfx=None,layers=[],voiceId=None,musicId=None)
    # Obtain the exact media entry and bin metadata from the normal draft writer.
    from writer import write
    import tempfile
    with tempfile.TemporaryDirectory(dir=receipt.parent) as tmp:
        sample=write(candidate,tmp)
        d,m,v=[read(sample/f) for f in FILES]
    material=d['materials']['videos'][0]
    original['materials']['videos'].append(material)
    def values(obj,k,kind):
        return next(x['value'] for x in obj[k] if x['type']==kind)
    for left,right,field,n in [(meta,m,'draft_materials',0),(store,v,'draft_virtual_store',1)]:
        values(left,field,n).extend(values(right,field,n))
    seg.update(material_id=material['id'])
    seg['source_timerange']['start']=start
    name=src.name[:42]+'_替换_'+uuid.uuid4().hex[:8]
    dest=src.parent/name
    original.update(id=str(uuid.uuid4()).upper(),name=name)
    meta.update(draft_name=name,draft_id=original['id'],draft_fold_path=dest.as_posix())
    if view(receipt)['token']!=b['token']:raise ValueError('替换期间工程已变化，请重新回读')
    with tempfile.TemporaryDirectory(dir=src.parent) as tmp:
        bundle=Path(tmp)/name
        bundle.mkdir()
        for f,obj in zip(FILES,[original,meta,store]):save(bundle/f,obj)
        if read(bundle/FILES[0])!=original:raise ValueError('镜头替换回查失败')
        bundle.rename(dest)
    return dict(path=str(dest),name=name,baseline=base)

