import csv,ast,json,types,re
import sys,os,hashlib,subprocess,math,time,uuid,shutil,threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
BASE=Path(__file__).resolve().parent
os.chdir(BASE)
ROOT=BASE.parent
DB=BASE/'work'
DB.mkdir(exist_ok=True)
for sub in ['thumb','projects','builds','evidence']:(DB/sub).mkdir(exist_ok=True)
ff=Path(__import__('imageio_ffmpeg').get_ffmpeg_exe())
probe=Path(shutil.which('ffprobe') or 'ffprobe.exe')
skill=Path(os.environ.get('AICUT_BRIDGE') or Path.home()/'.codex/skills/ai-cut-director/bridge')
def fn(file,name,**kw):
 p=skill/(file+'.py')
 f=next(n for n in ast.parse(p.read_text(encoding='utf-8-sig')).body if isinstance(n,ast.FunctionDef) and n.name==name)
 exec(compile(ast.Module(body=[f],type_ignores=[]),str(p),'exec'),kw)
 return kw[name]
direct=types.SimpleNamespace(frames=fn('direct','frames',fps=lambda:30),source_in=fn('direct','source_in',Path=Path,json=json))
match=fn('timeline','match',re=re,direct=direct,check=fn('workflow','check'))
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,v):
 tmp=p.with_suffix('.'+uuid.uuid4().hex+'.tmp');tmp.write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(p)
def ident(s):return hashlib.sha256(s.encode()).hexdigest()[:20]
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def stamp(p):
 s=Path(p).stat();return [s.st_size,s.st_mtime_ns]
def media(p,at=.5):
 p=p.resolve();ext=p.suffix.lower()[1:]
 k=next((k for k,ex in [('video','mp4 mov m4v mkv avi webm mts mxf'),('image','png jpg jpeg bmp webp'),('audio','wav mp3 aac flac m4a')] if ext in ex.split()),None)
 if not k or not p.is_file():return
 uid=ident(os.path.normcase(str(p)));sig=stamp(p)
 try:
  info=json.loads(subprocess.check_output([str(probe),'-v','error','-show_entries','stream=codec_type,width,height,duration:format=duration','-of','json',str(p)],timeout=25,stderr=subprocess.DEVNULL))
  vs=next((s for s in info['streams'] if s['codec_type']=='video'),{})
  duration=5 if k=='image' else float(vs.get('duration') or info['format']['duration'])
  if duration<1/30 or not math.isfinite(duration):return
 except Exception:return
 thumb=DB/'thumb'/(uid+'.jpg')
 if k!='audio' and (not thumb.exists() or thumb.stat().st_mtime_ns<sig[1]):
  try:subprocess.run([str(ff),'-loglevel','error','-y','-threads','2']+(['-ss',str(min(at,duration*.55))] if k=='video' else [])+['-i',str(p),'-frames:v','1','-vf','scale=480:-2','-q:v','4',str(thumb)],timeout=25,stderr=subprocess.DEVNULL)
  except subprocess.TimeoutExpired:pass
 return dict(id=uid,name=p.name,path=str(p),type=k,duration=duration,width=vs.get('width',0),height=vs.get('height',0),stamp=sig,thumb='/thumb/'+uid if thumb.exists() else '',url='/media/'+uid)
def scan(files):
 with ThreadPoolExecutor(4) as pool:return [x for x in pool.map(media,files) if x]
def project(name):return DB/'projects'/(ident(name)+'.json')
def empty(name):return dict(name=name,assets=[],shots=[],script='',musicId='')
def persist(s):
 save(project(s['name']),s);save(DB/'active.json',s['name'])
def shot(i,a,text,start,dur,cands):
 return dict(id='S%02d'%(i+1),text=text,assetId=a['id'],start=start,duration=dur,locked=False,candidates=cands)
def plan(s):
 vids=[a for a in s['assets'] if a['type']!='audio']
 if not vids:raise ValueError('请先导入视频或图片')
 lines=[v.strip() for v in re.split('[\n。！？]+',s['script']) if v.strip()]
 if not lines:raise ValueError('请填写脚本')
 out=[]
 for i,line in enumerate(lines):
  if i<len(s['shots']) and s['shots'][i]['locked']:
   out.append(s['shots'][i]);continue
  order=vids[i%len(vids):]+vids[:i%len(vids)]
  order.sort(key=lambda a:-len(set(a['name'].split('.')[0])&set(line)))
  a=order[0];out.append(shot(i,a,line,0,min(3,math.floor(a['duration']*30)/30),[m['id'] for m in order[:6]]))
 if any(x['locked'] for x in s['shots'][len(lines):]):raise ValueError('重新拆镜会删除已锁定镜头，请先解锁')
 s['shots']=out
