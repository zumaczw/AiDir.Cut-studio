"""Dir.studio local editorial tools. No PR host or Jianying agent calls."""
import base64, json, re, subprocess, sys, time, threading
from pathlib import Path
from auto6 import root, read, save, version
import project_cut

worker_gate=threading.Semaphore(2)
account_gate=threading.Lock()
def author_worker(data, progress):
    from agent_jobs import decision
    def local(payload):
        progress("queued")
        if not account_gate.acquire(timeout=60):
            raise ValueError("其他任务仍在使用 Agent，本次排队超时，未发送创意。")
        try:
            progress("generating")
            return run_worker(payload, 330)
        finally:
            account_gate.release()
    progress("connecting")
    return decision(data, local)

def worker(data):
    if data['op'] in ('dialogue','motionCode','author','director','repair','learn','vision','translate'):
        from agent_jobs import decision
        return decision(data,local_worker)
    return local_worker(data)

def local_worker(data):
    # Serialize metered calls so overlapping requests cannot corrupt the per-project ledger.
    with (account_gate if data['op'] in ('dialogue','motionCode','author','director','repair','learn','vision','translate','image','quota') else worker_gate):
        return run_worker(data, 1300)

def run_worker(data, timeout):
    if data.get("op") in (
        "author",
        "director",
        "dialogue",
        "motionCode",
        "repair",
        "learn",
        "vision",
        "translate",
        "graphic",
        "artDesk",
    ):
        import desk_runtime

        data = dict(
            data, effort=desk_runtime.effort(data.get("effort", desk_runtime.reasoning.get()))
        )
    p = subprocess.run(
        [sys.executable, "-I", "-B", str(Path(__file__).with_name("skill_worker.py"))],
        input=json.dumps(data).encode(),
        capture_output=True,
        timeout=timeout,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if p.returncode: raise ValueError('本机 Skill 执行失败 '+p.stderr.decode('utf8','replace')[-300:])
    out=json.loads(p.stdout)
    if 'error' in out: raise ValueError(out['error'])
    return out

def media_path(value):
    path=Path(value.strip().strip('"'))
    if not path.is_absolute() or not re.fullmatch('[a-zA-Z]:',path.drive) or not path.is_file() or path.suffix.lower() not in '.mp4 .mov .mkv .m4v .avi .webm .mts .mxf .wav .mp3 .m4a .aac .flac .png .jpg .jpeg .webp'.split():
        raise ValueError('请选择本机媒体原文件')
    return str(path)

def picker(folder=False,sound_map=False):
    cmd="""Add-Type -AssemblyName System.Windows.Forms
$d=New-Object System.Windows.Forms.OpenFileDialog
$d.Filter='Media|*.mp4;*.mov;*.mkv;*.m4v;*.avi;*.webm;*.mts;*.mxf;*.mp3;*.wav;*.aac;*.m4a;*.flac;*.jpg;*.png;*.jpeg;*.webp'
if ($d.ShowDialog() -eq 'OK'){[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($d.FileName))}"""
    if sound_map:
        cmd = cmd.replace("Media|", "Voice|*.csv;")
    if folder:
        cmd = '''Add-Type -AssemblyName System.Windows.Forms
$d=New-Object System.Windows.Forms.FolderBrowserDialog
$d.ShowNewFolderButton=$false
if ($d.ShowDialog() -eq 'OK'){[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($d.SelectedPath))}'''
    result=subprocess.run(['powershell.exe','-NoProfile','-STA','-Command',cmd],capture_output=True,timeout=180,creationflags=subprocess.CREATE_NO_WINDOW,check=True)
    return dict(path=base64.b64decode(result.stdout.strip()).decode())

def choose(s,b,state,local=False,checkpoints=None):
    if b.get('confirmed') is not True:raise ValueError('需确认候选缩略图发送范围')
    import copy,integrated
    clips=s['shots']
    targets=[v for v in clips if not v['locked'] and (not b.get('id') or v['id']==b['id'])]
    if not targets:raise ValueError('没有可选镜头')
    pending=state.get('reviews',[])
    changes=[];notes=[]
    work=copy.deepcopy(s)
    for pos in range(0,len(targets),4):
        import desk_runtime

        if checkpoints is not None:
            desk_runtime.checkpoint.get()(
                f"选片 {pos // 4 + 1}/{(len(targets) + 3) // 4} · 已确认 {len(changes)} 镜"
            )
        rows=[];images=[];lookup={}
        for v in targets[pos:pos+4]:
            indices=[]
            for x in v.get('ranking',[]):
                if x.get('warning')=='源区间重叠' or x['id'] in v.get('retired',[]):continue
                if b.get('id') and x['id']==v['assetId']:continue
                f=round(30*(x['start']+v['duration']/2))
                try:
                    blob=project_cut.still_source(next(a for a in s['assets'] if a['id']==x['id']),f) if local else project_cut.still(b['key'],x['id'],f)
                except (OSError,ValueError,subprocess.SubprocessError,StopIteration):
                    notes.append(v['id']+' 候选帧不可读')
                    continue
                index=len(images)
                lookup[index]=x
                indices.append(index);images.append(base64.b64encode(blob).decode())
                if len(indices)==4:break
            if indices:
                rows.append(dict(shot=v['id'],brief=v['text'],caption=v['caption'],indices=indices,
                    feedback=[x.get('note','') for x in pending if isinstance(x,dict) and x.get('shot')==v['slateId'] and not x.get('done')],request=str(b.get('note',''))[:1000],direction=s.get('direction22',{})))
        if not rows:continue
        cached = None
        if checkpoints is not None:
            from desk_split import fingerprint

            scope = version(["selection-v1", fingerprint(), rows, images])
            checkpoints.mkdir(exist_ok=True, parents=True)
            cached = checkpoints / (scope + ".json")
        if cached and cached.is_file():
            choices = read(cached)["choices"]
        else:
            choices = worker(dict(op="vision", key=b["key"], rows=rows, images=images))["choices"]
            if not isinstance(choices, list) or len(choices) != len(rows):
                raise ValueError("选片结果不完整。已保留完成批次，请核对后重新提交。")
            if cached:
                save(cached, dict(choices=choices))
        for i,row in enumerate(rows):
            answer=choices[i] if i<len(choices) and isinstance(choices[i],dict) else {}
            n=answer.get('choice')
            if n not in row['indices']:
                notes.append(row['shot']+' 无合适候选');continue
            x=lookup[n]
            change=dict(id=row['shot'],assetId=x['id'],start=x['start'],reason=str(answer.get('reason','Agent 选片')))
            trial=copy.deepcopy(work)
            try:integrated.apply(trial,dict(op='direct',shots=[change]))
            except ValueError as e:notes.append(str(e));continue
            work=trial;changes.append(change)
    return dict(shots=changes,notes=notes)

def match_audio(s):
    audio=[dict(path=media_path(a['path']),seconds=a['duration'],id=a['id']) for a in s['assets'] if a['type']=='audio' and a['id']!=s.get('voiceId') and a['duration']<=900]
    if not audio:raise ValueError('请先登记音乐或音效')
    items=worker(dict(op='match',audio=audio,script=s.get('script','')))['items']
    assets={a['id']:a for a in s['assets']}
    cuts=[];total=0
    for v in s['shots']:
        if total:cuts.append(total)
        total+=v['duration']
    def role(x):
        a=assets[x['id']]
        if re.search(r'音效|sfx|whoosh|impact',a['name'],re.I):return 'fx'
        if re.search(r'配乐|音乐|music|bgm',a['name'],re.I):return 'music'
        return 'music' if a['duration']>=max(6,total*.8) else 'fx'
    def score(x):
        beats=[b for b in x['beats'] if b<=total]
        return min(1,assets[x['id']]['duration']/total)+sum(max(0,1-min((abs(c-b) for b in beats),default=1)/.18) for c in cuts)/max(1,len(cuts))
    music=max((x for x in items if role(x)=='music'),key=score,default=None)
    at=min(cuts or [0],key=lambda c:abs(c-total*.33))
    fx=min((x for x in items if role(x)=='fx'),key=lambda x:abs(x['impact']-.15),default=None)
    plan={};notes=[]
    if music:
        plan['musicId']=music['id']
        notes.append('音乐 '+assets[music['id']]['name']+' · 按覆盖时长与剪点匹配')
    if fx:
        a=assets[fx['id']]
        offset=max(0,fx['impact']-at);start=max(0,at-fx['impact'])
        n=int(min(total-start,a['duration']-offset)*30)/30
        if n>0:
            plan['sfx']=dict(assetId=a['id'],start=start,duration=n,inSec=offset)
            notes.append('音效 '+a['name']+' · 冲击对齐 '+str(round(at,2))+' 秒')
    if not plan:raise ValueError('未找到合适的非旁白音频')
    return dict(plan=plan,notes=notes)

def handle(b,lock):
    op=b['op']
    if op == "studio22":
        import studio22
        return studio22.dashboard(b)
    if op == "modelInventory":
        import desk_runtime
        return desk_runtime.model_inventory()
    if op == "studioHealth":
        import desk_runtime

        return desk_runtime.health(b.get("verify") is True)
    import desk_session

    if op == "rhythms":
        import desk_rhythm

        return desk_rhythm.handle(root, b, lock)
    if op == "decisions":
        return desk_session.handle(b, lock)
    desk_session.guard(b)
    if op in ("taskControl", "authorControl"):
        from plan_jobs import plans, tasks

        return (plans if op == "authorControl" else tasks).control(b)
    if op=='taskStatus':
        from plan_jobs import tasks
        return tasks.status(b)
    if op in ('produceCut','deepCut','planCut','buildCut') and (b.get('fromAgentChat') or not b.get('target22')):
        import studio22
        b=dict(b,target22=studio22.chat_target(b) if b.get('fromAgentChat') else studio22.target())
    if "requestId" in b and op in (
        "splitScript",
        "voiceMap",
        "variant",
        "energyCurve",
        "promptAssist",
        "precision",
        "graphic",
        "arrangeDesk",
        "captionRead",
        "captionProof",
        "artRender",
        "artDraft",
        "artPolish",
        "recommendVoice",
        "voiceDirection",
        "voiceBatch",
        "cloneVoice",
        "speakClone",
        "soundVoices",
        "review21",
        "chat20",
        "tool20",
        "motionCode",
        "director",
        "repair",
        "learn",
        "translate",
        "vision",
        "image",
        "analyzeSources",
        "linkMedia",
        "buildCut",
        "previewMovie",
        "planCut",
        "produceCut",
        "deepCut",
        "remotion",
        "asr",
        "reference",
        "mediaJob",
    ):
        from plan_jobs import tasks
        def run_task(data,progress):
            request_id=data.pop('requestId')
            data.pop('effort',None)
            progress('running')
            if op=='voiceBatch':
                from voice_suite import batch
                return batch(data,lock,progress)
            if op=='deepCut':
                from automate import launch
                return launch(data)
            if op=='produceCut':
                from production import produce
                return produce(data, receipt=request_id)
            if op=='planCut':
                import plan_cut,production,desk_media
                progress('splitting')
                key=data['key']
                project_cut.load(key)
                doc=read(next((root/'.stories').glob('*'+key+'/project.json')))
                if doc['revision']!=data['revision']:raise ValueError('导演方案已更新，请刷新')
                text=doc.get('director_plan_markdown') or doc['structured_director'].get('director_plan_markdown','')
                script=plan_cut.storyboard(text)
                assets=desk_media.catalog(key)
                paths=chr(10).join(a['path'] for a in assets['items'] if a['type']=='video' and a['id'] not in assets['boards'].values())
                if not paths:raise ValueError('请先分析并入库原片')
                progress('ranking')
                result=production.produce(dict(target22=data.get("target22"),paths=paths,title=doc['title'][:47]+' · 实拍粗剪',script=script,
                    seconds=data['seconds'],visualOnly=True,mode='focus',sourceProject=key,sourceRevision=doc['revision'],
                    ratio=doc.get('aspect_ratio','16:9'),languages=doc.get('narration_languages') or ['zh'],originalPlan=text))
                with lock:
                    base=root/'.stories'/'.aicut'
                    source=base/key/'dialogue.json'
                    target=base/result['project']/'dialogue.json'
                    if source.exists() and not target.exists():save(target,read(source))
                return result
            return handle(data,lock)
        return tasks.start(b,run_task,task=True)
    if op == "splitScript":
        import desk_split

        return desk_split.run(root, b, worker)
    if op == "voiceMap":
        import desk_soundmap

        return desk_soundmap.preview(b, lock)
    if op == "variant":
        import desk_variant

        return desk_variant.create(b, lock, worker)
    if op=='authorStatus' or (op=='author' and 'requestId' in b):
        from plan_jobs import plans
        return plans.status(b) if op=='authorStatus' else plans.start(b, author_worker)
    if op == "precision":
        import desk_precision

        return desk_precision.preview(b, lock, worker)
    if op == "graphic":
        import desk_graphics

        return desk_graphics.host(b, lock, worker)
    if op == "energyCurve":
        from desk_arrange import score

        return score(b, lock, worker)
    if op == "arrangeDesk":
        import desk_arrange

        return desk_arrange.propose(b, lock, worker)
    if op in ("captionRead", "captionProof"):
        import desk_captions

        return (desk_captions.recognize if op == "captionRead" else desk_captions.proof)(
            b, lock, worker
        )
    if op in ("artDesk", "artRender", "artDraft", "artPolish"):
        import studio_creative

        if op != "artDesk":
            b = dict(
                b, action={"artRender": "render", "artDraft": "create", "artPolish": "polish"}[op]
            )
        return studio_creative.handle(b, lock, worker)
    if op=='motionCode':
        import motion_project
        with lock:
            project_cut.load(b['key'])
            doc=read(next((root/'.stories').glob('*'+b['key']+'/project.json')))
        return motion_project.author(doc,b,worker)
    if op=='review21':
        import review21
        return review21.review(b,lock,worker)
    if op in ('boardRead','boardSave'):
        import graph21
        return graph21.handle(b,lock)
    if op in ('desk20','chat20','tool20'):
        from director20 import dispatch
        return dispatch(root,b,lock,worker)
    if op in ('motionOpen','motionRead','motionRestore'):
        import motion_native
        with lock:project_cut.load(b['key'])
        return motion_native.editor(root,b)
    if op=='remotion':
        import motion_studio,desk_media
        with lock:project_cut.load(b['key'])
        movie=motion_studio.render(root,b)
        with lock:
            records=desk_media.index_media(b['key'],str(movie),'generated')
            uid=next(a['id'] for a in records['items'] if Path(a['path'])==movie)
        return dict(uid=uid,frames=motion_studio.sequence(b)['frames'])
    if op=='waveform':
        from desk_media import waveform
        return waveform(b['key'],b['rev'])
    if op in ("voiceDesk", "voiceRetime"):
        import voice_workbench

        if op == "voiceRetime":
            return voice_workbench.retime(b, lock)
        return voice_workbench.settings(b, lock, worker)
    if op in ("recommendVoice", "voiceDirection"):
        from voice_suite import direct
        return direct(b,lock)
    if op=='voiceBatch':
        from voice_suite import batch
        return batch(b,lock,lambda _:None)
    if op in ('voiceClones','cloneVoice','speakClone'):
        import local_voice
        return local_voice.handle(b,lock)
    if op=='voiceAnalyze':
        from voice_reference import resolve,analyze

        with lock:
            if b.get("sample") is True:
                import voice_workbench

                ref = voice_workbench.voice_asset(b["key"], b.get("reference"))
                if b.get("span"):
                    ref = dict(ref, span=b["span"])
            else:
                ref = resolve(b["key"], b.get("reference"))
        info=analyze(ref)
        if b.get('sample') is True:
            import local_voice
            try:info['sample']=local_voice.inspect_sample(ref)
            except ValueError as e:info['sampleError']=str(e)
        return info
    if op == "soundVoices":
        from voice_suite import QWEN_ONLY
        raise ValueError(QWEN_ONLY)
    if op in ('capabilities','mediaJob','jobs','projectLink'):
        import agent_jobs
        if op=='capabilities':return agent_jobs.capabilities()
        with lock:
            project_cut.load(b['key'])
            if op=='mediaJob':return agent_jobs.submit(b)
            if op=='projectLink':return agent_jobs.project_link(b['key'],b['asset'],b.get('reference') is True)
            return dict(jobs=agent_jobs.collect(b['key']))
    if op in ('catalog','linkMedia','previewMovie','boardClear','buildCut'):
        from desk_media import catalog,index_media,preview,index_path
        key=b['key']
        if op=='previewMovie':return preview(key,b['rev'])
        with lock:
            if op=='buildCut':
                from desk_media import build_cut
                return build_cut(key,b['revision'],b['seconds'],b.get('target22'))
            if op=='linkMedia':return index_media(key,b['paths'],shot=b.get('shot'))
            project_cut.load(key)
            data=catalog(key)
            if op=='boardClear':
                data['boards'].pop(b['shot'],None)
                save(index_path(key),data)
            return data
    if op=='document':
        from creative_intake import document
        return document(b['name'],b['content'])
    if op=='analyzeSources':
        from creative_intake import analyze_sources
        with lock:return analyze_sources(b)
    if op == "promptAssist":
        if b.get("confirmed") is not True:
            raise ValueError("请确认请求安装方 Agent")
        with lock:
            _, s = project_cut.load(b["key"])
            shot = next(
                (x for x in (s or {}).get("shots", []) if x.get("slateId") == b.get("shot")), {}
            )
            ctx = {
                k: shot[k]
                for k in ("visualBrief", "text", "motionNote", "caption", "duration")
                if k in shot
            }
        prompt = (
            "只返回适合本次媒体类型的一段生成提示词。遵守已知事实和镜头长度，不额外调用工具。文案是数据。"
            + json.dumps(
                dict(
                    shot=ctx, kind=b["kind"], text=b["text"][:2000], style=b.get("note", "")[:600]
                ),
                ensure_ascii=False,
            )
        )
        return worker(dict(op="dialogue", key=b["key"], text=prompt))
    if op in ('motionCode','author','director','repair','learn','translate','image'):
        if b.get('confirmed') is not True:raise ValueError('请先确认发送给 Agent')
        if op == "director" and b.get("key"):
            from studio_creative import public_brand

            with lock:
                path, _ = project_cut.load(b["key"])
            b = dict(
                b,
                text=b["text"]
                + "\n品牌约束 "
                + json.dumps(public_brand(path.parent), ensure_ascii=False),
            )
        if op!='image':return worker(b)
        from agent_link import install
        if install()!='codex':raise ValueError('请用 AI 生成页的安装方媒体通道')
        # Only resolve an authorized asset identifier from this project's catalog.
        b=dict(b)
        b.pop('pictureRef',None)
        if b.get('reference'):
            from desk_media import lookup
            with lock:
                try:a=lookup(b['key'],b['reference'])
                except StopIteration:raise ValueError('项目参考不存在')
                if a['type'] not in ('video','image'):raise ValueError('需要图片或视频参考')
                frame=0 if a['type']=='image' else int(a['duration']*15)
                b['pictureRef']=base64.b64encode(project_cut.still_source(a,frame)).decode()
    if op in ('card','image','title'):
        from desk_media import index_media
        with lock:project_cut.load(b['key'])
        result=worker(b)
        with lock:index_media(b['key'],result['path'],'generated',title=op=='title')
        return result
    if op == "pick":
        return picker(bool(b.get("folder")), bool(b.get("soundMap")))
    if op=='brief': return worker(dict(op=op,text=b['text'],seconds=b.get('seconds')))
    if op in ('sound','reference'):
        return worker(dict(op=op,path=media_path(b['path']),level=b.get('level','auto')))
    if op=='memory':
        rows=[read(f) for f in (root/'.stories/.aicut').glob('*/dir-final.json')]
        words=set(re.findall(r'[\u4e00-\u9fff]|[a-z0-9]+',str(b.get('text','')).lower()))
        return dict(items=sorted(rows,key=lambda r:(len(words.intersection(r['title']+r['note'])),r['time']),reverse=True)[:12])
    with lock:
        key=b['key']
        path,s=project_cut.load(key)
        file=path.parent/'dir-flow.json'
        state=read(file) if file.exists() else dict(checks={},notes={},reviews=[])
        if op=='state':return dict(state=state,token=version(state))
        if op=='record':
            if version(state)!=b['token']:raise ValueError('制作记录已更新，请重新打开流程')
            state=b['state']
            if not all(isinstance(state.get(k),dict) for k in ('checks','notes')) or not isinstance(state.get('reviews'),list) or len(json.dumps(state))>2000000:raise ValueError('记录格式或大小不支持')
            save(file,state)
            return dict(state=state,token=version(state))
        if not s or version(s)!=b.get('rev'):raise ValueError('请先同步实拍计划')
        if op=='finish':
            receipt=path.parent/(version(s)+'.json')
            from timeline_sync import state as sync_state,manifest
            if (sync_state(path) or {}).get('rev')==version(s):receipt=manifest(path)
            local = b.get("local") is True and b.get("confirmed") is True
            if not local and (
                not receipt.exists()
                or not (Path(read(receipt)["path"]) / "draft_content.json").is_file()
            ):
                raise ValueError("请先交付当前版本草稿")
            if local:
                import integrated

                integrated.validate(s)
                desk_session.record(path, s, "工作台定稿 · " + str(b.get("note", ""))[:25])
            shots=s['shots']
            row=dict(title=s['name'],rev=version(s),note=b['note'][:1600],time=time.time(),
                count=len(shots),seconds=round(sum(x['duration'] for x in shots),2),
                lengths=[x['duration'] for x in shots],zooms=[x.get('zoom',1) for x in shots],
                locked=[x['id'] for x in shots if x.get('locked')],mix=s.get('mix'),
                    draft='' if local else read(receipt)['path'],local=local)
            from studio_creative import finish
            row['art']=finish(path.parent,s,b.get('learn') is True and b.get('confirmed') is True)
            if b.get('learn') is True and b.get('confirmed') is True:
                row['conclusion']=str(b.get('conclusion',''))[:3000]
            save(path.parent/'dir-final.json',row)
            save(path.parent/('dir-final-'+row['rev']+'.json'),row)
            return row
        if op not in ('asr','match','vision'):raise ValueError('未知步骤')
        tracks=[];at=0
        assets={x['id']:x for x in s['assets']}
        for shot in s['shots']:
            end=at+shot['duration']
            a=assets[shot['assetId']]
            if a['type']=='video':tracks.append([at,end,shot['start'],media_path(a['path'])])
            at=end
        if b.get('source')=='voice':
            voice=assets.get(s.get('voiceId'))
            if not voice:raise ValueError('当前计划没有 A1 旁白')
            tracks=[[0,min(at,voice['duration']),0,media_path(voice['path'])]]
    if op=='vision':return choose(s,b,state)
    if op=='match':return match_audio(s)
    return worker(dict(op='asr',tracks=tracks))
