import json,os,sys,subprocess,uuid,threading
from pathlib import Path
import aidir_core as ac
from auto6 import root,read,save
guard=threading.RLock()
def hosts():
    cfg=root/'wip/hosts.json'
    return read(cfg) if cfg.exists() else ['jy']
def chat_target(b):
    enabled=hosts()
    chosen=b.get('target22')
    if not chosen and {'pr','jy'}.issubset(enabled):
        raise ValueError('当前剪辑项目要生成的是 Premiere 工程，还是剪映工程？')
    if chosen=='preview' or chosen in enabled:
        return chosen
    if not chosen and len(enabled)==1:
        return enabled[0]
    raise ValueError('请指定已安装的剪辑目标')

def target():
    pref=root/'wip'/'target22.json'
    enabled=hosts()
    selected=read(pref) if pref.exists() else None
    return selected if selected in enabled+['preview'] else ('preview' if len(enabled)>1 else enabled[0])
def draft(p,s):
    import timeline_sync as ts
    if s.get('target22')=='preview':return dict(status='仅预览')
    if 'jy' not in hosts() or s.get('target22','jy')!='jy':return {'status':'PR 工作台，未写剪映'}
    with guard:
        old=ts.state(p)
        if old:return dict(status='已有同步记录，未覆盖',path=old['path'])
        marker=p.parent/'first-draft.json'
        if marker.exists():return read(marker)
        try:
            with marker.open('x',encoding='utf8') as f:json.dump(dict(status='正在写入或结果待核对，禁止重复提交'),f)
        except FileExistsError:return dict(status='已提交')
        try:
            info=ts.sync(p,s,dict(key=s['slateProject'],intent='sync',explicit=True,initial=True))
            response=dict(status='离线草稿已生成' if Path(info['path']).parent.name=='offline-drafts' else '首剪草稿已生成',path=info['path'],tracks=info['tracks'])
        except Exception as exc:
            response=dict(status='工作台已保留，请核查草稿目录后手动同步',error=str(exc))
        save(marker,response)
        return response

def dashboard(b):
    import project_cut,timeline_sync as ts
    op=b.get('action','status')
    if op=='target':
        if b.get('target') not in hosts()+['preview']:raise ValueError('找不到对应宿主')
        save(root/'wip/target22.json',b['target'])
        return dict(target=target())
    if op=='generic':
        return dict(records=[read(f) for f in sorted((root/'wip/studio-library/generic').glob('*.json'),key=lambda f:f.stat().st_mtime,reverse=True)[:12]])
    if op=='motionAxes':
        path,s=project_cut.load(b['key'])
        with guard:
            f=path.parent/'motion-axes.json'
            current=read(f) if f.exists() else {}
            axes=b['axes']
            if ac.signature(current)!=b.get('axesRev'):raise ValueError('动效参数已变化，请刷新')
            if not isinstance(axes,dict) or set(axes)-{'运动强度','信息密度','设计变化'} or any(type(x)!=int or not 0<=x<=100 for x in axes.values()):raise ValueError('非法动效参数')
            save(f,axes)
            return dict(axesRev=ac.signature(axes),axes=axes,status='重新渲染后生效')
    if op=='reviewBranch':
        from aidir_core.branch import append_checked
        import timeline_sync,copy
        with guard:
            path,plan=project_cut.load(b['key'])
            if b.get('generation')!=(timeline_sync.state(path) or {}).get('generation'):raise ValueError('请刷新时间线')
            reviewed=copy.deepcopy(plan)
            edits=b.get('captions',{})
            if not isinstance(edits,dict) or not edits or set(edits)-{v['id'] for v in plan['shots']}:raise ValueError('请填写需要保留的人工字幕')
            for v in reviewed['shots']:
                if v['id'] not in edits:continue
                text=edits[v['id']]
                if not isinstance(text,str) or len(text)>300 or v.get('locked') or v.get('captionParts'):raise ValueError('请核对字幕长度、分段及锁定状态')
                v.setdefault('captionBase',v.get('caption',''))
                v.update(caption=text,customCaption=text)
            return append_checked(path,plan,reviewed,b['rev'],confirmed=b.get('confirmed') is True)
    if op=='pr':
        if 'pr' not in hosts(): raise ValueError('未启用 PR')
        from aidir_core.premiere import export
        path,s=project_cut.load(b['key'])
        if not all(b.get('versions',{}).get(k)==v for k,v in ac.versions(s).items()):raise ValueError('请刷新项目')
        return export(path.parent,s)
    if op=='updates':
        return dict(core='2.2',pr='2.1 本机快照',base='3f87518',policy='人工审核后离线更新',backup='保留旧目录和数据目录，使用旧版启动器回退')
    if op=='route': return ac.brief(b['text'],'','剪辑')
    if op in ('lookup','reference'):
        task=dict(b,tools=os.getenv('AIDIR_TOOLS',''),out=str(root/'wip'/'references'/uuid.uuid4().hex))
        pr=root.parent/'studioPR/bridge'
        data=subprocess.run([sys.executable,'-B',root/'source22.py'],input=json.dumps(task).encode(),capture_output=True,cwd=pr,timeout=150)
        if data.returncode:raise ValueError(data.stderr.decode('utf8','replace')[-320:])
        return json.loads(data.stdout)
    import plan_jobs,studio_ledger
    out=dict(version='2.2',hosts=hosts(),target=target(),projects=[],tasks=[])
    for q in (plan_jobs.tasks,plan_jobs.plans):
        with q.lock:
            out['tasks'] += [dict(token=k[:8],phase=j['response']['phase']) for k,j in q.jobs.items() if 'end' not in j]
    out['learning']=len(list((root/'wip/studio-library/generic').glob('*.json'))) 
    out['tasks']+= [dict(token=r['token'][:8],phase=r['phase']) for r in studio_ledger.records(root,'home') if r['phase'] in ('interrupted','failed')]
    for p in (root/'.stories/.aicut').glob('*/cut.json'):
        if b.get('key') and p.parent.name!=b['key']:continue
        try:
            s=read(p)
            rec=ts.state(p)
        except (OSError,ValueError,KeyError) as err:
            out['tasks'].append(dict(token=p.parent.name[:8],phase='failed',error=str(err)[:160]))
            continue
        row=dict(title=s['name'],key=p.parent.name,versions=ac.versions(s),director=s.get('direction22'),draft=read(p.parent/'first-draft.json') if (p.parent/'first-draft.json').exists() else None)
        from aidir_core.premiere import verify
        row['prReceipt']=verify(p.parent)
        row['selection']=s.get('agentSelection22')
        axesFile=p.parent/'motion-axes.json'
        row['axes']=read(axesFile) if axesFile.exists() else {}
        row['axesRev']=ac.signature(row['axes'])
        if rec:
            row['path']=rec['path']
            row['rev']=ts.version(s)
            row['captions']={x['id']:x.get('caption','') for x in s['shots']}
            row['draft']=dict(rec,status=rec.get('title','剪映工程'))
            try:
                doc=ts.selected(ts.project_path(rec),rec)
                base=read(p.parent/'sync-history'/rec['generation']/'studio.json')
                before=read(p.parent/'sync-history'/rec['generation']/ts.CONTENT)
                def segments(d):
                    return {x['id']:x for t in d['tracks'] for x in t['segments']}
                old,now=segments(before),segments(doc)
                row['changedSegments']=[i for i in old.keys()|now.keys() if old.get(i)!=now.get(i)]
                row['shotChanges']={}
                by={x['slateId']:x for x in s['shots']}
                for v,x in zip(base['shots'],next(t for t in before['tracks'] if t.get('name')=='V1')['segments'],strict=True):
                    k=v['slateId']
                    a=by.get(k)
                    def cut(z):return [z.get(n) for n in ('assetId','start','duration','zoom','x','y')] if z else None
                    row['shotChanges'][v['id']]=ac.changes(0,int(cut(v)!=cut(a)),2*int(x!=now.get(x['id'])))
            except Exception as e: row['readOnly']=str(e)
        row['versions']['board']=ac.signature([(f.name,f.stat().st_mtime_ns) for f in sorted((p.parent/'boards').glob('*.json'))])
        row['versions']['sync']=(rec or {}).get('generation')
        row['tasks']=studio_ledger.records(root,p.parent.name)[:5]
        out['projects'].append(row)
    return out

