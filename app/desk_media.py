"""Project-scoped direct links, storyboard artwork and derived review renders."""
from pathlib import Path
import tempfile
import re

from auto6 import read, save, version, root, studio
import project_cut


def index_path(key):
    if not re.fullmatch('[a-f0-9]{32}', key):
        raise ValueError('项目编号无效')
    return root/'.stories'/'.aicut'/key/'desk-media.json'


def catalog(key):
    p = index_path(key)
    return read(p) if p.is_file() else dict(items=[], boards={})


def lookup(key, uid):
    _, s = project_cut.load(key)
    linked = (s or {}).get('assets', []) + catalog(key)['items']
    return next(a for a in linked if a['id'] == uid)


def index_media(key, paths, origin='linked', shot=None, title=False):
    import core
    from production import files
    project_cut.load(key)
    core.probe = __import__('pathlib').Path(__import__('shutil').which('ffprobe') or 'ffprobe.exe')
    candidates = files(paths)
    items = core.scan(candidates)
    if not items:
        raise ValueError('未发现可读的图片、视频或音频，请检查路径')
    if shot and (len(items)!=1 or items[0]['type']!='image'):
        raise ValueError('请选择一张分镜图片')
    # Image-board links and generated previews do not need a semantic search.
    warning = ''
    visual = [item for item in items if item['type']!='audio']
    if visual and not shot and origin=='linked':
        from creative_intake import visual_evidence
        try:
            labels, evidence = visual_evidence(visual)
            for scores, item in evidence:
                item['tags']=[labels[int(i)] for i in scores.argsort()[-2:][::-1]]
        except (OSError,ValueError,RuntimeError,ImportError) as err:
            warning='已读取媒体，画面标签分析失败。'+str(err)[:100]
    data = catalog(key)
    old = {a['id']:a for a in data['items']}
    for item in items:
        prev=old.get(item['id'], {})
        item['origin']='generated' if origin=='generated' or prev.get('origin')=='generated' else 'linked'
        if title or prev.get('alphaTitle'):
            item['alphaTitle']=True
        if 'tags' in prev and 'tags' not in item and prev['stamp']==item['stamp']:
            item['tags']=prev['tags']
        old[item['id']] = item
    data['items']=list(old.values())
    if shot:
        data['boards'][shot]=items[0]['id']
    save(index_path(key),data)
    return dict(**data, warning=warning, found=len(items), skipped=len(candidates)-len(items))


def preview(key, rev):
    import integrated
    from writer import write
    from preview8 import render
    from automate import audit_video
    _,s = project_cut.load(key)
    if not s or version(s)!=rev:
        raise ValueError('当前剪辑已改变，请刷新后再预览')
    integrated.validate(s)
    folder=root/'wip'/'reviews'/key/rev
    folder.mkdir(parents=True,exist_ok=True)
    out=folder/'review.mp4'
    if not out.is_file():
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            temp=Path(tmp)/'review.mp4'
            render(write(s,tmp),temp)
            audit_video(temp,sum(round(x['duration']*30) for x in s['shots']))
            if version(project_cut.load(key)[1])!=rev:
                raise ValueError('预览期间项目发生改动，请重新生成')
            temp.replace(out)
    return dict(ready=True,rev=rev)


def build_cut(key, revision, seconds, target=None):
    """Attach the original files to an existing structured script, once only."""
    from core import empty, shot
    from production import rank_shots
    import integrated
    path, existing = project_cut.load(key)
    if existing is not None:
        raise ValueError('此项目已有剪辑，请刷新后继续')
    source = next((root/'.stories').glob('*'+key+'/project.json'))
    doc = read(source)
    if doc['revision'] != revision:
        raise ValueError('脚本已更新，请刷新后再匹配')
    script = doc['structured_director'].get('director_script') or {}
    rows = [(scene['title'], row) for scene in script.get('scenes',[]) for row in scene['shots']]
    if not rows:
        raise ValueError('请先在场景与片段编辑中建立分镜，再按镜匹配素材')
    duration = round(float(seconds)*30)/30
    if not 1<=duration<=30:
        raise ValueError('每镜请设置 1 至 30 秒')
    data = catalog(key)
    art_ids = set(data['boards'].values())
    assets = [a for a in data['items'] if a['id'] not in art_ids]
    video = next((a for a in assets if a['type']=='video'),None)
    if not video:
        raise ValueError('请先关联实拍视频')
    s=empty((doc.get('title') or '实拍项目')[:30]+' '+key[:6])
    import studio22
    s.update(target22=target or studio22.target(),slateProject=key,revision=revision,assets=assets,
             mix=dict(music=32,fx=75,inSec=0,outSec=0))
    for i,(scene,row) in enumerate(rows):
        text=row['action'].split(' · ',1)[-1]
        v=shot(i,video,text or scene,0,duration,[])
        v.update(slateId=row['id'],scene=scene,visualBrief=text,zoom=1,captionY=-.7,
                 caption='',customCaption='',captionBase=text)
        s['shots'].append(v)
    s['script']='\n'.join(v['text'] for v in s['shots'])
    import aidir_core
    s['direction22']=aidir_core.brief('',s['script'],'剪辑')
    rank_shots(s)
    integrated.validate(s)
    if path.exists() or read(source)['revision']!=revision:
        raise ValueError('选片期间工程已改变，未写入时间线')
    save(path,s)
    import studio22
    return dict(count=len(rows),draft22=studio22.draft(path,s))


def waveform(key,rev):
    from screened import local_preview
    from preview8 import ff
    import subprocess,numpy as np
    _,plan=project_cut.load(key)
    if not plan or version(plan)!=rev:raise ValueError('时间线已变化')
    file=local_preview(key,rev)
    if not file:return dict(peaks=[])
    # Decode the local review mix only. Never write a derivative of a source audio file.
    result=subprocess.run([str(ff),'-loglevel','error','-i',str(file),'-vn','-ac','1','-ar','2400','-f','s16le','-'],
                          capture_output=True,timeout=40)
    samples=np.abs(np.frombuffer(result.stdout,dtype='<i2').astype(float))
    if not samples.size:return dict(peaks=[])
    step=max(1,int(np.ceil(len(samples)/4000)))
    heights=np.maximum.reduceat(samples,np.arange(0,len(samples),step))
    return dict(peaks=(heights*(100/max(float(heights.max()),200))).astype(int).tolist())

