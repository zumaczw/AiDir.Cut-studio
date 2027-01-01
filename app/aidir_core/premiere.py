"""Export the same frame grid used by the offline draft writer, without publishing."""
import json,uuid,tempfile,subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

def tc(us):
    m=round(us/1000)
    return f'{m//3600000:02}:{m//60000%60:02}:{m//1000%60:02},{m%1000:03}'

def export(folder,s):
    import writer
    from core import stamp
    for a in s['assets']:
        if a['id'] in [x.get('assetId') for x in s['shots']] and stamp(a['path'])!=a['stamp']:
            raise ValueError('原片发生变化，请先重新扫描')
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        doc=json.loads((writer.write(s,Path(temp))/'draft_content.json').read_text('utf8'))
    assets={Path(a['path']).resolve():a for a in s['assets']}
    mats={m['id']:m for k in ('videos','audios','texts') for m in doc['materials'][k]}
    key=uuid.uuid4().hex[:10]
    def n(p,k,v=None,**attr):
        elem=ET.SubElement(p,k,attr)
        if v is not None:elem.text=str(v)
        return elem
    def rate(p):
        r=n(p,'rate');n(r,'timebase',30);n(r,'ntsc','FALSE')
    def frame(t):return round(t*.00003)
    root=ET.Element('xmeml',version='4')
    seq=n(root,'sequence',id='sequence-1')
    n(seq,'name',s['name']+' '+key);rate(seq)
    length=frame(doc['duration']);n(seq,'duration',length)
    tc0=n(seq,'timecode');rate(tc0);n(tc0,'string','00:00:00:00');n(tc0,'frame',0);n(tc0,'displayformat','NDF')
    media=n(seq,'media')
    video=n(media,'video');audio=n(media,'audio')
    fmt=n(n(video,'format'),'samplecharacteristics');rate(fmt)
    for k in ('width','height'):n(fmt,k,doc['canvas_config'][k])
    n(fmt,'anamorphic','FALSE');n(fmt,'pixelaspectratio','square');n(fmt,'fielddominance','none')
    import copy
    vf=copy.deepcopy(fmt)
    n(audio,'numOutputChannels',2)
    fmt=n(n(audio,'format'),'samplecharacteristics');n(fmt,'depth',16);n(fmt,'samplerate',48000)
    lanes={};subs=[];clips=[];warnings=[];channels={}
    def track(kind,i):
        for j in range(1,i+1):
            if (kind,j) not in lanes:lanes[kind,j]=n(video if kind=='video' else audio,'track')
        return lanes[kind,i]
    def clip(kind,idx,path,a,z,at,end,start):
        uid='clipitem-'+str(len(clips)+1)
        c=n(track(kind,idx),'clipitem',id=uid)
        if kind=='audio':c.set('premiereChannelType','stereo')
        n(c,'name',path.name);n(c,'enabled','TRUE');rate(c)
        rate22=float(z.get('speed',1))
        duration=max(start+round((end-at)*rate22),round((a.get('duration') or 0)*30))
        for k,v in [('duration',duration),('start',at),('end',end),('in',start),('out',start+round((end-at)*rate22))]:n(c,k,v)
        if kind=='video':n(c,'alphatype','straight' if path.suffix.lower()=='.mov' else 'none')
        f=n(c,'file',id='file-'+uid.split('-')[-1]);n(f,'name',path.name);n(f,'pathurl',path.as_uri().replace('file:///','file://localhost/'));rate(f)
        n(f,'duration',duration);fm=n(f,'media')
        if kind=='video':n(fm,'video').append(copy.deepcopy(vf))
        if kind=='audio':
            am=n(fm,'audio');am.append(copy.deepcopy(fmt));n(am,'channelcount',channels.get(path,1))
            source=n(c,'sourcetrack');n(source,'mediatype','audio');n(source,'trackindex',1)
        def effect(title,eid,params):
            effect=n(n(c,'filter'),'effect')
            for k,v in [('name',title),('effectid',eid),('effecttype','motion' if kind=='video' else 'audiolevels'),('mediatype',kind)]:n(effect,k,v)
            for name,value in params.items():
                par=n(effect,'parameter');n(par,'parameterid',name);n(par,'name',name)
                if isinstance(value,dict):
                    point=n(par,'value')
                    for k,v in value.items():n(point,k,v)
                elif isinstance(value,list):
                    for when,amount in value:
                        kf=n(par,'keyframe');n(kf,'when',when);n(kf,'value',amount)
                        n(n(kf,'interpolation'),'name','linear')
                else:n(par,'value',value)
        if kind=='audio':effect('Audio Levels','audiolevels',{'level':z.get('volume',1)})
        else:
            x=z['clip'];pos=x['transform']
            anim={k['property_type']:k['keyframe_list'] for k in z.get('common_keyframes',[]) if all(pt['curveType']=='Line' for pt in k['keyframe_list'])}
            def param(key,default,mult=1):
                return [(start+frame(pt['time_offset']),mult*pt['values'][0]) for pt in anim[key]] if key in anim else default
            effect('Basic Motion','basic',dict(scale=param('KFTypeScaleX',100*x['scale']['x'],100),rotation=param('KFTypeRotation',x.get('rotation',0)),center=dict(horiz=pos['x']/2,vert=-pos['y']/2)))
            if x['alpha']!=1:effect('Opacity','opacity',{'opacity':100*x['alpha']})
        if abs(rate22-1)>.00001:
            effect('Time Remap','timeremap',dict(speed=rate22*100))
            warnings.append('变速片段需在 Premiere 核对源出点')
        clips.append(dict(speed=rate22,lane=kind[0].upper()+str(idx),start=at,end=end,source=start,path=str(path)))
    original=max([int(t['name'][1:]) for t in doc['tracks'] if t['type']=='audio']+[0])+1
    for t in doc['tracks']:
        for z in t['segments']:
            r=z['target_timerange'];u=r['start'];v=u+r['duration']
            m=mats[z['material_id']]
            if t['type']=='text':
                subs.append(f"{len(subs)+1}\n{tc(u)} --> {tc(v)}\n"+json.loads(m['content'])['text']+'\n')
                continue
            path=Path(m['path']).resolve();a=assets[path]
            if stamp(path)!=a['stamp']:raise ValueError('素材已变更，请重新扫描')
            idx=int(t['name'][1:])
            args=(path,a,z,frame(u),frame(v),frame((z.get('source_timerange') or {}).get('start',0)))
            if z.get('common_keyframes'):warnings.append(t['name']+' 动画关键帧需人工核对')
            if path not in channels and a['type']!='image':
                result=subprocess.check_output(['ffprobe','-v','error','-select_streams','a:0','-show_entries','stream=channels','-of','csv=p=0',str(path)],timeout=20)
                channels[path]=int(result.strip() or 0)
            clip(t['type'],idx,*args)
            if t['type']=='video' and channels.get(path) and z.get('volume',1)>0:clip('audio',original+idx-1,*args)
    for (kind,idx),lane in lanes.items():
        n(lane,'enabled','TRUE');n(lane,'locked','FALSE')
        if kind=='audio':n(lane,'outputchannelindex',1)
    ET.indent(root)
    dest=folder/('PR-'+key)
    dest.mkdir()
    xml=dest/'sequence.xml';ET.ElementTree(root).write(xml,encoding='utf-8',xml_declaration=True)
    if subs:(dest/'captions.srt').write_text('\n'.join(subs),'utf-8-sig')
    import shutil
    entry=dest/'import-premiere.jsx'
    shutil.copyfile(Path(__file__).with_name(entry.name),entry)
    report=dict(importScript=str(entry),file=str(xml),frames=length,clips=clips,subtitles=len(subs),warnings=warnings,scope='30 fps 多轨 XML，字幕另附 SRT。请核对声道、动效及字幕样式。')
    (dest/'handoff.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),'utf8')
    return report

def verify(folder):
    from urllib.parse import unquote
    from collections import Counter
    folders=sorted(folder.glob('PR-*/handoff.json'), key=lambda f:f.stat().st_mtime_ns,reverse=True)
    if not folders:return dict(status='尚未导出')
    dest=folders[0].parent
    receipts=sorted(dest.glob('import-*.tsv'),key=lambda f:f.stat().st_mtime_ns,reverse=True)
    legacy=dest/'read.tsv'
    if not receipts and legacy.is_file():
        try:
            rows=[r.split(chr(9)) for r in legacy.read_text('utf-8-sig').splitlines() if r]
            ref=json.loads(folders[0].read_text('utf8'))
            if 'TIMELINE2' not in rows[0] or Path(rows[0][1]).parent!=Path(ref['file']).parent.parent:raise ValueError()
            fps=254016000000/int(rows[0][8])
            if abs(fps-30)>.001:raise ValueError()
            expected=Counter((x['lane'],x['start'],x['end'],x['source'],str(Path(x['path'])).casefold()) for x in ref['clips'])
            actual=Counter((x[0],round(float(x[1])*fps),round(float(x[2])*fps),round(float(x[4])*fps),str(Path(x[6])).casefold()) for x in rows[1:] if x[5]=='online')
            ok=actual==expected and len(rows)-1==sum(expected.values())
            return dict(status='PR 已保存回执 · 音视频剪点一致' if ok else 'PR 回执存在差异',project=rows[0][1],sequence=rows[0][5],count=sum(actual.values()),missing=list((expected-actual).elements())[:10],extra=list((actual-expected).elements())[:10],captions='旧版回执不含字幕，需在 PR 核对')
        except (ValueError,OSError,TypeError,KeyError,IndexError,ZeroDivisionError):return dict(status='旧版回执无法校验')
    if not receipts:return dict(status='已导出，等待 PR 导入回执',folder=str(dest))
    try:
        if receipts[0].stat().st_size>8000000:raise ValueError()
        reference=json.loads(folders[0].read_text('utf8'))
        rows=receipts[0].read_text('utf-8-sig').splitlines()
        tag,seq,captions=rows[0].split('\t')
        if tag!='AiDir22' or not seq:raise ValueError()
        expected=Counter((x['lane'],x['start'],x['end'],x['source'],str(Path(x['path'])).casefold()) for x in reference['clips'])
        actual=Counter()
        for row in rows[1:]:
            lane,a,b,c,path=row.split('\t')
            actual[(lane,int(a),int(b),int(c),str(Path(unquote(path))).casefold())]+=1
        ok=expected==actual and captions==('attached' if reference['subtitles'] else 'none')
        return dict(status='PR 回执轨道与剪点一致' if ok else 'PR 回执存在差异',sequence=unquote(seq),missing=list((expected-actual).elements())[:10],extra=list((actual-expected).elements())[:10],captions=captions)
    except (IndexError,ValueError,OSError,KeyError,TypeError):return dict(status='导入回执不完整，稍后刷新')
