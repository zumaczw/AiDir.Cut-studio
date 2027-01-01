"""Project-bound, restartable local director operations. No external model requests."""
from auto6 import root,studio,read,save,DB,project,version,recommend,audit,stamp
from pathlib import Path
import re,time,shutil
from publish import generate,drafts

def context():
 s=read(project(read(DB/'active.json')))
 key=s.get('slateProject','')
 if not re.fullmatch('[a-f0-9]{32}',key):raise ValueError('当前 Skill 计划没有关联原版项目，请在精剪页选择已绑定的计划')
 f=next((root/'.stories').glob('*'+key+'/project.json'))
 doc=read(f)
 if doc['project_id']!=key:raise ValueError('项目标识不符')
 scenes=doc['structured_director']['director_script']['scenes']
 pairs=[(c,v,t) for c in scenes for v,t in zip(c['shots'],c['segments'],strict=True)]
 if not pairs or len(pairs)!=len(s['shots']):raise ValueError('分镜数量变化，需要重新绑定')
 for v,(c,x,t) in zip(s['shots'],pairs):
  if x['id']!=v['slateId'] or t['shot_ids']!=[x['id']]:raise ValueError('镜头结构变化，请重新关联')
  v['scene']=c['title']
  if not v['locked']:
   v['caption']=x['action'].split(' · ',1)[-1];v['duration']=t['duration_estimate_seconds']
 s['revision']=doc['revision']
 return s,doc['title']

def handle(data):
 key=data.get('key')
 if key:
  from project_cut import load,integrated
  cut,s=load(key)
  if not s:raise ValueError('项目尚无实拍计划')
  title=s['name']
 else:s,title=context()
 rev=version(s)
 folder=root/'.stories'/'.aicut'/s['slateProject']/rev
 folder.mkdir(exist_ok=True,parents=True)
 current=folder/'current.json'
 op=data.get('op','read')
 if op!='read' and rev!=data.get('rev'):raise ValueError('项目已切换，请刷新')
 brief=data.get('brief','').strip()
 token=version(brief) if op=='plan' else (read(current) if current.exists() else '')
 path=folder/(token+'.json')
 job=read(path) if token and path.exists() else None
 def write():
  job['updated']=int(time.time());save(path,job)
 if op=='plan':
  if not brief or len(brief)>1600:raise ValueError('请填写分镜要求')
  if not job:
   rules={}
   for line in brief.splitlines():
    parts=line.strip().split(maxsplit=1)
    if not parts:continue
    if len(parts)!=2 or parts[0] in rules:raise ValueError('每行一个镜号，空格后填写画面要求')
    rules[parts[0]]=parts[1]
   if not rules or set(rules)-{v['id'] for v in s['shots'] if not v['locked']}:raise ValueError('镜号无效或镜头已锁定')
   job=dict(brief=brief,rules=rules,phase='分析中',plan=s,choices=[],token=token);write()
  save(current,token)
 if op in ('continue','publish') and (not job or data.get('token')!=token):raise ValueError('任务已变化')
 if op in ('plan','continue') and job['phase']=='分析中':
  plan=job['plan'];done={x['id'] for x in job['choices']}
  if not job.get('indexed'):
   import copy
   temp=copy.deepcopy(plan)
   for v in temp['shots']:
    v['locked']=v['id'] not in job['rules']
    if not v['locked']:v['text']=job['rules'][v['id']]
   recommend(temp)
   for v,w in zip(plan['shots'],temp['shots']):
    if not w['locked']:v.update(text=w['text'],ranking=w['ranking'])
   job['indexed']=True;write()
  for i,v in enumerate(plan['shots']):
   if v['id'] in done or v['id'] not in job['rules']:continue
   options=[o for o in audit(plan,i) if o['warning']!='源区间重叠']
   if not options:raise ValueError('没有可用选段 '+v['id'])
   hit=options[0];a=next(a for a in plan['assets'] if a['id']==hit['id'])
   v.update(visualBrief=v['text'],decisionSource='本机 CLIP',assetId=a['id'],start=hit['start'],ranking=options,candidates=[o['id'] for o in options],visionReason='本地语义三帧复核')
   job['choices'].append(dict(id=v['id'],file=a['name'],asset=a['id'],start=v['start'],score=hit['score'],scene=v['scene']))
   if len(job['choices'])==len(job['rules']):job['phase']='待审核'
   write();break
 if key and op=='publish':
  if job['phase']!='待审核':raise ValueError('请先完成选片')
  plan=job['plan']
  integrated.validate(plan)
  if version(load(key)[1])!=rev:raise ValueError('原计划已更新')
  integrated.checkpoint(cut,s,'任务采纳')
  save(cut,plan)
  job['phase']='已采纳';write()
 elif op=='publish':raise ValueError('请先关联工作台项目，预览后同步至剪映')
 return dict(title=title,rev=rev,revision=s['revision'],name=s['name'],shots=[dict(id=v['id'],scene=v['scene'],caption=v['caption'],locked=v['locked']) for v in s['shots']],job={k:v for k,v in job.items() if k not in ('plan','rules')} if job else None)

