"""Project-local zero-shot voices. Keep only a sample link, transcript and audition."""
import re
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path

from auto6 import read, save
import agent_jobs
import desk_media
import project_cut
import voice_reference
import voice_workbench as wb
import voice_suite as suite
from core import stamp

gpu = threading.Lock()
audition = '你好，这是一段声音克隆试听，请确认音色和语速。'


def sample(ref, clip=None):
    from studio_flow import run_worker
    voice_reference.verify(ref)
    try:
        data = run_worker(
            dict(
                op="cloneSample",
                source=ref["path"],
                span=ref.get("span"),
                clip=str(clip) if clip else None,
            ),
            75,
        )
    except subprocess.TimeoutExpired as e:
        raise ValueError('样声处理超时，请重新检查或使用较短的清晰人声。') from e
    voice_reference.verify(ref)
    return data


def inspect_sample(ref):
    if ref.get("type") == "audio" and ref["stamp"][0] > 25 * 1024**2 and not ref.get("span"):
        raise ValueError("样声超过 25 MB，请手动选取 5 至 15 秒。")
    data = sample(ref)
    data['version'] = ':'.join(map(str, ref['stamp']))
    return data


def folder(key):
    return desk_media.index_path(key).parent/'voices'


def load(key, uid, *, playback=False):
    if not isinstance(uid,str) or not re.fullmatch('[a-f0-9]{32}',uid):
        raise ValueError('请选择本项目的克隆音色。')
    path = folder(key)/uid/'profile.json'
    if not path.is_file():
        raise ValueError('项目音色未找到，请重新选择。')
    v = read(path)
    if v['id'] != uid or v['project'] != key:
        raise ValueError('克隆音色与当前项目不符。')
    if not playback:
        suite.check_profile(v)
    return v


def preview(key, uid):
    project_cut.load(key)
    v = load(key,uid, playback=True)
    return dict(type='audio',path=str(folder(key)/uid/'preview.wav'),stamp=v['previewStamp'])


def public(v):
    return dict(id=v['id'],name=v['name'],role=v['role'],referenceId=v['referenceId'],created=v['created'],
                tags=v.get('tags',[]),favorite=v.get('favorite',False),
                engine=v['engine'],mode=v.get('mode','hifi'),style=v.get('style',''))


def inventory(key):
    engines = suite.status()
    retired = 0
    voices, archived = [], []
    for path in folder(key).glob('*/profile.json'):
        try:
            v = load(key, path.parent.name, playback=True)
            try:
                suite.check_profile(v)
            except ValueError:
                retired += 1
                continue
            (archived if v.get("archived") else voices).append(public(v))
        except (ValueError, OSError, KeyError):
            continue
    return dict(
        archived=archived,
        voices=sorted(voices, key=lambda v: v["created"], reverse=True),
        error=engines[0]["error"],
        engines=engines,
        retired=retired,
        busy=gpu.locked(),
        **wb.public(key),
    )


def handle(b, lock, *, stem=None):
    suite.check_request(b)
    if b["op"] == "speakClone" and b.get("cast") is not None:
        from voice_ensemble import render as ensemble

        return ensemble(b, lock)
    key = b['key']
    cloning = b['op']=='cloneVoice'
    with lock:
        _, plan = project_cut.load(key)
        if b['op']=='voiceClones':
            return inventory(key)
        if b.get('confirmed') is not True:
            raise ValueError('请确认已取得样声使用授权并手动操作。')
        opt=suite.options(b)
        reuse=None
        if cloning:
            engine=suite.checked_engine(b)
            ref = wb.voice_asset(key,b.get('reference'))
            if b.get('version') != ':'.join(map(str,ref['stamp'])):
                raise ValueError('样声已变动，请重新检查。')
            prompt = b.get('prompt') or ''
            if not isinstance(prompt, str) or len(prompt)>500 or (
                opt["mode"] == "hifi" and not re.search(r"\w",prompt)
            ):
                raise ValueError('请核对所选样声片段的原文（最多 500 字）。')
            text, speed = str(b.get('audition','')).strip()[:100] or audition, 1
        else:
            if plan and b.get('shot') and not any(s.get('slateId') == b['shot'] for s in plan['shots']):
                raise ValueError('镜头未匹配，请刷新后重新选择。')
            v = load(key,b.get('cloneId'))
            if v.get("archived"):
                raise ValueError("音色已归档，请先恢复。")
            profile = wb.config(key)["roles"].get(str(b.get("role", "旁白")))
            if profile:
                opt["profile"] = profile
            if b.get("fit", (profile or {}).get("fit")) is True and plan and not b.get("free"):
                opt['fit']=next((s['duration'] for s in plan['shots'] if s.get('slateId')==b.get('shot')),None)
            engine=suite.checked_engine(v)
            if b.get('engine',engine)!=engine:raise ValueError('音色和引擎不匹配，请重新选择。')
            opt['mode']=v.get('mode','hifi')
            ref = wb.voice_asset(key,v['referenceId'])
            if ref['stamp'] != v['stamp'] or ref['path'] != v['path']:
                raise ValueError('原样声已变动，请重新生成克隆音。')
            prompt = v['prompt']
            text = b.get('text')
            if not isinstance(text,str) or not re.search(r'\w',text):
                raise ValueError('请在台词框中输入需要朗读的文字。')
            speed = float(b.get("speed", (profile or {}).get("speed", 1)))
            opt["words"] = (
                chr(10).join([wb.shared_words(), wb.config(key)["words"], opt["words"]]).strip()
            )
            if not 0.7 <= speed <= 1.3:
                raise ValueError("语速应在 0.7 至 1.3 倍之间。")
            reuse=suite.retry_source(key,b,text,v['id'])
        voice_reference.verify(ref)
    role = str(b.get('role') or '旁白')[:48]
    if not gpu.acquire(blocking=False):
        raise ValueError('本机正在合成其他声音，请等当前任务结束后再试。')
    try:
        with tempfile.TemporaryDirectory(prefix='dir-voice-',dir=suite.home/'tmp') as tmp:
            clip = Path(tmp)/'sample.wav'
            source = b if cloning else v
            if source.get("manual"):
                ref = dict(ref, span=[source["start"], source["end"]])
            interval=sample(ref,clip)
            if any(interval[k] != source.get(k) for k in ('start','end')):
                raise ValueError('样声片段已变更，请重新检查并生成克隆音。')
            result,segments=suite.compose(engine,clip,prompt,text,speed,opt,Path(tmp),reuse,cloning)
            uid, now = uuid.uuid4().hex, time.time()
            with lock:
                project_cut.load(key)
                current=wb.voice_asset(key,ref['id'])
                voice_reference.verify(ref)
                if current['path'] != ref['path'] or current['stamp'] != ref['stamp']:
                    raise ValueError('样声关联已改变，未采用本次结果，请重试。')
                if cloning:
                    path = folder(key)/uid
                    path.mkdir(parents=True)
                    dest = path/'preview.wav'
                    shutil.copyfile(result,dest)
                    title = str(b.get("name", "")).strip()[:64] or " · ".join(
                        (role, Path(ref["path"]).stem, time.strftime("%m%d %H:%M:%S"))
                    )
                    v = dict(
                        id=uid, project=key, engine=engine, mode=opt["mode"], style=opt["style"],
                        name=title, role=role, referenceId=ref["id"], path=ref["path"],
                        stamp=ref["stamp"], created=now, manual=bool(b.get("manual")),
                        prompt=prompt, previewStamp=stamp(dest), **interval,
                    )
                    save(path/'profile.json',v)
                    return dict(voice=public(v))
                if stem is not None:
                    wb.frame_aligned_take(result, stem)
                    return
                path = agent_jobs.folder(key)/uid
                path.mkdir()
                dest = path/('voice-'+uid[:10]+'.wav')
                wb.frame_aligned_take(result,dest)
                media = agent_jobs.register(key,dest)
                job = dict(project=key,job=uid,role=role,kind='voice',shot=b.get('shot',''),text=text,
                           referenceId=ref['id'],cloneId=v['id'],speed=speed,status='ready',
                           uid=media['id'],stamp=media['stamp'],free=bool(b.get('free')),created=now,engine=engine,segments=segments,
                           words=opt['words'],style=opt['style'],parent=b.get('repair'),duration=media['duration'])
                save(path/'request.json',job)
                return dict(uid=media['id'],job=uid)
    finally:
        gpu.release()
