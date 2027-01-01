"""Manual visual critique on bounded, local preview samples. No write to the timeline."""
from pathlib import Path
import json,tempfile,subprocess as sp
from workflow import check
def stills(p,tmp):
 import editable as e
 check((p/'.port').is_file(),'请先在 Studio 预览并保存参数')
 e.sync(p);stamp=e.digest(p)
 result=sp.run([e.node(),e.HERE/'preview-stills.cjs',tmp,e.HOME],cwd=p,env=e.env(),capture_output=True,timeout=95,creationflags=getattr(sp,'CREATE_NO_WINDOW',0))
 check(result.returncode==0 and (tmp/'samples.json').exists(),'未能抽取预览帧，请检查 Studio 源工程与本机渲染环境。未提交评审。')
 v=e.read(tmp/'samples.json')
 check(e.digest(p)==stamp,'源工程有变化，请重新保存后评审')
 return [(tmp/(str(i)+'.png'),round(i/v['fps'],3)) for i in v['frames'][:3]],stamp
def assess(w,samples,note,tmp):
 import astra,visual_memory,contexts,budget
 from PIL import Image
 pics=[];moments=[]
 for i,(f,t) in enumerate(samples):
  with Image.open(f) as im:
   im=im.convert('RGBA');im.thumbnail((640,640))
   bg=Image.new('RGB',im.size,'#525760');bg.paste(im,mask=im.getchannel('A'))
   pic=tmp/('sample-'+str(i)+'.jpg');bg.save(pic,quality=86);pics.append(pic);moments.append(t)
 check(pics,'未得到可用预览画面')
 contexts.verify(w);budget.check_open();astra.select('low')
 task=('Taste Skill 与 Impeccable 画面评审。只根据所给缩略图，指出具体位置、时间和可见依据。透明区衬中灰。'
       '尊重原创风格与品牌。核对主次、留白、色彩对比、材质光影、主体比例、裁切、遮挡、文字层级。'
       '不要凭静帧判断流畅度、声音或猜测看不清的文字。report 写先保留什么、最值得改的 1–2 处及原因，'
       'fix 只写可以直接用于局部精修的具体指令，保留无关内容，不更改文案和时长。没有明显问题时 fix 为空。')
 row=astra.decide(task,[dict(seconds=moments,request=str(note)[:500],brand=visual_memory.summary(w))],dict(report='string',fix='string'),pics)[0]
 contexts.verify(w)
 check(isinstance(row.get('report'),str) and row['report'].strip() and isinstance(row.get('fix'),str),'未收到有效评审建议，请保留当前作品')
 return dict(report=row['report'][:900],fix=row['fix'][:440],seconds=moments)
def project(w,p,x):
 import editable as e,budget
 check(x.get('confirm') is True,'请确认发送预览缩略图')
 budget.check_open()
 with tempfile.TemporaryDirectory() as d:
  tmp=Path(d)
  try:samples,stamp=stills(p,tmp)
  except sp.TimeoutExpired:raise ValueError('预览取帧超时，已停止评审，保留原稿')
  result=assess(w,samples,x.get('note',''),tmp)
  e.sync(p);check(e.digest(p)==stamp,'评审期间源工程已变更，未采用旧建议')
  __import__('craft').trace(w,'按需评审',['Taste Skill','Impeccable'],'已分析源工程预览帧')
  return dict(result,stamp=stamp)
def candidate(w,x):
 import budget,studio,motion,contexts
 check(x.get('confirm') is True,'请确认发送候选缩略图')
 budget.check_open();contexts.verify(w);w.active(x['version'])
 def match():
  s=studio.read(w);k=x.get('key');idx=x.get('index')
  check(s['rev']==x['rev'] and type(idx) is int and 0<=idx<len(s['shots']),'候选已更新，请刷新')
  c=s['shots'][idx];u=s['library'].get(k,{})
  check(c['id']==x['shot'] and k in c['options'] and u.get('relayKind') in ('image','video'),'请先选择对应镜头的图片或视频')
  f=Path(u['path']);check(f.is_file() and studio.media_key(f)==k,'候选已移动或变更')
  return f,u
 f,u=match()
 times=[0] if u['relayKind']=='image' else sorted(set(round(float(u.get('seconds') or 0)*t,3) for t in [.16,.53,.86]))
 with tempfile.TemporaryDirectory() as d:
  tmp=Path(d);samples=[]
  for i,t in enumerate(times):
   a=tmp/(str(i)+'.png')
   try:motion.thumb(w,f,t).save(a)
   except (OSError,ValueError):
    if samples:continue
    motion.thumb(w,f,0).save(a);t=0
   samples.append((a,t))
  match()
  result=assess(w,samples,u.get('requirements',''),tmp)
  match()
  return result
