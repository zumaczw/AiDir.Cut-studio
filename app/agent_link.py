import re,os,sys,shutil,json,subprocess,threading,queue,time,atexit
from pathlib import Path
ROOT=Path(__file__).resolve().parent
HOME=ROOT/'wip'/'agent'
HOME.mkdir(exist_ok=True,parents=True)
CONFIG=HOME/'installer.json'
def bind_installer(name=None):
 if CONFIG.exists():return install()
 return install(name)
def install(name=None):
 if CONFIG.exists() and not name:return json.loads(CONFIG.read_text())['agent']
 name=name or os.getenv('AICUT_INSTALLER') or next((a for k,a in [('CLAUDECODE','claude'),('CODEX_THREAD_ID','codex'),('GEMINI_CLI','gemini')] if os.getenv(k)),None)
 if not name or not re.fullmatch('[a-z][a-z0-9_-]{0,35}',name):raise ValueError('请在安装时指定发起 Agent')
 tmp=CONFIG.with_name('installer.'+str(os.getpid())+'.tmp')
 tmp.write_text(json.dumps(dict(agent=name)),encoding='utf8')
 tmp.replace(CONFIG)
 return name
def resolve(name):
 if name=='codex' and os.name=='nt':
  p=subprocess.run(['powershell.exe','-NoProfile','-Command',"""$a=Get-AppxPackage OpenAI.Codex|Sort-Object Version -Descending|Select-Object -First 1;if($a){Join-Path $a.InstallLocation 'app/resources/codex.exe'}"""],capture_output=True,timeout=7)
  f=Path(p.stdout.decode('utf8','replace').strip())
  if f.is_file():return f
 path=shutil.which(name)
 if path:return Path(path)
 raise FileNotFoundError(name)
class Link:
 def __init__(self):
  self.guard=threading.Lock();self.p=None;self.seq=0;self.sessions={};self.epoch=0;self.identity=None;self.checked=0
 def close(self):
  p=self.p;self.p=None;self.sessions.clear()
  if p:
   try:p.stdin.close();p.wait(timeout=2)
   except Exception:
    if p.poll() is None:p.terminate()
 def send(self,data):
  self.p.stdin.write((json.dumps({'jsonrpc':'2.0',**data})+'\n').encode());self.p.stdin.flush()
 def prompt(self,key,parts):
  info=self.status(key)
  if not info['online']:raise ValueError(info['status'])
  with self.guard:
   if self.provider=='codex' or self.provider!=install():raise ValueError('安装方已变化，请重新连接')
   accepted=[]
   def capture(event):
    update=event.get('update',{})
    if event.get('sessionId')==self.sessions[key] and update.get('sessionUpdate')=='agent_message_chunk' and update.get('content',{}).get('type')=='text':
     accepted.append(update['content']['text'])
   try:
    self.rpc('session/prompt',dict(sessionId=self.sessions[key],prompt=parts),capture,300)
    return ''.join(accepted)
   except Exception:
    self.close()
    raise ValueError('Agent 未完成本次请求，已停止，不自动重放。')
 def rpc(self,method,params,callback=None,timeout=12):
  self.seq+=1
  self.send(dict(id=self.seq,method=method,params=params))
  deadline=time.monotonic()+timeout
  while time.monotonic()<deadline:
   msg=self.q.get(timeout=max(.01,deadline-time.monotonic()))
   if msg is None:raise ConnectionError()
   if 'method' in msg:
    if callback and msg['method']=='session/update':callback(msg.get('params',{}))
    if 'id' in msg:self.send(dict(id=msg['id'],error=dict(code=-32601,message='Interactive action disabled')))
    continue
   if msg.get('id')==self.seq:
    if 'error' in msg:raise RuntimeError(method+': '+str(msg['error'].get('code')))
    return msg.get('result') or {}
  raise TimeoutError()
 def connect(self,exe,args,acp):
  self.close()
  self.p=subprocess.Popen([str(exe),*args],cwd=HOME,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  self.q=queue.Queue()
  def reader(p,q):
   try:
    for line in p.stdout:
     try:q.put(json.loads(line))
     except ValueError:pass
   finally:q.put(None)
  threading.Thread(target=reader,args=(self.p,self.q),daemon=True).start()
  if acp:
   response=self.rpc('initialize',dict(protocolVersion=1,clientCapabilities={},clientInfo=dict(name='aicut-studio',version='0.3')))
   if response.get('protocolVersion')!=1:raise RuntimeError('ACP protocol')
   self.epoch+=1
   return
  self.rpc('initialize',dict(clientInfo=dict(name='aicut_dir_studio',title='AiDir.Cut studio',version='0.3.0')))
  self.send(dict(method='initialized',params={}))
  self.epoch+=1
 def status(self,key='',force=False):
  if key and not re.fullmatch('[a-z0-9]{1,48}',key):raise ValueError('invalid scope')
  with self.guard:
   name=install()
   if getattr(self,'provider',None)!=name:self.close();self.provider=name
   acp=name!='codex'
   args=['app-server','--listen','stdio://']
   if acp:
    cfg=HOME/(name+'.acp.json')
    if not cfg.exists():
     self.close()
     return dict(agent=name,status='请为安装方配置 ACP 适配器',online=False)
    options=json.loads(cfg.read_text(encoding='utf-8-sig'))
    adapter=Path(options['exe']);args=options.get('args',[])
    if not adapter.is_absolute() or adapter.suffix.lower()!='.exe' or not isinstance(args,list) or not all(isinstance(a,str) for a in args):raise ValueError('invalid ACP configuration')
   for attempt in range(2):
    try:
     if acp or force or not self.p or self.p.poll()!=None or time.monotonic()-self.checked>45:
      f=adapter if acp else resolve(name);identity=(name,str(f),f.stat().st_mtime_ns,tuple(args))
      if not self.p or self.p.poll()!=None or identity!=self.identity:
       self.connect(f,args,acp);self.identity=identity
      self.checked=time.monotonic()
     if acp:
      if key and key not in self.sessions:
       d=HOME/key;d.mkdir(exist_ok=True)
       self.sessions[key]=self.rpc('session/new',dict(cwd=str(d),mcpServers=[]))['sessionId']
      return dict(agent=name,online=True,status='ACP 项目会话已连接' if key else 'ACP 握手通过',epoch=self.epoch,scope=key[:8])
     acc=self.rpc('account/read',{'refreshToken':False})
     if not acc.get('account') and acc.get('requiresOpenaiAuth',True):
      self.close();return dict(agent=name,status='请登录安装方 Agent',online=False)
     if key and key in self.sessions:
      result=self.rpc('thread/loaded/list',{'limit':100})
      if self.sessions[key] not in result['data']:del self.sessions[key]
     if key and key not in self.sessions:
      d=HOME/key;d.mkdir(exist_ok=True)
      data=self.rpc('thread/start',dict(cwd=str(d),ephemeral=True,approvalPolicy='never',sandbox='read-only'))
      self.sessions[key]=data['thread']['id']
     return dict(agent=name,status='项目会话已连接' if key else '本机已连接',online=True,epoch=self.epoch,scope=key[:8])
    except Exception as e:
     self.close()
     if attempt:return dict(agent=name,status='等待重连 · '+(str(e) if isinstance(e,RuntimeError) else type(e).__name__),online=False)
link=Link()
atexit.register(link.close)
if __name__=='__main__':
 if '--first-install' in sys.argv:
  print(bind_installer(sys.argv[2] if len(sys.argv)>2 else None))
 else:
  print(install(sys.argv[1] if len(sys.argv)>1 else None))
  print(link.status('test1'))
