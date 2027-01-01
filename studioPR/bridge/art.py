"""Local art direction, non-destructive refinement and final-cut preferences."""
import re,math,shutil,uuid,json
from workflow import check
from project_chat import save
AXES=('设计变化','运动强度','信息密度')
MODES=['自动优化','增强视觉冲击','增强高级感','简化画面','优化文字排版','优化动画节奏','优化色彩与对比度','优化空间层次','优化运动流畅度','消除 AI 设计感']
UI=['桌面多窗口','消息通知','聊天对话','软件操作演示','光标拖拽','焦点转移','屏幕质感']
TYPE=['曲线路径文字','搜索框输入']
def axes(text):
 return next((v for k,v in [('高端|奢侈|极简|品牌发布',(8,4,2)),('招商|展会|促销|冲击',(7,8,6)),('数据|年度|汇报|图表',(4,4,7)),('科技|新品|产品发布',(8,7,4)),('对话|软件|桌面|SaaS|操作',(5,5,5))] if re.search(k,text,re.I)),(5,4,4))
def guide(text):
 v=axes(text)
 return '视觉倾向（变化/运动/密度，十分制）%s/%s/%s。仅作参考，按内容确定主次、负空间和动势。尊重品牌禁用项，避免重复卡片、发光与装饰。'%v

def defaults(p,text='',w=None):
 explicit=set(p)
 for k,v in zip(AXES,axes(text)):p.setdefault(k,v)
 for k,v in dict(精修留白=0,视觉重心=0).items():p.setdefault(k,v)
 if w is not None:
  import visual_memory as vm
  b=vm.profile(w)
  if b or hasattr(w,'tools'):
   prior=vm.read(vm.root(w)/'finishing'/((vm.key(b['name']) if b else 'general')+'.json'),{})
   if not isinstance(prior,dict):return p
   values=[r['after'] for rows in prior.values() if isinstance(rows,list) for r in rows if isinstance(r,dict) and r.get('kind')==text and isinstance(r.get('after'),dict)]
   for k in AXES:
    if k in explicit:continue
    selected=[a[k] for a in values[-8:] if type(a.get(k)) in (int,float) and 1<=a[k]<=10]
    if selected:p[k]=round(sum(selected)/len(selected))
 return p

def luminance(s):
 rgb=[int(s[i:i+2],16)/255 for i in (1,3,5)]
 return sum(y*(x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4) for x,y in zip(rgb,(.2126,.7152,.0722)))
def audit(p):
 issues=[]
 if not p.get('透明通道'):
  if all(re.fullmatch('#[a-fA-F0-9]{6}',str(p.get(k,''))) for k in ('背景色','文字色')):
   x,y=sorted(luminance(p[k]) for k in ('背景色','文字色'))
   if (y+.05)/(x+.05)<4.5:issues.append('文字与底色对比偏低')
 else:issues.append('透明图层需结合底片检查对比')
 if len(p.get('主文案',''))>max(15,float(p.get('时长秒',4))*8):issues.append('文字较密，请核对停留时间')
 if p.get('缩放百分比',100)>110 or abs(p.get('水平偏移',0))+abs(p.get('垂直偏移',0))>100:issues.append('存在越界风险')
 return issues

def declare(p):
 import hashlib
 f=p/'Design.jsx'
 save(p/'controls.json',dict(schema=1,source=hashlib.sha256(f.read_bytes()).hexdigest(),axes=supported(p,False)))
def supported(p,manifest=True):
 f=p/'Design.jsx'
 if not f.is_file():return []
 config=p/'controls.json'
 if manifest and config.is_file() and config.stat().st_size<=16384:
  import hashlib
  try:
   spec=json.loads(config.read_text('utf-8-sig'))
   keys=spec.get('axes')
   if spec.get('schema')==1 and isinstance(keys,list) and all(k in AXES for k in keys) and (spec.get('manual') is True or spec.get('source')==hashlib.sha256(f.read_bytes()).hexdigest()):
    return [k for k in AXES if k in keys]
  except (ValueError,OSError,AttributeError):pass
 src=f.read_text('utf-8-sig')
 # Skip comments and quoted examples without evaluating source code.
 token=r"""(?P<axis>\b(?:p|props|params)\s*(?:\??\.\s*(?P<dot>设计变化|运动强度|信息密度)(?!\w)|(?:\?\.)?\[\s*['"](?P<bracket>设计变化|运动强度|信息密度)['"]\s*\]))|//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'"""
 used={m['dot'] or m['bracket'] for m in re.finditer(token,src) if m['axis']}
 clean=re.sub(token,' ',src)
 for block in re.findall(r'(?:function\s*\w*\s*\(\s*|\(\s*)\{([^{}]*)\}\s*\)\s*(?:=>|\{)|(?:const|let|var)\s*\{([^{}]*)\}\s*=\s*(?:p|props|params)\b',clean):
  for entry in ''.join(block).split(','):
   key=re.split(r'[:=]',entry)[0].strip()
   if key in AXES:used.add(key)
 return [k for k in AXES if k in used]
def layer_palette(p,before,v):
 if '层01_color' not in v:return
 import json
 src=(p/'Design.jsx').read_text('utf-8-sig')
 if 'const scene=' not in src:return
 try:layers=json.JSONDecoder().raw_decode(src.split('const scene=',1)[1].lstrip())[0]['layers']
 except (ValueError,TypeError,KeyError):return
 for i,a in enumerate(layers):
  key='层%02d_color'%(i+1)
  channel='文字色' if a['kind'] in ('title','sub') else '强调色'
  if key in v and a['kind']!='asset' and v[channel]!=before.get(channel):
   if channel=='文字色' or a['color']==before.get(channel) or before[key]==before.get(channel):v[key]=v[channel]
def polish(w,p,x):
 import editable as e,astra,visual_memory as vm
 mode=x.get('mode','自动优化');check(mode in MODES,'请选择精修类型')
 e.sync(p)
 before=e.read(p/'params.json');spec=e.read(p/'commercial.json') if (p/'commercial.json').is_file() else {}
 kind=spec.get('kind',before.get('模板','自定义动画'))
 v=defaults(dict(before),kind)
 issues=audit(v);note=str(x.get('note','')).strip()[:500]
 if x.get('agent') is True:
  astra.select('low')
  import craft
  route=craft.brief(note,kind,'动画')
  args={k:v[k] for k in [*AXES,'主文案','副标题','背景色','文字色','强调色','透明通道','动画速度','时长秒'] if k in v}
  ans=astra.single('精修视频版式。服从用户和品牌，保持文案、事实、时长。变化、运动、密度各1至10，偏心为横向位移百分比-6到6，留白为额外缩进0到14，速度为动画倍率0.7到1.5。文字、强调、背景为#RRGGBB，不要求改色就沿用。理由简短。'+craft.SEMANTIC+__import__('aesthetics').direction(note,'动画',plan=route),dict(mode=mode,kind=kind,current=args,brand=vm.summary(w),request=note,issues=issues,methods=route['methods'],referenceScope=route['referenceScope']),变化='number',运动='number',密度='number',偏心='number',留白='number',速度='number',文字='string',强调='string',背景='string',理由='string')
  for field,key,lo,hi in [('变化',AXES[0],1,10),('运动',AXES[1],1,10),('密度',AXES[2],1,10),('偏心','视觉重心',-6,6),('留白','精修留白',0,14),('速度','动画速度',.7,1.5)]:
   val=float(ans[field]);check(math.isfinite(val),'参数无效')
   v[key]=round(max(lo,min(hi,val)),2)
  for k in ['文字','强调','背景']:
   if re.fullmatch('#[0-9a-fA-F]{6}',ans[k]):v[k+'色']=ans[k]
  reason=str(ans['理由'])[:160]
 else:
  check(not note,'自定义要求需启用 Agent，原稿未更改')
  v.update(dict(zip(AXES,[(6,5,4),(8,9,5),(7,4,2),(3,3,2),(4,4,3),(6,7,5),(5,4,4),(8,5,3),(5,4,4),(4,3,3)][MODES.index(mode)])))
  v.update(精修留白=[5,1,10,12,8,4,3,6,4,9][MODES.index(mode)],动画速度=[1,1.22,.88,.9,1,1.12,1,.95,.86,.94][MODES.index(mode)])
  if mode in ('增强高级感','优化空间层次'):v['视觉重心']=-4
  if mode in ('优化文字排版','自动优化'):v.update(主标题字号=0,水平偏移=0,垂直偏移=0,缩放百分比=100)
  reason='本地参数优化'
 enabled=supported(p)
 levels=x.get('axes',{})
 check(isinstance(levels,dict) and all(k in AXES and type(a) is int and 1<=a<=10 for k,a in levels.items()),'精修参数应为 1 至 10 的整数')
 check(all(k in enabled for k in levels),'该工程未使用其中一项精修参数，请刷新后重试')
 if levels:
  v.update(levels);reason+=' · 已应用手动参数'
 for axis in AXES:
  if axis not in enabled and axis in before:v[axis]=before[axis]
 if '文字与底色对比偏低' in audit(v) and not re.search('色|底|配色|#[0-9a-fA-F]{6}',note):v['文字色']='#111111' if luminance(v['背景色'])>.2 else '#FFFFFF'
 layer_palette(p,before,v)
 e.digest(p)
 source=(p/'index.jsx').read_text('utf8')
 check('精修留白' in source or '<Design {...p}/>' in source,'自定义工程请使用 Agent 修改，原稿未变')
 new=e.folder(w.scope,uuid.uuid4().hex)
 shutil.copytree(p,new,ignore=shutil.ignore_patterns('node_modules','.cache','.remotion','.received','.port','studio.log','edit-*.json'))
 (new/'public'/(p.name+'.txt')).unlink(missing_ok=True)
 (new/'public'/(new.name+'.txt')).write_text(new.name)
 if '精修留白' not in source:
  (new/'index.jsx').write_text(source.replace('<Design {...p}/>','<AbsoluteFill style={{transform:"translateX("+p.视觉重心+"%) scale("+(1-p.精修留白/100)+")"}}><Design {...p}/></AbsoluteFill>'),'utf8')
 save(new/'params.json',v)
 keys=[*enabled,'动画速度','视觉重心','精修留白','文字色','强调色','背景色']
 save(new/'refine.json',dict(parent=p.name,brandId=vm.key(vm.profile(w)['name']) if vm.profile(w) else '',kind=kind,mode=mode,before={k:before.get(k) for k in keys},after={k:v.get(k) for k in keys}))
 if x.get('agent') is True:craft.trace(w,'精修设计',['Agent']+route['guides']+list(route['methods']),'已生成精修副本，未渲染或写轨','已生成源码')
 return new,' · '.join([reason,*audit(v)])

def learn(w,rows):
 import editable as e,visual_memory as vm
 b=vm.profile(w);history=[]
 for r in rows:
  if not r[0].startswith('V'):continue
  f=e.Path(r[6]).resolve()
  if not re.fullmatch('[a-f0-9]{32}',f.parent.parent.name):continue
  p=e.folder(w.scope,f.parent.parent.name)
  if f.parent.parent!=e.output(p) or not (f.parent/'receipt.json').is_file():continue
  item=vm.read(f.parent/'refine.json',{})
  if item and item.get('brandId','')==(vm.key(b['name']) if b else ''):
   final=e.read(f.parent/'params.json')
   item['after']={k:final.get(k) for k in item['after']}
   if item not in history:history.append(item)
 if history:
  save(w.d/'final-art.json',history)
  if not b:
   history=[dict(kind=v['kind'],after={k:v['after'][k] for k in AXES if k in v['after']}) for v in history]
  if history:
   with vm.guard:
    f=vm.root(w)/'finishing'/((vm.key(b['name']) if b else 'general')+'.json')
    h=vm.read(f,{});h.pop(w.scope,None);h[w.scope]=history[-30:]
    vm.er.save_json(f,dict(list(h.items())[-30:]))
 return len(history)
