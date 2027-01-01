import base64,io,json,os,sys,http.client,threading
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
ui_port=int(os.getenv('AIDIR_PORT','18842'))
root=Path(__file__).resolve().parent
studio=root.parent/'AI-Cut-Director-Studio'
sys.path.insert(0,str(studio))
from native42 import u,c,w,ImageGrab,Image,np,require
from core import read,DB,project,time
lock=threading.Lock()
def seek(i,back=False,bind=False,s=None):
 import bisect
 from itertools import accumulate
 from auto6 import version
 from core import save
 if s is None:s=read(project(read(DB/'active.json')))
 ends=list(accumulate(round(v['duration']*30) for v in s['shots']))
 require(0<=i<len(ends),'镜号无效')
 total=ends[-1]/30
 target=792*((ends[i-1] if i else 0)+ends[i])/(2*ends[-1])
 handles=[]
 @c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
 def visit(hwnd,_):
  t=c.create_unicode_buffer(100);u.GetWindowTextW(hwnd,t,100)
  if t.value=='剪映专业版' and u.IsWindowVisible(hwnd) and not u.IsIconic(hwnd):
   r=w.RECT();u.GetWindowRect(hwnd,c.byref(r))
   if (r.left,r.top,r.right,r.bottom)==(-11,-11,3851,2099):handles.append(hwnd)
  return True
 u.EnumWindows(visit,0)
 require(len(handles)==1,'请只打开一个剪映编辑窗口并最大化，使用已校准的 4K 布局')
 h=handles[0]
 refpath=DB/('layout-'+version(s)+'.png')
 u.SetForegroundWindow(h);time.sleep(.45)
 def grab():
  r=w.RECT();u.GetWindowRect(h,c.byref(r))
  require(u.GetForegroundWindow()==h and (r.left,r.top,r.right,r.bottom)==(-11,-11,3851,2099),'请切回已校准剪映窗口')
  im=ImageGrab.grab(bbox=(-11,-11,3851,2099),all_screens=True).resize((1931,1055));im.thumbnail((960,600))
  if bind:
   require(im.getpixel((75,420))!=im.getpixel((75,350)),'未检测到时间线')
   im.crop((0,0,790,503)).save(refpath)
   return im
  require(refpath.is_file(),'请先绑定当前剪映窗口')
  ref=Image.open(refpath)
  for box in [(425,3,510,13),(46,57,296,135),(71,375,790,477)]:
   require(np.abs(np.array(im.crop(box),float)-np.array(ref.crop(box),float)).mean()<2,'工程或布局已变动')
  return im
 if bind:
  grab();return dict(status='已绑定当前窗口')
 if back:
  im=grab()
  pos=int(np.array(im)[330:370,71:864,0].mean(axis=0).argmax())
  return dict(index=min(len(ends)-1,bisect.bisect_right(ends,pos*ends[-1]/792)),position=round(pos*total/792,2))
 grab()
 x=round((71+target)*3862/960)-11
 u.SetCursorPos(x,1278);time.sleep(.2)
 require(u.GetForegroundWindow()==h,'焦点改变')
 u.mouse_event(2,0,0,0,0);u.mouse_event(4,0,0,0,0);time.sleep(.8)
 im=grab()
 arr=np.array(im)[330:370,71:864,0].mean(axis=0)
 pos=int(arr.argmax())
 require(abs(pos-target)<4,'播放头位置未确认')
 buf=io.BytesIO();im.crop((343,44,749,271)).save(buf,'JPEG',quality=93)
 return dict(position=round(pos*total/792,2),img=base64.b64encode(buf.getvalue()).decode())
class H(SimpleHTTPRequestHandler):
 def __init__(self,*a,**k):super().__init__(*a,directory=str(root/'web/dist'),**k)
 def end_headers(self):
  if self.path.split('?',1)[0] in ('/', '/index.html'):
   self.send_header('Cache-Control','no-cache, must-revalidate')
  self.send_header('X-AICut-Workbench','studio-a')
  super().end_headers()
 def respond(self,data,code=200):
  b=json.dumps(data).encode();self.send_response(code);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def route(self):
  if self.headers.get('Host')!=f'127.0.0.1:{ui_port}' or self.headers.get('Sec-Fetch-Site')=='cross-site':return self.send_error(403)
  if self.command!='GET' and self.headers.get('Origin')!=f'http://127.0.0.1:{ui_port}':return self.send_error(403)
  try:
   import urllib.parse,subprocess
   from core import ff
   path=urllib.parse.urlsplit(self.path).path
   if path.startswith('/still/'):
    uid=path.split('/')[-1]
    a=next((a for a in read(project(read(DB/'active.json')))['assets'] if a['id']==uid and a['type']=='video'),None)
    if not a:return self.send_error(404)
    try:
     frame=int(urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)['f'][0])
     at=min(max(0,frame/30),max(0,a['duration']-.05))
     data=subprocess.check_output([str(ff),'-loglevel','error','-threads','2','-ss',str(at),'-i',a['path'],'-frames:v','1','-vf','scale=960:-2','-q:v','3','-f','image2pipe','-vcodec','mjpeg','-'],stderr=subprocess.DEVNULL,timeout=15)
     if not data:raise ValueError()
    except Exception:return self.send_error(422)
    self.send_response(200);self.send_header('Content-Type','image/jpeg');self.send_header('Content-Length',str(len(data)));self.end_headers()
    try:self.wfile.write(data)
    except OSError:pass
    return
   n=int(self.headers.get('Content-Length','0'))
   if not 0<=n<=32000000:return self.send_error(413)
   body=self.rfile.read(n) if n else None
   if self.path=='/dir/flow' and self.command=='POST':
    from studio_flow import handle
    return self.respond(handle(json.loads(body),lock))
   if self.path=='/dir/local' and self.command=='POST':
    return self.respond(dict(error='请使用工作台时间线，确认后同步'),409)
   if self.path=='/dir/cut' and self.command=='POST':
    from project_cut import edit
    data=json.loads(body)
    with lock:
     if data.get('op') in ('export','swapDraft'):raise ValueError('请在工作台确认同步至剪映')
     if data.get('op') in ('bind','back','seek'):
      current=edit(dict(key=data['key']))
      require(current.get('rev')==data['rev'],'请先同步脚本')
      current['native']=seek(int(data.get('i',0)),data['op']=='back',data['op']=='bind',current['plan'])
      return self.respond(current)
     return self.respond(edit(data))
   if self.path.startswith('/dir/screen/') and self.command=='GET':
    from screened import serve
    return serve(self,self.path.split('/')[-1])
   if self.path.startswith('/dir/motion/') and self.command=='GET':
    from desk_media import lookup
    from screened import stream
    import project_cut
    key,uid=self.path.split('/')[3:]
    with lock:a=lookup(key,uid)
    file=Path(a['path']).resolve()
    if (
        a.get("origin") != "generated"
        or not any(
            file.is_relative_to((root / ".stories" / ".aicut" / key / "generated" / x).resolve())
            for x in ("remotion", "motion")
        )
        or file.suffix not in (".mp4", ".mov")
        or project_cut.stamp(file) != a["stamp"]
    ):
        return self.send_error(404)
    return stream(self,file.with_name('preview.mp4') if file.suffix=='.mov' else file,False)
   if self.path.startswith('/dir/audition/') and self.command=='GET':
    from voice_workbench import excerpt
    key,uid,first,last=self.path.split('/')[3:]
    data=excerpt(key,uid,first,last,lock)
    self.send_response(200)
    self.send_header('Cache-Control','no-store')
    self.send_header('Content-Type','audio/wav')
    self.send_header('Content-Length',str(len(data)))
    self.end_headers()
    self.wfile.write(data)
    return
   if self.path.startswith('/dir/listen/') and self.command=='GET':
    import project_cut,mimetypes,re
    key,uid=self.path.split('/')[3:]
    with lock:
     from desk_media import lookup
     if uid.startswith('clone-'):
      import local_voice
      a=local_voice.preview(key,uid[6:])
     else:a=lookup(key,uid)
     if a['type']!='audio':raise ValueError('请选择音频')
    if project_cut.stamp(a['path'])!=a['stamp']:raise ValueError('原声音文件已变更')
    with open(a['path'],'rb') as stream:
     size=os.fstat(stream.fileno()).st_size
     match=re.fullmatch(r'bytes=(\d+)-(\d*)',self.headers.get('Range',''))
     lo,hi=(int(match[1]),min(int(match[2] or size-1),size-1)) if match else (0,size-1)
     if lo>hi:return self.send_error(416)
     self.send_response(206 if match else 200)
     if match:self.send_header('Content-Range',f'bytes {lo}-{hi}/{size}')
     self.send_header('Accept-Ranges','bytes')
     self.send_header('Content-Type',mimetypes.guess_type(a['path'])[0] or 'audio/mpeg')
     self.send_header('Content-Length',str(hi-lo+1));self.end_headers()
     stream.seek(lo)
     while lo<=hi:
      buf=stream.read(min(65536,hi-lo+1))
      if not buf:break
      self.wfile.write(buf);lo+=len(buf)
     return
   if self.path.startswith('/dir/frame/') and self.command=='GET':
    from project_cut import still
    key,uid,f=self.path.split('/')[3:]
    data=still(key,uid,int(f))
    self.send_response(200);self.send_header('Content-Type','image/jpeg');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
   if self.path=='/dir/automatic' and self.command=='POST':
    from automate import launch
    return self.respond(launch(json.loads(body)))
   if self.path=='/dir/produce' and self.command=='POST':
    from production import produce
    with lock:return self.respond(produce(json.loads(body)))
   if self.path=='/dir/task' and self.command=='POST':
    from director_tasks import handle
    with lock:return self.respond(handle(json.loads(body)))
   if self.path=='/dir/usage' and self.command=='POST':
    from agent_link import install
    from studio_flow import local_worker
    import re
    data=json.loads(body);key=data.get('key') or 'home'
    require(re.fullmatch('[a-f0-9]{32}|home',key),'无效项目范围')
    from desk_runtime import usage
    if data.get('action'):
     action=data['action']
     require(isinstance(action,dict) and action.get('op') in ('pause','resume','ack'),
         '无效用量操作')
     local_worker(dict(op='quota',key=key,action=action))
    return self.respond(usage(root,key,install()=='codex'))
   if self.path=='/dir/agent' and self.command=='POST':
    from agent_link import link
    import re
    data=json.loads(body);key=data.get('key','')
    if key and (not re.fullmatch('[a-f0-9]{32}',key) or not next((root/'.stories').glob('*'+key+'/project.json'),None)):return self.respond(dict(status='项目已切换',online=False,agent='Agent'),409)
    info=link.status(key,data.get('force') is True)
    return self.respond(info)
   if self.path=='/dir/auto' and self.command=='POST':
    return self.respond(dict(error='旧版直写入口已停用，请在工作台内选片'),409)
   if self.path=='/dir/bind' and self.command=='POST':
    with lock:return self.respond(seek(0,bind=True))
   if self.path=='/dir/back' and self.command=='POST':
    with lock:return self.respond(seek(0,True))
   if self.path=='/dir/summary':
    if not (DB/'active.json').is_file():return self.respond(dict(revision=0,scenes=[],decisions={}))
    s=read(project(read(DB/'active.json')))
    return self.respond(dict(revision=s.get('revision',0),scenes=list(dict.fromkeys(v.get('scene','实拍') for v in s['shots'])),decisions={v['id']:dict(reason=v.get('visionReason','待复核')) for v in s['shots']}))
   if self.path=='/dir/seek' and self.command=='POST':
    with lock:return self.respond(seek(int(json.loads(body)['i'])))
   if self.path=='/dir/state' and self.command=='GET':
    s=read(project(read(DB/'active.json')))
    return self.respond(s)
   if self.path=='/dir/voice':
    b=(root/'wip/decisions/narration.wav').read_bytes()
    self.send_response(200);self.send_header('Content-Type','audio/wav');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b);return
   if self.path.startswith('/api/'):
    from desk_runtime import guard_legacy_speech
    guard_legacy_speech(self.command, self.path)
    conn=http.client.HTTPConnection('127.0.0.1',ui_port-1,timeout=120)
    conn.request(self.command,self.path,body,{'Content-Type':self.headers.get('Content-Type','application/json')})
    res=conn.getresponse();data=res.read();self.send_response(res.status)
    self.send_header('Content-Type',res.getheader('Content-Type','application/json'));self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);conn.close();return
   if self.command=='GET':return super().do_GET()
   return self.send_error(404)
  except Exception as e:return self.respond(dict(error=str(e)),409)
 do_GET=do_POST=do_PATCH=do_PUT=do_DELETE=route
ThreadingHTTPServer(('127.0.0.1',ui_port),H).serve_forever()







