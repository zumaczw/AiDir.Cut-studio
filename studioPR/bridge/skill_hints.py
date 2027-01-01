"""Local recommendations. Only public upstream names leave the machine during a check."""
from pathlib import Path
import os,time,json,re,sys,uuid,subprocess,concurrent.futures
ROOT=Path.home()/'AppData/Local/AIcutDirector/skill-hints'
SOURCES=json.loads(Path(__file__).with_name('skill_sources.json').read_text('utf8'))
TOPICS={
 '链接':[(29,'在导演台读取公开参考视频画面'),(9,'拆解镜长和转场')],
 '资料':[(31,'在脚本与素材中关联镜号、资料和出处'),(29,'按需读取参考视频链接')],
 '简洁':[(30,'保留事实与时码，简化说明')],
 '音乐':[(2,'用鼓点设计运镜和粒子转场'),(4,'用图形显示节奏')],
 '音效':[(2,'标记动作和声音落点'),(8,'按动作安排镜头衔接')],
 '动画':[(4,'设计图形动效与图表'),(2,'把运动落点对准音乐')],
 '品牌':[(14,'从标志轮廓设计品牌揭晓'),(0,'建立留白与信息层级')],
 '图片':[(0,'确定主体、构图和材质'),(15,'写清参考图与镜头约束')],
 '评审':[(1,'按画面证据排查视觉问题'),(0,'优化画面层次和质感')],
 '字幕':[(5,'设计人名条和文字层级'),(1,'排查遮挡与对比度')],
 '配音':[(12,'分段调整旁白与审片流程')],
 '剪辑':[(8,'用运镜和动作组织分镜'),(9,'拆解参考片的节奏与结构')],
 '模板':[(10,'提取可替换的品牌和素材变量'),(6,'用 HTML 制作可编辑动效')],
 '视频':[(13,'设计分场动画'),(15,'细化镜头与连续性提示词')],
 '界面':[(1,'检查窄屏和文字溢出'),(7,'优化层次和交互动效')],
 '工具':[(3,'按缺失能力寻找合适的技能')]}
def read(name,default=None):
 try:return json.loads((ROOT/(name+'.json')).read_text('utf8'))
 except (OSError,ValueError):return default
def write(name,data):
 ROOT.mkdir(parents=True,exist_ok=True)
 tmp=ROOT/(uuid.uuid4().hex+'.tmp')
 tmp.write_text(json.dumps(data,ensure_ascii=False),'utf8')
 tmp.replace(ROOT/(name+'.json'))
def status(topic='工具'):
 prefs={k:read(k,True) is not False for k in ('recommend','notify')}
 suggestions=[]
 if prefs['recommend']:
  for i,why in TOPICS.get(topic,TOPICS['工具']):
   name,repo,_=SOURCES[i]
   url='https://github.com/'+repo+('/tree/main/skills/find-skills' if name=='Find Skills' else '')
   suggestions.append(dict(name=name,url=url,why=why))
 pending=[];failures=[];last=read('checked',0)
 if prefs['notify']:
  for i,(name,repo,base) in enumerate(SOURCES):
   head=read('head'+str(i))
   if head and head!=base and head!=read('skip'+str(i)):
    pending.append(dict(index=i,name=name,sha=head,url='https://github.com/'+repo+'/compare/'+base+'...'+head))
  failures=read('failed',[])
 return dict(**prefs,suggestions=suggestions,pending=pending,failed=failures,last=last,count=len(SOURCES))
def remote(repo):
 import subprocess as sp,shutil,urllib.request as u
 if shutil.which('git'):
  env=dict(os.environ,GIT_TERMINAL_PROMPT='0',GCM_INTERACTIVE='Never')
  r=sp.run(['git','-c','credential.helper=','-c','http.extraHeader=','ls-remote','https://github.com/'+repo+'.git','HEAD'],cwd=Path.home(),capture_output=True,env=env,timeout=12,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
  if r.returncode:raise ValueError('无法读取仓库')
  sha=r.stdout.decode('ascii').split()[0]
 else:
  req=u.Request('https://api.github.com/repos/'+repo+'/commits/HEAD',headers={'User-Agent':'AiDir-studioPR','Accept':'application/vnd.github.sha'})
  with u.urlopen(req,timeout=8) as r:sha=r.read(90).decode().strip()
 if not re.fullmatch('[0-9a-f]{40}',sha):raise ValueError('提交号无效')
 return sha
def check_all(force=False):
 if not read('notify',True):return
 now=time.time()
 if not force and now-read('checked',0)<86400:return
 ROOT.mkdir(parents=True,exist_ok=True)
 lock=ROOT/'checking.lock'
 try:
  if lock.exists() and now-lock.stat().st_mtime>180:lock.unlink(missing_ok=True)
  lock.touch(exist_ok=False)
 except FileExistsError:return
 def one(pair):
  i,(name,repo,_)=pair
  if not read('notify',True):return
  try:
   if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo):raise ValueError()
   write('head'+str(i),remote(repo))
  except Exception:return name
 try:
  with concurrent.futures.ThreadPoolExecutor(4) as pool:
   failed=[x for x in pool.map(one,enumerate(SOURCES)) if x]
  write('failed',failed);write('checked',int(time.time()))
 finally:lock.unlink(missing_ok=True)
def discover(query):
 # No automatic query construction or installation. Only a user-approved generic topic.
 import urllib.parse as fmt,urllib.request as u
 query=query.strip()
 if not re.fullmatch(r'[A-Za-z0-9\u4e00-\u9fff +#-]{2,48}',query):raise ValueError('仅输入通用技能关键词，不要输入工程、文件或网址')
 q=fmt.urlencode({'q':query+' "SKILL.md" in:readme archived:false fork:false','sort':'stars','per_page':6})
 try:
  req=u.Request('https://api.github.com/search/repositories?'+q,headers={'User-Agent':'AiDir-studioPR'})
  with u.urlopen(req,timeout=7) as res:rows=json.loads(res.read(512000))['items']
  return dict(candidates=[dict(repo=i['full_name'],url='https://github.com/'+i['full_name'],license=(i.get('license') or {}).get('spdx_id'),updated=i.get('pushed_at')) for i in rows if re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',i.get('full_name',''))],verified=False)
 except (KeyError,ValueError,OSError):
  return dict(unavailable=True,search='https://github.com/search?type=repositories&'+q,verified=False)
def impact(index,sha):
 import urllib.request as url
 row=next((v for v in status()['pending'] if v['index']==index and v['sha']==sha),None)
 if not row or not re.fullmatch(r'[0-9a-f]{40}',sha):raise ValueError('提交已变化，请刷新')
 name,repo,base=SOURCES[index]
 request=url.Request('https://api.github.com/repos/'+repo+'/compare/'+base+'...'+sha,headers={'User-Agent':'AiDir-studioPR'})
 try:
  with url.urlopen(request,timeout=7) as r:
   data=json.loads(r.read(4000000))
  files=[v['filename'].lower() for v in data.get('files',[])]
  return classify(files)
 except (OSError,ValueError,TypeError,KeyError):return '未取得完整差异，请点击仓库链接查看。当前功能不受影响。'
def classify(files):
 if not files:return '未取得文件清单，请手动核查'
 found=[]
 for pattern,advice in [(r'package.*json|requirements|lockfile|lock$|install|setup|workflow','检查依赖或安装变化'),(r'skill\.md|prompt|agent|director|story','对比决策与提示词'),(r'jsx|tsx|motion|render|template|animation|effect|css','验证预览、动效与渲染'),(r'audio|speech|voice|subtitle','核对配音与字幕')]:
  if any(re.search(pattern,f) for f in files):found.append(advice)
 if not found:found=['文档变化，可暂缓' if all(f.endswith(('.md','.txt','.rst')) for f in files) else '人工核查接口兼容性']
 return '按返回的 '+str(len(files))+' 个文件名初筛 · '+'，'.join(found)+'。未下载或合并代码。'
def panel(x):
 op=x.get('op')
 if op=='impact':return dict(message=impact(x.get('index'),x.get('sha')))
 if op in ('recommend','notify') and type(x.get('on')) is bool:write(op,x['on'])
 elif op=='skip':
  row=next((v for v in status()['pending'] if v['index']==x.get('index') and v['sha']==x.get('sha')),None)
  if not row:raise ValueError('版本已变化，请刷新')
  write('skip'+str(row['index']),row['sha'])
 elif op=='check':check_all(True)
 elif op!='status':raise ValueError('未知偏好设置')
 return status(x.get('topic','工具'))
def footer(topic,background=False):
 state=status(topic)
 if background and state['notify'] and time.time()-state['last']>=86400:
  try:
   subprocess.Popen([sys.executable,'-B',str(Path(__file__).resolve()),'daily'],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  except OSError:pass
 out=[]
 if state['suggestions']:
  out.append('相关 Skill  '+' · '.join('[{name}]({url})（{why}）'.format(**v) for v in state['suggestions'])+'。回复“关闭推荐”可关闭。')
 if state['pending']:
  out.append('上游有新提交，是否检查差异并更新？ '+'、'.join('[{name}]({url})'.format(**v) for v in state['pending'][:2]))
 return '\n\n'.join(out)
if __name__=='__main__':
 import argparse
 p=argparse.ArgumentParser()
 p.add_argument('action',choices=['find','footer','daily','check','status','recommend','notify','skip'])
 p.add_argument('value',nargs='?',default='')
 p.add_argument('--sha');p.add_argument('--background',action='store_true')
 a=p.parse_args()
 if a.action=='find':print(json.dumps(discover(a.value),ensure_ascii=False))
 elif a.action=='footer':print(footer(a.value,a.background))
 elif a.action=='daily':check_all()
 else:
  x=dict(op=a.action)
  if a.action in ('recommend','notify'):
   if a.value not in ('on','off'):p.error('on / off')
   x['on']=a.value=='on'
  if a.action=='skip':x.update(index=int(a.value),sha=a.sha)
  print(json.dumps(panel(x),ensure_ascii=False))
