"""Project conversation and non-destructive reference clips."""
import json,subprocess,uuid
import project_cut,agent_jobs,studio_ledger
from auto6 import read,save,version
from core import stamp,ff

def diagnose(s):
    assets={a['id']:a for a in s['assets']}
    rows=[]
    for v in s['shots']:
        a=assets[v['assetId']]
        brief=v.get('visualBrief') or v.get('text') or v.get('caption','')
        tags=str({k:a.get(k) for k in ('tags','description','name','visual')})
        missing=[x for x in ('药店','开门','晨光','航拍','货架','药师','观众','舞台','握手','签约') if x in brief and x not in tags]
        rows.append(dict(id=v['id'],brief=brief,missing=missing,source=a['name']))
    return rows

def dispatch(root,b,lock,worker):
    key=b['key']
    with lock:
        path,s=project_cut.load(key)
        history=path.with_name('dialogue.json')
        messages=read(history) if history.exists() else []
        rows=diagnose(s) if s else []
        if b['op']=='desk20':
            return dict(messages=messages,rows=rows,jobs=studio_ledger.records(root,key),routes=agent_jobs.capabilities())
        if s and b.get('rev')!=version(s):raise ValueError('时间线已更新，请刷新')
        row=next((r for r in rows if r['id']==b.get('id')),None)
        if b.get('id') and not row:raise ValueError('镜头不存在')
        if b['op']=='chat20':
            text=str(b['text']).strip()
            if not text or len(text)>4000:raise ValueError('请输入 1 至 4000 字')
            doc=read(next((root/'.stories').glob('*'+key+'/project.json')))
            context=dict(方案=doc.get('director_plan_markdown','')[:10000],上文=messages[-3:],镜头=row,要求=text)
        else:
            if not row:raise ValueError('先选择镜头')
            v=next(x for x in s['shots'] if x['id']==row['id'])
            a=next(x for x in s['assets'] if x['id']==v['assetId'])
    if b['op']=='chat20':
        if b.get('confirmed') is not True:raise ValueError('请确认发送材料')
        reply=worker(dict(op='dialogue',key=key,text=json.dumps(context,ensure_ascii=False)))['text'].strip()
        if not reply:raise ValueError('未收到建议')
        item=dict(text=text,reply=reply[:5000],id=b.get('id'),rev=b.get('rev'))
        with lock:save(history,((read(history) if history.exists() else [])+[item])[-60:])
        return item
    if a['type']!='video' or stamp(a['path'])!=a['stamp']:raise ValueError('原片不可用')
    filters={'edge':'edgedetect=low=0.08:high=0.25','hold':'tpad=stop_mode=clone:stop_duration=1','mask':'drawbox=x=iw*0.33:y=ih*0.25:w=iw*0.34:h=ih*0.5:color=black:t=fill'}
    fx=filters[b['effect']]
    out=path.parent/'generated'/b['effect']/(uuid.uuid4().hex+'.mp4')
    out.parent.mkdir(exist_ok=True,parents=True)
    duration=min(30,v['duration'])
    subprocess.run([ff,'-v','error','-ss',str(v['start']),'-t',str(duration),'-i',a['path'],'-vf','fps=30,scale=960:-2,'+fx,'-an','-pix_fmt','yuv420p','-c:v','libx264',out],timeout=180,check=True)
    with lock:
        if stamp(a['path'])!=a['stamp']:raise ValueError('原片已改变')
        return dict(uid=agent_jobs.register(key,out)['id'])

