"""Local method selection. Never invokes a model or scans media."""
import re, time, threading
lock=threading.Lock()
RULES=[
 ('logo|标志|吉祥物|IP形象','IP as Logo','以一处可识别轮廓和负形建立记忆点，小尺寸保留原标志比例与字形'),
 ('水墨|国风|宣纸|非遗','Ink in Motion','以笔锋方向驱动遮罩，浓墨收边与湿墨扩散错时，纸白处留读'),
 ('软件|界面|操作|点击|SaaS','MengTo','按操作焦点重排界面主次，指针先行、控件反馈、其余区域减弱'),
 ('图表|数据|流程|原理|演绎','Motion Canvas','用同一对象的路径、尺度变化讲清关系，先建立基准再呈现变化，不编造数值'),
 ('人名条|职务|人物介绍','Lower Thirds','姓名与机构职务分层，避开人物视线和对白安全区'),
 ('音乐|节拍|鼓点','Vibe Motion Dance','按已有节拍证据安排起势和落点，间奏留白，禁止臆测拍点'),
 ('人物|人像|对话|电影|纪实|摄影|实拍|演员','电影摄影','同场保持视线轴和主光方向，交代前后景、焦点转移与演员入出画方向'),
 ('商品|产品|品牌|广告|招商','OpenMontage','从使用情境过渡到产品细节，以真实卖点和可读品牌收尾'),
 ('替换|复刻|参考','hypit','分清替换对象和锁定区域，保留参考的空间层次，不迁移原片品牌文字'),
 ('动作|分场|剧情|穿越|转场|运镜','Cinetic','起势、动作峰值、停留分别落在具体时刻，利用视线、遮挡或轮廓接下一镜')]

# Local capability metadata. A method can guide a request without being a runtime.
AXES=['framing','movement','transition','sound','hierarchy','continuity']
_DIMENSIONS={
 'rhythm':r'节奏|快慢|剪点|剪辑速度|卡点|节拍|镜长|鼓点|切点',
 'framing':r'构图|景别|取景|机位|画幅',
 'movement':r'运镜|镜头运动|推拉|摇移|跟拍',
 'transition':r'转场|切换方式',
 'sound':r'声音|声画|音效|配乐|音轨|原声',
 'hierarchy':r'视觉层级|排版|字体|配色|色调|色彩|光影',
 'continuity':r'连续性|衔接|动作匹配|视线轴'}
_AUDIO={'audio','声音','配音','音效','音乐'}
CAPABILITIES={name:dict(type='method',pattern=pat,guide=rule) for pat,name,rule in RULES}
CAPABILITIES.update({
 'Video Shotcraft':dict(type='method',guide='按动作接点、景别反差与声音落点选已有素材，服从原声、手动锁定和镜头顺序'),
 '节奏适配':dict(type='method',guide='参考只提供节拍和镜长，不迁移画面、人物、声音或品牌'),
 '构图':dict(type='method',guide='明确视觉焦点和空间层次，尊重用户排除项'),
 **{n:dict(type='guide') for n in ('Taste Skill','Impeccable','Motion Graphics','Caveman','Agent-Reach')},
 **{n:dict(type='renderer') for n in ('HyperFrames','Remotion','FFmpeg')},
 **{n:dict(type='generator') for n in ('Agent','GPT Image','Qwen3-TTS')},
 **{n:dict(type='host') for n in ('Premiere','Graphify','本地文件检索','yt-dlp')}
})
def positive(text):
 return re.sub(r'(?:不要|不用|不需要|拒绝|禁止|禁用|不加|不使用|无须|无需|不做|不参考|避免|去掉|取消|不想要|不出现|不允许|不采用|不显示|不包含|不带|不生成|不加入|无(?=音乐|人物|配乐|标志|文字|转场)|\b(?:no|without|avoid)\s+)(?:(?!但|改用|改为|改成|换为|改做|改以|转为|保留|换成|而是|只要|仅用|[，,。；;\n！？]).)*',' ',str(text),flags=re.I)
def reference_scope(text='',agent=None,previous=None):
 """Handle structured decisions and legacy two-way scope without another inference."""
 text=str(text or '').split('参考策略（用户最新要求和本片脚本优先）')[0][:6500]
 prior=previous if isinstance(previous,dict) else {}
 all_axes=list(_DIMENSIONS)
 axes=[k for k in all_axes if k in (prior.get('axes') or [])] if isinstance(prior.get('axes'),list) else []
 if not isinstance(prior.get('axes'),list):axes=['rhythm'] if prior.get('rhythmOnly') is True else all_axes[:]
 expanded=r'(?:不只是|不只|不仅仅|不仅|并非只|并非仅|不限于|不止|不是只|不是仅|(?:不要|不想|不应|不能|不可|别|不必|无需|不希望)(?:再)?[只仅])'
 clauses=re.split('[，,。；;\n！？]',text)
 restrict=False;more=False;allow=set();deny=set()
 for clause in clauses:
  if not clause.strip():continue
  multi=bool(re.search(expanded,clause))
  cleaned=re.sub(expanded,'',clause)
  clean=positive(cleaned)
  refs=set(k for k,v in _DIMENSIONS.items() if re.search(v,clean))
  excluded=set(k for k,v in _DIMENSIONS.items() if k not in refs and re.search(v,cleaned))
  if re.search(r'(?:参考|借[用鉴]|复刻|模仿|照搬|跟随|沿用|学|迁移|复制|照着)',cleaned):deny.update(excluded)
  if not refs:continue
  if multi:more=True
  if re.search(r'按(?:本片|原稿|原有|原来|脚本|原台词|当前|实际|自己)|保持(?:原来|原有|现有)',clean):deny.update(refs);continue
  if not multi and re.search(r'(?:只|仅)(?!要是|是要).{0,12}(?:'+ '|'.join(_DIMENSIONS.values()) + r')|(?:节奏|快慢|剪点)(?:即可|就行)',clean):
   restrict=True;allow.update(refs)
  elif re.search(r'参考|借[用鉴]|模仿|复刻|还要|也要|也学|也保留|还需要|同时|再加|以及',clean):allow.update(refs)
 if type(agent) is bool:
  if agent:axes=['rhythm']
  elif restrict and allow-{'rhythm'}:axes=[k for k in all_axes if k in allow]
  elif axes==['rhythm'] or more:axes=all_axes[:]
 elif restrict and allow:axes=[k for k in all_axes if k in allow]
 elif more:axes=all_axes[:]
 elif allow:axes=[k for k in all_axes if k in axes or k in allow]
 if agent is not True:axes=[k for k in axes if k not in deny or k in allow]
 return dict(rhythmOnly=axes==['rhythm'],axes=axes,source='agent' if type(agent) is bool else ('local' if text else 'saved'))
def rhythm_only(text):
 return reference_scope(text)['rhythmOnly']
def brief(requirement,context='',stage='创作',*,scope=None):
 """Pure, bounded, stage-specific route. No network, files or agent calls."""
 req=str(requirement or '')[:6500]
 hints=str(context or '')[:2000]
 scope=reference_scope(req) if not isinstance(scope,dict) else reference_scope('',previous=scope)
 if stage in _AUDIO:return dict(methods={},referenceScope=scope,guides=[],stage=stage)
 methods={}
 if stage=='剪辑':methods['Video Shotcraft']=CAPABILITIES['Video Shotcraft']['guide']
 if scope['rhythmOnly']:methods['节奏适配']=CAPABILITIES['节奏适配']['guide']
 clean=positive(req)
 secondary=positive(hints)
 for name,spec in CAPABILITIES.items():
  pattern=spec.get('pattern')
  if not pattern or scope['rhythmOnly'] and name=='hypit':continue
  if re.search(pattern,clean,re.I) or (not re.search(pattern,req,re.I) and re.search(pattern,secondary,re.I)):
   methods[name]=spec['guide']
 if not methods:methods['构图']=CAPABILITIES['构图']['guide']
 return dict(methods=methods,referenceScope=scope,guides=['Taste Skill','Impeccable'],stage=stage)
def choose(text,stage='创作'):
 return brief(text,stage=stage)['methods']
def routing(requirement,context='',stage='创作'):
 return brief(requirement,context,stage)['methods']
SEMANTIC=' 依用户最新要求的完整语义选择剪法与设计。methods 仅供参考，忽略被否定、与当前创意冲突或缺少依据的方法，可自主补足未列出的手法。'
def trace(w,stage,methods,effect,status=None):
 try:
  import visual_memory as vm
  with lock:
   path=w.d/'method-log.json'
   rows=vm.read(path,[])
   if not isinstance(rows,list):rows=[]
   advised=[];executed=[]
   for name in dict.fromkeys(methods):
    spec=CAPABILITIES.get(name,{})
    if spec.get('type') in ('method','guide') or stage in ('生成任务','素材回传'):advised.append(name)
    elif spec.get('type') in ('renderer','host','generator') and status!='已调整':executed.append(name)
   row=dict(guidance=advised,executed=executed,at=int(time.time()),status=status or {'独立源码':'已生成源码','代码预览':'已打开预览','渲染':'已渲染','本地预览':'已渲染','生成任务':'待回传','自由配音':'已生成候选','参考分析':'已分析'}.get(stage,'设计指导'),stage=stage,methods=list(methods),effect=effect)
   vm.er.save_json(path,(rows+[row])[-60:])
 except (OSError,ValueError,AttributeError,TypeError):pass
def style(item,only=False,scope=None):
 result={k:item[k] for k in ('median','long') if k in item}
 if item.get('rhythm'):result['rhythm']=re.sub('^仅参考节奏，保留脚本顺序、人物和实际声音。','',str(item['rhythm']))[:210]
 if only and item.get('rhythm'):result['scope']='仅参考节奏，保留当前脚本和声音'
 if not only and item.get('language'):result['scope']='按用户指定维度参考，不迁移原文和品牌'
 if not only and 'language' not in item and item.get('note'):result['note']=str(item['note'])[:450]
 axes=scope.get('axes',list(_DIMENSIONS)) if isinstance(scope,dict) else list(_DIMENSIONS)
 if 'rhythm' not in axes:
  for key in ('median','long','rhythm'):result.pop(key,None)
 if len(axes)<len(_DIMENSIONS):result.pop('note',None)
 if not only and isinstance(item.get('language'),dict):
  result['language']={k:v[:110] for k,v in item['language'].items() if k in AXES and k in axes and isinstance(v,str) and v.strip()}
 return result
def selected(w,x):
 if not re.fullmatch(r'(?:[a-f0-9]{32}|expo-dialogue)',str(x.get('style',''))):return {}
 import edit_recipe as er
 scope=x.get('referenceScope')
 try:
  profile=next((p for p in er.profiles(w) if isinstance(p,dict) and p.get('id')==x['style']),None)
  if not profile:return {}
  if not isinstance(scope,dict):
   scope=reference_scope(x.get('referenceRequest') or x.get('request',''),x.get('rhythmOnly'),profile.get('referenceScope'))
  else:scope=reference_scope('',previous=scope)
  return style(profile,scope['rhythmOnly'],scope)
 except (OSError,TypeError,ValueError,KeyError):return {}
if __name__=='__main__':
 import sys,json
 print(json.dumps(choose(' '.join(sys.argv[2:]),sys.argv[1]),ensure_ascii=False))
