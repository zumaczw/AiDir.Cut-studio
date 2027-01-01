"""Local, original-path-only draft writer. Output is a fresh staging directory."""
import json
import re
import sys
import time
import uuid
from pathlib import Path

import pyJianYingDraft as j
from pyJianYingDraft.keyframe import KeyframeProperty

FPS = 30
PIP_SCALE = .28
PIP_X = PIP_Y = .64

def layer_frames(layer, total, asset, label):
    """Return target start, duration and source in-point on the project frame grid."""
    raw = [float(layer.get(k, 0)) for k in ('start','duration','inSec')]
    if not all(0 <= v < float('inf') for v in raw):
        raise ValueError(label+' 时间必须是非负数')
    start,duration,source = [round(FPS*v) for v in raw]
    if duration < 1 or start + duration > total:
        raise ValueError(label+' 超出主画面时间范围')
    if asset['type']=='image':
        source = 0
    elif source + duration > (float(asset['duration'])+.001)*FPS:
        raise ValueError(label+' 超出原素材时长')
    return start,duration,source

def _save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False), encoding='utf-8')

def _range(first, length):
    start = round(first * 1_000_000 / FPS)
    return j.Timerange(start, round((first + length) * 1_000_000 / FPS) - start)

def _library(folder, doc, meta):
    """Match local_material_id with both the type-0 register and root media bin."""
    now = time.time_ns() // 1000
    entries = []
    for kind in ('videos', 'audios'):
        for item in doc['materials'][kind]:
            path = Path(item['path']).resolve(strict=True)
            item['path'] = path.as_posix()
            uid = item['id']
            item['local_material_id'] = uid
            duration = item['duration']
            typ = 'music' if kind == 'audios' else item['type']
            entries.append(dict(id=uid, file_Path=path.as_posix(), extra_info=path.name,
                metetype=typ, type=0, item_source=1, width=item.get('width',0),
                height=item.get('height',0), duration=duration,
                create_time=int(path.stat().st_ctime), import_time=now//1000000,
                import_time_ms=now+len(entries), roughcut_time_range=dict(start=0,duration=duration),
                sub_time_range=dict(start=-1,duration=-1), md5='', ai_group_type='', enter_from=0))
    next(b for b in meta['draft_materials'] if b['type']==0)['value'] = entries
    meta.update(draft_name=folder.name, draft_id=doc['id'], tm_duration=doc['duration'],
                tm_draft_create=now, tm_draft_modified=now,
                draft_fold_path=folder.as_posix(), draft_root_path=folder.parent.as_posix())
    virtual = dict(draft_materials=[], draft_virtual_store=[
        dict(type=0,value=[dict(creation_time=0,display_name='',filter_type=0,id='',import_time=0,
            import_time_us=0,material_color_tag='',sort_sub_type=0,sort_type=0,subdraft_filter_type=0)]),
        dict(type=1,value=[dict(child_id=e['id'],parent_id='') for e in entries]),
        dict(type=2,value=[])])
    _save(folder/'draft_content.json',doc)
    _save(folder/'draft_meta_info.json',meta)
    _save(folder/'draft_virtual_store.json',virtual)

def caption_rows(state):
    cursor=0
    for shot in state["shots"]:
        n=round(shot["duration"]*FPS)
        y=shot.get("captionY",-.76)
        text=(shot.get("caption",shot.get("text")) or "").strip()
        parts=shot.get("captionParts")
        if parts is None:
            parts=[dict(start=shot.get("captionDelayFrames",0),end=n,text=text)] if text else []
        last=0
        for cue in parts:
            if not last<=cue["start"]<cue["end"]<=n or not -1<=cue.get("y",y)<=1:
                raise ValueError("逐句字幕越界")
            yield cue["text"].strip(),cursor+cue["start"],cue["end"]-cue["start"],cue.get("y",y)
            last=cue["end"]
        cursor+=n


def write(state, root):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', state['name']).strip(' .')[:48] or 'Studio'
    name += '_' + uuid.uuid4().hex[:8]
    folder = root / name
    assets = {x['id']: x for x in state['assets']}
    if not state['shots']:
        raise ValueError('需要至少一个镜头')
    media = {}
    def get(key, audio=False):
        asset = assets[key]
        p = Path(asset['path'])
        if not p.is_absolute() or not p.is_file():
            raise ValueError('素材离线或非绝对路径：'+str(p))
        if (asset['type']=='audio') != audio:
            raise ValueError('素材类型不符：'+str(p))
        p = p.resolve(strict=True)
        if p not in media:
            media[p] = (j.AudioMaterial if audio else j.VideoMaterial)(str(p))
        return media[p]
    width,height=state.get('canvasSize',[1920,1080])
    if any(type(x) is not int or not 64<=x<=8192 or x%2 for x in (width,height)):
        raise ValueError('画幅尺寸必须为 64 到 8192 范围内的偶数')
    s = j.DraftFolder(str(root)).create_draft(name,width,height,FPS)
    v = s.append_track(j.TrackSpec(j.TrackType.video,'V1'))
    subtitles = []
    cursor = 0
    for shot in state['shots']:
        key = shot['assetId']
        mat = get(key)
        first = round(float(shot.get('start',0))*FPS)
        length = round(float(shot['duration'])*FPS)
        if first<0 or length<1:
            raise ValueError('无效入点或时长：'+str(shot['id']))
        target = _range(cursor,length)
        start = 0 if mat.material_type=='photo' else round(first*1_000_000/FPS)
        # The media library reports to milliseconds. Permit rounding up by <1 ms only.
        required=round(target.duration*shot.get('speed22',1))
        if start+required > mat.duration+999:
            raise ValueError('超出原片时长：'+str(shot['id']))
        source = j.Timerange(start, min(required,mat.duration-start))
        gain0=float(shot.get('gain',1))
        dx,dy=float(shot.get('x',0)),float(shot.get('y',0))
        if not 0<=gain0<=1.5 or not -1<=dx<=1 or not -1<=dy<=1:raise ValueError('主画面位置或音量越界')
        segment = j.VideoSegment(mat,target,source_timerange=source,volume=gain0,
                                 clip_settings=j.ClipSettings(transform_x=dx,transform_y=dy))
        zoom = float(shot.get('zoom',1))
        if not 1 <= zoom <= 1.5:
            raise ValueError('镜头缩放需在 1 至 1.5 之间')
        firstZoom=shot.get('startZoom',1)
        if zoom > 1 or firstZoom>1:
            if length < 2:
                raise ValueError('缩放动画至少需要两帧')
            segment.add_keyframe(KeyframeProperty.uniform_scale,0,firstZoom)
            segment.add_keyframe(KeyframeProperty.uniform_scale,_range(cursor,length-1).duration,zoom)
        for prop,begin,end in [(KeyframeProperty.position_x,dx,shot.get('endX',dx)),
                               (KeyframeProperty.rotation,0,shot.get('rotation',0)),
                               (KeyframeProperty.saturation,shot.get('saturation',0),shot.get('saturation',0))]:
            if begin!=end or (prop==KeyframeProperty.saturation and begin):
                segment.add_keyframe(prop,0,begin)
                if length>1:segment.add_keyframe(prop,_range(cursor,length-1).duration,end)
        fade=int(shot.get('fade',0))
        if fade:
            segment.add_keyframe(KeyframeProperty.alpha,0,0.)
            segment.add_keyframe(KeyframeProperty.alpha,_range(cursor,fade).duration,1.)
        s.add_segment(segment,v)
        text = (shot.get('caption',shot.get('text')) or '').strip()
        if text:
            y = float(shot.get('captionY',-.76))
            if not -1 <= y <= 1:
                raise ValueError('字幕纵向坐标需在 -1 至 1 之间')
            delay=int(shot.get('captionDelayFrames',0))
            if not 0<=delay<length:raise ValueError('字幕延时超出镜长')
            subtitles.append((text,_range(cursor+delay,length-delay),y))
        cursor += length
    mix=state.get('mix') or {}
    def gain(name,default):
        value=float(mix.get(name,default))
        if not 0<=value<=150:raise ValueError('音量越界')
        return value/100
    for field,label in [('overlay','画中画'),('sfx','音效')]:
        layer = state.get(field)
        if not layer:
            continue
        key = layer['assetId']
        mat = get(key,field=='sfx')
        start,length,source = layer_frames(layer,cursor,assets[key],label)
        target = _range(start,length)
        offset = round(source*1_000_000/FPS)
        if offset + target.duration > mat.duration+999:
            raise ValueError(label+' 超出实际原片时长')
        span = j.Timerange(offset,min(target.duration,mat.duration-offset))
        if field=='overlay':
            track = s.append_track(j.TrackSpec(j.TrackType.video,'V2'))
            clip = j.ClipSettings(scale_x=PIP_SCALE,scale_y=PIP_SCALE,
                                  transform_x=PIP_X,transform_y=PIP_Y)
            if assets[key].get('alphaTitle'):
                clip = j.ClipSettings(scale_x=1,scale_y=1,transform_x=0,transform_y=0)
            s.add_segment(j.VideoSegment(mat,target,source_timerange=span,volume=0.,clip_settings=clip),track)
        else:
            track = s.append_track(j.TrackSpec(j.TrackType.audio,'A2'))
            s.add_segment(j.AudioSegment(mat,target,source_timerange=span,volume=gain('fx',100)),track)
    if state.get('voiceId'):
        voice=get(state['voiceId'],True)
        track=s.append_track(j.TrackSpec(j.TrackType.audio,'A1'))
        s.add_segment(j.AudioSegment(voice,j.Timerange(0,min(voice.duration,_range(0,cursor).duration))),track)
    if state.get('musicId'):
        mat = get(state['musicId'],True)
        audio = s.append_track(j.TrackSpec(j.TrackType.audio,'A3'))
        dur = min(_range(0,cursor).duration,mat.duration)
        bg=j.AudioSegment(mat,j.Timerange(0,dur),volume=gain('music',50))
        fi,fo=[round(float(mix.get(k,0))*1000000) for k in ('inSec','outSec')]
        if min(fi,fo)<0 or fi+fo>dur:raise ValueError('配乐淡入淡出越界')
        if fi or fo:bg.add_fade(fi,fo)
        s.add_segment(bg,audio)
    # Additional overlays share a track only when their frame spans do not intersect.
    lanes={t.name:t.name for t in s.tracks.values()}
    for layer in sorted(state.get('layers',[]),key=lambda x:(x['track'][0],int(x['track'][1:]),x['start'])):
        lane=layer['track']
        audio=lane.startswith('A')
        if lane not in lanes:
            lanes[lane]=s.append_track(j.TrackSpec(j.TrackType.audio if audio else j.TrackType.video,lane))
        asset=assets[layer['assetId']]
        mat=get(asset['id'],audio)
        start,n,source=layer_frames(layer,cursor,asset,lane)
        dest=_range(start,n)
        offset=round(source*1000000/FPS)
        span=j.Timerange(offset,min(dest.duration,mat.duration-offset) if asset['type']!='image' else dest.duration)
        if audio:
            seg=j.AudioSegment(mat,dest,source_timerange=span,volume=layer.get('gain',1.))
        else:
            clip=j.ClipSettings() if layer.get('full') else j.ClipSettings(scale_x=PIP_SCALE,scale_y=PIP_SCALE,transform_x=PIP_X,transform_y=PIP_Y)
            seg=j.VideoSegment(mat,dest,source_timerange=span,volume=0.,clip_settings=clip)
        s.add_segment(seg,lanes[lane])
    if any("captionParts" in v for v in state["shots"]):
        subtitles=[(t,_range(a,n),y) for t,a,n,y in caption_rows(state)]
    if subtitles:
        sub = s.append_track(j.TrackSpec(j.TrackType.text,'Sub'))
        for text,span,y in subtitles:
            s.add_segment(j.TextSegment(text,span,style=j.TextStyle(size=6,align=1,auto_wrapping=True),
                clip_settings=j.ClipSettings(transform_y=y)),sub)
    s.save()
    doc,meta = [json.loads((folder/f).read_text(encoding='utf8')) for f in ('draft_content.json','draft_meta_info.json')]
    doc.update(id=str(uuid.uuid4()).upper(),name=name)
    if any('nativeKeys22' in x for x in state['shots']):
        from aidir_core.native import restore
        restore(doc,state)
    _library(folder,doc,meta)
    return folder

