from clockrate import fps,samples,dims,rate
from pathlib import Path
from workflow import check,rows
from mcp import root,invoke
import sys,json,os,uuid,csv,subprocess as sp,re,io,difflib
import sound,captions
def current(w,allow_empty=False,timeline=True,inspect=False):
 import mcp,contexts
 check(getattr(w,'target',None) and mcp.target.get()==w.target,'请连接当前 Premiere 序列')
 lines=invoke('timeline-read').splitlines();h=lines[0].split('\t')
 check(len(h)>=12 and h[9]=='TIMELINE2','请关闭并重新打开 Premiere 扩展以加载新版桥接')
 check((h[1],h[5])==w.target,'当前工程或序列已切换')
 import clockrate
 clockrate.configure(h[8],h[4])
 data=[l.split('\t') for l in lines[1:]]
 check(all(len(r)==8 for r in data),'轨道读回不完整，请重试')
 contexts.publish(w,h,data)
 check(allow_empty or any(r[0]=='V1' for r in data),'当前序列 V1 为空，请先完成视频粗剪')
 return h,data
@__import__('workspace_v2').premiere_write
def submit(w,h,before,body):
 import timeline,contexts,urllib.parse
 now,tracks=current(w,allow_empty=True)
 check(timeline.signature(h,before)==timeline.signature(now,tracks),'工程、序列或轨道已变化，未写入，请重新确认')
 key=uuid.uuid4().hex;folder=root()/'jobs';folder.mkdir(exist_ok=True)
 path=folder/(key+'.tsv')
 snapshot=''.join('\n'+'\t'.join(r) for r in tracks)
 payload=['PROJECT\t'+h[1],h[5],h[8]+' '+h[4],'SNAP\t'+urllib.parse.quote(snapshot,safe="-_.!~*'()")]+body
 path.write_bytes(('\r\n'.join(payload)).encode('utf-8-sig' if body[0] in ('NATIVE1','DIALOG1','AUDIO2') or body[0].startswith('PATCH1') else 'utf8'))
 try:
  __import__('workspace_v2').mark_attempt()
  lines=invoke('timeline-write',sequence_key=key).splitlines()
 finally:path.unlink(missing_ok=True)
 hr=lines[0].split('\t')
 if body[0].startswith('VARIANT1\t'):return hr
 check(len(hr)>=12 and (hr[1],hr[5])==w.target,'写入回读目标不符，请检查当前序列')
 data=[r.split('\t') for r in lines[1:]]
 check(all(len(r)==8 for r in data),'轨道回读不完整')
 contexts.publish(w,hr,data)
 return data
def allocate(h,occupied,kind,a,b,preferred=2):
 # Half-open frame intervals. Respect compositing order and the host's locked tracks.
 check(kind in ('V','A') and 0<=a<b,'轨道区间无效')
 count=int(h[7 if kind=='V' else 6])
 tag='PATCH1:' if kind=='V' else 'ALOCK:'
 locked=next((v[len(tag):].split(',') for v in h if v.startswith(tag)),[])
 top=max([1]+[int(t[1:]) for t,x,y in occupied if t.startswith(kind) and t[1:].isdigit() and x<b and a<y])
 n=max(top+1,min(preferred,count+1))
 while str(n) in locked:n+=1
 return kind+str(n)

def free_lane(h,data,kind,a,b,preferred=2):
 return allocate(h,[(r[0],*frames(r)) for r in data],kind,a,b,preferred)

def frames(r):return round(float(r[1])*fps()),round(float(r[2])*fps())
def source_in(w,r,cache=None):
 # A cache belongs to one live snapshot. Never share it across Premiere writes.
 if cache is None:cache={}
 for name in ('source-links.json','director-native.json'):
  path=w.d/name
  if path not in cache:
   try:
    obj=json.loads(path.read_text('utf8'))
    cache[path]=obj.get('links',{}) if name=='director-native.json' else obj
   except (OSError,ValueError):cache[path]={}
  link=cache[path].get(r[0]+':'+r[7])
  if link and Path(r[6])==Path(link['path']):
   return max(0,link['inTime']+float(r[4])-link['readTime'])
 return float(r[4])
def video_bridge(h):
 check(h[12:13]==['VONLY1'],'当前 Premiere 仍在运行旧桥接脚本。请关闭 AiDir.Cut studioPR 面板后从「窗口 → 扩展」重新打开；若仍提示，请保存工程并重启 Premiere。')

def put(w,h,jobs,before,replace_lane=None,replace_exact_audio=False,position=None,code_node=None):
 if code_node is not None:check(len(jobs)==1 and len(jobs[0])==7 and re.fullmatch('[0-9]+',code_node),'选中片段标识无效')
 if replace_lane=='V1' and jobs and len(jobs[0])==6 and 'NATIVE1' in h:
  return native(w,h,before,{'V1':jobs})
 return _put(w,h,jobs,before,replace_lane,replace_exact_audio,position,code_node)

TICKS=254016000000
def audio_source(lane,a,b,path,offset=0,gain=0,fade=0,duck=None):
 import math
 fade=fade if isinstance(fade,(list,tuple)) else [fade,fade]
 check(len(fade)==2 and all(math.isfinite(float(v)) for v in (offset,gain,*fade)) and offset>=0,'音源参数无效')
 # Retain the original timing and send a bounded envelope, not rendered audio.
 env=[] if duck is None else list(duck)
 points=[]
 step=max(1,math.ceil(len(env)/160))
 for i in range(0,len(env),step):
  level=round(max(0,min(1,max(env[i:i+step]))),3)
  if points and len(points)>=2 and points[-1][1]==points[-2][1]==level:points.pop()
  points.append((i/20,level))
 return (lane,a,b,Path(path),round(offset*TICKS),'audio',max(-72,min(12,float(gain))),*map(float,fade),','.join(str(t)+':'+str(x) for t,x in points) or '-')

def source_links(w,rows,data):
 import edit_recipe as er
 path=w.d/'source-links.json'
 try:links=json.loads(path.read_text('utf8'))
 except (OSError,ValueError):links={}
 live={r[0]+':'+r[7]:r[6] for r in data}
 links={k:v for k,v in links.items() if live.get(k)==v.get('path')}
 actual={(r[0],*frames(r)):r for r in data}
 for t,a,b,p,off,kind,*_ in rows:
  r=actual.get((t,a,b))
  if r and p and Path(r[6])==Path(p):
   links[t+':'+r[7]]=dict(path=r[6],inTime=off/(TICKS if kind=='audio' else fps()),readTime=float(r[4]))
 er.save_json(path,links)

def audio_batch(w,h,jobs,data,expected=None,failed=None):
 import addon,studio
 items=[]
 for t,a,b,p in jobs:
  import creative
  try:key=studio.media_key(Path(p)) if expected is None or creative.stamp(str(p))==expected.get(str(p)) else ''
  except OSError:key=''
  items.append(dict(lane=t,a=a,b=b,file=str(p),name=Path(p).name,stamp=key))
 return addon.run_batch(w,h,data,'音乐音效',items,initial=failed)[1]

def _put(w,h,jobs,before,replace_lane=None,replace_exact_audio=False,position=None,code_node=None):
 rows=jobs;source=bool(rows and len(rows[0])==6)
 partial=bool(rows and len(rows[0]) in (7,10) and rows[0][0].startswith('V'))
 prefix=['DIALOG1'] if len(rows)==1 and rows[0][0]=='A1' and not replace_lane and 'DIALOG1' in h else []
 if rows and len(rows[0])==10 and rows[0][0].startswith('A'):
  full=replace_lane=='A1' and rows[0][0]=='A1' and 'VOICE2' in h
  check('AUDIO2' in h and len(rows)==1 and (full or not replace_lane and rows[0][0]!='A1') and re.fullmatch('A[1-9][0-9]*',rows[0][0]) and 0<=rows[0][1]<rows[0][2] and rows[0][5]=='audio','原音轨写入需要新桥接，请重开扩展或重启 Premiere')
  jobs=[rows[0][:4]];prefix=['AUDIO2']
 if partial:
  check(any(field.startswith('PATCH1:') for field in h) and not replace_lane and all(re.fullmatch('V[1-9][0-9]*',t) and 0<=a<b and off>=0 and kind in ('video','still') and (j>0 if t=='V1' else j==0) for t,a,b,p,off,kind,j,*fx in rows),'单镜任务无效')
  jobs=[r[:4] for r in rows];prefix=['PATCH1'+('\t'+str(position) if position is not None else '')]
  if code_node is not None:prefix=['PATCH1\tCODE1\t'+code_node]
 if source:
  video_bridge(h)
  check(replace_lane=='V1' and all(t=='V1' and 0<=a<b and off>=0 and kind in ('video','still') for t,a,b,p,off,kind in rows),'原片任务无效')
  jobs=[r[:4] for r in rows]
 check(jobs and all(Path(p).is_file() and not re.search(r'[\t\r\n]',str(p)) for t,a,b,p in jobs),'素材缺失')
 for t,a,b,p in jobs:
  if t.startswith('A') and t!='A1':
   for r in before:
    if r[0]==t and frames(r)[1]>a and frames(r)[0]<b:
     if replace_exact_audio and len(jobs)==1 and frames(r)==(a,b):continue
     check(Path(r[6]).parent.parent==w.d/'sound' and (Path(r[6]).parent/'配音方案.json').is_file() and frames(r)==(a,b),t+' 已有手动片段或落点发生变化，请先移开该片段')
 data=submit(w,h,before,prefix+(['SOURCE'] if source else [])+(['FULL\t'+replace_lane] if replace_lane else [])+['\t'.join(map(str,r)) for r in rows])
 def unaffected(records):
  return sorted((r[0],frames(r),r[4],r[6]) for r in records if r[0]!=replace_lane and not any(t==r[0] and frames(r)[1]>a and frames(r)[0]<b for t,a,b,_ in jobs))
 if replace_lane:check([frames(r) for r in data if r[0]==replace_lane]==[(a,b) for t,a,b,p in jobs],'整轨回读不一致，请检查时间轴')
 check(unaffected(data)==unaffected(before),'相邻轨道发生变化，请撤销并检查声道映射')
 for t,a,b,p in jobs:
  check(t=='S' or any(r[0]==t and frames(r)==(a,b) and r[5]=='online' and Path(r[6])==Path(p) for r in data),f'{t} 第 {a} 帧回读异常，请检查当前序列')
 if (source or partial or prefix==['AUDIO2']) and getattr(w,'d',None):source_links(w,rows,data)
 return '已写入当前序列 '+h[2]+' · '+str(len(jobs))+' 段'+(' · 部分音量或动效参数未生效' if 'FXWARN' in getattr(w,'clipHeader',[]) else '')
def table(folder,records,note):
 f=folder/'清单.csv';head=f.read_text(encoding='utf-8-sig').splitlines()[0]
 with f.open('w',encoding='utf-8-sig',newline='') as stream:
  out=csv.writer(stream);out.writerow(head.split(','));out.writerows(records)
 (folder/'审核.md').write_text('# '+folder.name+'\n\n'+note+'\n',encoding='utf8')
def audioTable(w,s,folder):
 def shot(t):return next((n.split()[0] for n,a,b,p in w.meta['video'][0] if a<=round(t*fps())<b),'全片')
 records=[[shot(c['a']),'音乐' if c['kind']=='music' else '音效',str(c['a'])+'–'+str(c['b']),s['items'][c['item']]['name'],str(c['gain'])+' dB '+str(c['fade']),'待核对',c['title']] for c in s['cues'] if c['item']!=None]
 check(records,'请先选配音乐和音效')
 table(folder,records,'共 %d 个声音落点。请在当前序列试听并确认音源授权。'%len(records))
 (folder/'选配.json').write_text(json.dumps(s,ensure_ascii=False),encoding='utf8')
def sync(w,h,data):
 d,s=sound.get(w)
 for row in data:
  if not row[0].startswith('A') or row[0]=='A1':continue
  folder=Path(row[6]).parent
  if folder.parent!=w.d/'sound' or not (folder/'配音方案.json').exists():continue
  source=json.loads((folder/'配音方案.json').read_text(encoding='utf8'))
  for c in source['cues']:
   if (round(c['a']*fps()),round(c['b']*fps()))!=frames(row) or c['item']==None:continue
   idx=next((j for j,u in enumerate(s['items']) if u['path']==source['items'][c['item']]['path']),None)
   for dest in s['cues']:
    if idx!=None and all(dest[k]==c[k] for k in ['a','b','kind']):
     dest.clear();dest.update(c,item=idx)
 if s!=sound.get(w)[1]:
  s['rev']+=1;sound.save(d,s)
 return d,s
def caption_status(w):
 path=getattr(w,'captionProgress',None)
 if path:
  try:return json.loads(path.read_text('utf8'))
  except (OSError,ValueError):pass
 return getattr(w,'captionStage',{})

def apply(w,x):
 if x.get('op')!='caption':return _apply(w,x)
 w.captionStage=dict(text='定位 A1 原声和各轨配音')
 try:return _apply(w,x)
 finally:
  p=getattr(w,'captionProgress',None)
  w.captionProgress=None;w.captionStage={}
  if p:
   try:p.unlink(missing_ok=True)
   except OSError:pass

def _apply(w,x):
 state=w.active(x['version']);folder=w.project/x['version'];op=x['op']
 n=7 if op in ['sync','auto','use','render'] else 8 if op in ['caption','title'] else state['stage']
 if state['stage']!=n or state['state']!='draft':
  folder=w.d/'panel-edits'/str(n);folder.mkdir(parents=True,exist_ok=True)
  if n in [7,8] and not (folder/'清单.csv').exists():
   (folder/'清单.csv').write_text(('镜号,音轨,入出点,音源,增益与淡变,授权,试听' if n==7 else '镜号,开始秒,结束秒,字幕')+'\n',encoding='utf-8-sig')
 h,data=current(w,allow_empty=True) if op=='caption' else current(w)
 if op=='sync':

  sync(w,h,data);return dict(message='已经同步 '+h[2])
 if op in ['auto','use','render']:
  d,s=sound.get(w);check(s['rev']==x['rev'],'音频已更新，请刷新')
  if op!='render':
   result=sound.apply(w,x,commit=False);s=result['plan']
  items,failed=sound.native_cues(s,int(x['cue']) if op=='use' else None)
  check(items or failed,'没有可写入的音频')
  msg=__import__('addon').run_batch(w,h,data,'音乐音效',items,initial=failed)[1]
  if op!='render':sound.save(d,s)
  audioTable(w,s,folder)
  return dict(message=msg+' · A1 原声保留')
 if op=='replace':
  t=x['target']
  check(any(r[0]=='V1' and r[7]==str(t['id']) and frames(r)==(t['a'],t['b']) for r in data),'请重新选中 V1 片段')
  import studio
  idx=int(x['index']);at=float(x.get('at',0))
  state=w.state()
  check(t['track']=='V1' and 0<=idx<len(state['clips']) and x['kind']=='替换','剪点已更新')
  _,a,b,_=w.meta['video'][0][idx]
  check((a,b)==(t['a'],t['b']) and any(u['key']==x['key'] and u['at']==at for u in state['pool']),'请重新选择候选素材')
  path=Path(w.files[x['key']])
  check(path.is_file() and 0<=at<100000 and path.suffix.lower() in studio.MEDIA,'请选择本地视频或图片')
  dur=studio.length(w,path)
  off=round(at*fps()) if dur else 0
  check(not dur or off+b-a<=round(dur*fps()),'原片时长不足，请调整入点')
  msg=put(w,h,[('V1',a,b,path,off,'video' if dur else 'still',idx+1)],data)
  w.record(dict(x,kind='采用'));return dict(message=msg)

 key=uuid.uuid4().hex[:10]
 if op=='caption':
  import studio,caption_sources as cs
  session=studio.read(w)
  tracks,fixed,lanes,used,trim=cs.plan(w,session,data)
  check(tracks or fixed,'未找到在线 A1 原声或本工程生成的配音')
  job=folder/('识别_'+key+'.json');w.captionProgress=job.with_suffix('.progress')
  lines=[];words=[];notes=['、'.join(lanes),'复用配音原文 '+str(used)+' 段']
  if trim:notes.append('剪短或变更后重新识别 '+str(trim)+' 段')
  if tracks:
   w.captionStage=dict(text='加载 Vosk 中文完整版')
   job.write_text(json.dumps(dict(project=str(w.tools.parent/'project'),tracks=tracks,progress=str(w.captionProgress),captionMode=True)),encoding='utf8')
   try:
    p=sp.run([sys.executable,'-B',str(Path(captions.__file__).resolve()),str(job)],cwd=w.tools/'speech',capture_output=True,creationflags=sp.CREATE_NO_WINDOW,timeout=480)
    check(not p.returncode,'识别失败 '+p.stderr.decode('utf8','replace')[-260:])
    lines=json.loads(job.with_suffix('.jsonl').read_text(encoding='utf8'))
    words=json.loads(job.with_suffix('.words.json').read_text(encoding='utf8'))
    bad=job.with_suffix('.failed')
    if bad.exists():notes.append('未识别 '+bad.read_text(encoding='utf8')+' 段')
   except (OSError,ValueError,sp.TimeoutExpired) as exc:
    if not fixed:raise
    notes.append('部分原声识别失败，仅保留可用结果')
   finally:
    try:w.captionProgress.unlink(missing_ok=True)
    except OSError:pass
  w.captionStage=dict(text='准备上下文与脚本参考')
  f=job.with_suffix('.srt');ref=w.video/'字幕.srt'
  if lines and ref.exists() and x.get('proof') and len(lanes)==1 and lanes[0]=='A1':
   try:
    w.captionStage=dict(text='参考已有字幕校正专名')
    def secs(v):
     h1,m1,v1=v.replace(',','.').split(':');return int(h1)*3600+int(m1)*60+float(v1)
    other=[[secs(a),secs(b),t] for a,b,t in re.findall(r'([\d:,]+) --> ([\d:,]+)\n([^\n]+)',ref.read_text(encoding='utf-8-sig'))]
    for r in lines:
     t=''.join(t for a,b,t in other if a<r[1] and b>r[0])
     t=re.sub(r'\W','',t);m=difflib.SequenceMatcher(None,r[2],t,autojunk=False).get_matching_blocks()[:-1]
     if m and sum(k.size for k in m)>.65*len(r[2]):
      alt=t[m[0].b:m[-1].b+m[-1].size]
      if abs(len(alt)-len(r[2]))<=1 and len(alt)>=len(r[2]) and cs.valid(dict(spoken=r[2],reference=[t],terms=[]),alt):r[2]=alt
   except (ValueError,OSError,IndexError):notes.append('已有字幕不可用，保留识别结果')
  if lines and x.get('astraProof') is True:
   import astra,voice_desk,visual_memory
   w.captionStage=dict(text='Agent 按脚本和上下文校对 · '+str(len(lines))+' 条')
   try:
    astra.select('low')
    changed,unchanged=astra.proofread(lines,session['shots'],voice_desk.lexicon(session),visual_memory.profile(w).get('name',''))
    notes.append('Agent 更新 '+str(changed)+' 组')
    if unchanged:notes.append('未确认保留原文 '+str(unchanged)+' 条')
   except InterruptedError:raise
   except Exception:notes.append('校对不可用，已保留本地识别')
  w.captionStage=dict(text='按音频词边界和当前剪点对齐字幕')
  lines=cs.combine(cs.reflow(lines,words,tracks),fixed)
  original_lines=lines
  lines=cs.finish_cues(lines)
  check(lines,'未识别到可用对白')
  f.write_text('\n\n'.join(f'{i+1}\n{captions.stamp(a)} --> {captions.stamp(b)}\n{t}' for i,(a,b,t) in enumerate(lines))+'\n',encoding='utf-8-sig')
  miss=0
  if x.get('semantic') or x.get('language'):
   import story_tools
   lines,miss=story_tools.subtitles(original_lines,x.get('language',''),x.get('semantic'),lambda t:setattr(w,'captionStage',dict(text=t)),words)
   lines=cs.finish_cues(lines)
   check(lines,'未生成可显示的字幕')
   f=f.with_name(f.stem+'-排版.srt')
   f.write_text('\n\n'.join(f'{i+1}\n{captions.stamp(a)} --> {captions.stamp(b)}\n{t}' for i,(a,b,t) in enumerate(lines))+'\n',encoding='utf-8-sig')
  w.captionStage=dict(text='导入 Premiere · '+str(len(lines))+' 条字幕')
  msg=put(w,h,[('S',0,0,f)],data)
  __import__('craft').trace(w,'字幕',['字幕对齐'],'已导入 '+str(len(lines))+' 条')
  table(folder,[[str(i+1),a,b,t] for i,(a,b,t) in enumerate(lines)],'请校对字幕专名、数字、断句及时间码。文件 '+f.name)
  return dict(message=msg+' · '+' · '.join(notes)+' · '+str(len(lines))+' 条字幕 · '+str(f)+(f' · {miss} 条处理失败，保留原文' if miss else ''))
 raise ValueError('请使用动画制作或字幕花字的生成预览功能')

def native(w,h,data,tracks):
 "One preflighted CEP job, keeping source clips and non-target lanes."
 import studio,edit_recipe as er
 check('NATIVE1' in h,'请关闭再打开 Premiere 扩展加载原片桥接')
 er.plan_check(h,data,tracks)
 check(set(tracks) in ({'V1'},{'V1','A1'}),'无效导演轨道')
 body=['NATIVE1','FULL\tV1']
 if 'A1' in tracks:body.append('WITH_A1')
 sparse='SPARSE1' in h and not any(r[0]=='A1' for r in data)
 end=tracks['V1'][-1][2]
 check(end>0,'无效时间轴长度')
 parts={t:[j for j in jobs if j[3] is not None] for t,jobs in tracks.items()}
 gaps=len(parts['V1'])!=len(tracks['V1'])
 sound=parts.get('A1')
 if sound is not None and (not sound or (not sparse and (sound[0][1]!=0 or sound[-1][2]!=end or any(i[2]!=j[1] for i,j in zip(sound,sound[1:]))))):gaps=True
 if gaps:
  check('SPARSE2' in h,'当前剪辑含空位，请重开扩展加载新版原片桥接')
  order=','.join(str(i) for i,row in enumerate(tracks['V1'],1) if row[3] is not None)
  body.append('SPARSE2\t'+str(end)+('\t'+order if order else ''))
 for lane in ('V1','A1'):
  if lane not in tracks:continue
  last=0
  for t,a,b,p,off,kind in tracks[lane]:
   check(t==lane and (a>=last if lane=='A1' and (sparse or gaps) else a==last) and last<=a<b<=end and off>=0,'原片时间范围无效')
   last=b
   if p is None:
    check(kind=='gap' and gaps,'无效预留位置');continue
   check(Path(p).is_file() and not re.search(r'[\r\n\t]',str(p)),'原片不可用')
   body.append('\t'.join(map(str,(lane,a,b,p,off,kind))))
  check(last==end or lane=='A1' and (gaps or sparse),'声音与画面长度不一致')
 er.save_json(studio.folder(w)/('before-cut-'+studio.uid()+'.json'),dict(state=studio.read(w),timeline=data,header=h))
 after=submit(w,h,data,body)
 def verify(records):
  for lane,items in parts.items():
   actual=[r for r in records if r[0]==lane]
   check(len(actual)==len(items),lane+' 段数回读不符，请核对并撤销')
   for r,(_,a,b,p,off,kind) in zip(actual,items):
    check(frames(r)==(a,b) and Path(r[6])==p and r[5]=='online',f'{lane} 第 {a} 帧回读不符，请核对并撤销')
  check([r for r in data if r[0] not in tracks]==[r for r in records if r[0] not in tracks],'非目标轨道发生改变，请核对并撤销')
 verify(after)
 _,records=current(w,allow_empty=True)
 verify(records)
 source_links(w,[j for jobs in parts.values() for j in jobs],records)
 return '已写入并回读 '+' · '.join(f'{k} {len(items)} 段' for k,items in parts.items())+' · '+studio.timeline_code(tracks['V1'][-1][2])
