from pathlib import Path
import ctypes,subprocess,time,sys,os,urllib.request,socket,webbrowser
base=Path(__file__).resolve().parent
os.chdir(base)
old=base.parent/'AI-Cut-Director-Studio'
logs=base/'wip';logs.mkdir(exist_ok=True)
flags=subprocess.CREATE_NO_WINDOW
port_ui=int(os.environ.get('AIDIR_PORT','18842'))
port_api=port_ui-1
def runtime():
 selected=os.getenv('AICUT_PYTHON')
 if selected:
  file=Path(selected)
  if not file.is_absolute() or not file.is_file():raise RuntimeError('AICUT_PYTHON is invalid')
  return str(file)
 env=base/'.venv'/'Scripts'/'python.exe'
 if env.is_file():return str(env)
 f=old/'work/runtime.txt'
 p=Path(f.read_text(encoding='utf-8-sig').strip()) if f.exists() else Path()
 if not p.is_file():
  loc=subprocess.check_output(['powershell.exe','-NoProfile','-Command',"(Get-AppxPackage 'OpenAI.CodexPrimaryRuntime*'|Sort-Object Version -Descending|Select-Object -First 1).InstallLocation"],creationflags=flags,timeout=12).decode().strip()
  p=Path(loc)/'dependencies/python/python.exe'
  if not p.is_file():raise RuntimeError('Set AICUT_PYTHON to a compatible Python runtime')
  f.write_text(str(p),encoding='utf8')
 return str(p)
def ready(port,path):
 try:
  with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f'http://127.0.0.1:{port}'+path,timeout=4) as r:return r.status==200
 except Exception:return False
def ensure(port,path,args,folder):
 if ready(port,path):return
 with socket.socket() as s:
  s.settimeout(.3)
  if s.connect_ex(('127.0.0.1',port))==0:raise RuntimeError(f'port {port} occupied or unhealthy')
 with open(logs/f'service-{port}.err','ab') as err:
  proc=subprocess.Popen(args,cwd=folder,creationflags=flags,stderr=err,stdout=subprocess.DEVNULL,stdin=subprocess.DEVNULL)
 (logs/f'service-{port}.pid').write_text(str(proc.pid))
 for _ in range(30):
  time.sleep(.4)
  if ready(port,path):return
  if proc.poll()!=None:break
 raise RuntimeError(f'failed {port}')
def watch():
 sys.path.insert(0,str(base))
 import agent_link
 try:agent_link.bind_installer()
 except ValueError:pass
 k=ctypes.windll.kernel32;k.CreateMutexW.restype=ctypes.c_void_p
 m=k.CreateMutexW(None,True,'Local\\AiDirSupervisor'+str(port_ui))
 if not m or k.GetLastError()==183:return
 (logs/'watch.pid').write_text(str(os.getpid()))
 previous=None
 while True:
  healthy=[]
  for port,path,args,folder in [(port_api,'/api/projects',['-m','server','--port',str(port_api)],base),(port_ui,'/',['dir_host.py'],base)]:
   try:ensure(port,path,[runtime(),'-B',*args],folder);healthy.append(port)
   except Exception as e:
    with open(logs/'start.log','a',encoding='utf8') as f:print(time.ctime(),port,e,file=f)
  if healthy!=previous:
   k.GetTickCount64.restype=ctypes.c_ulonglong
   with open(logs/'recovery.log','a',encoding='utf8') as f:
    print(time.strftime('%Y-%m-%d %H:%M:%S'), 'boot',round(time.time()-k.GetTickCount64()/1000),'watcher',os.getpid(),'ready',healthy,file=f)
   previous=healthy
  time.sleep(20)
if __name__=='__main__':
 if '--watch' in sys.argv:watch()
 else:
  subprocess.Popen([sys.executable,'-B',__file__,'--watch'],creationflags=flags,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  for _ in range(60):
   if ready(port_ui,'/'):
    if '--quiet' not in sys.argv:webbrowser.open(f'http://127.0.0.1:{port_ui}/')
    break
   time.sleep(1)
  else:sys.exit('See wip/start.log')

