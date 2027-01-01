"""Serve only the reviewed local export that belongs to this project."""
import re, subprocess, threading, tempfile
from pathlib import Path
def local_preview(key,rev):
 from auto6 import read, root
 if not re.fullmatch('[a-f0-9]{32}',key) or not re.fullmatch('[a-f0-9]{20}',rev):return None
 new=root/'wip'/'reviews'/key/rev/'review.mp4'
 if new.is_file():return new
 base=root/'wip'/'automatic'/key
 receipt=base/'job.json'
 if not receipt.is_file():return None
 try:
  job=read(receipt)
  if job.get('project')!=key or job.get('rev')!=rev or job.get('renderer')!='local':return None
  name=job['delivery']['name']
  if not name or Path(name).name!=name:return None
  path=(base/(name+'.mp4')).resolve()
  if path.parent==base.resolve() and path.is_file():return path
 except (OSError,ValueError,KeyError,TypeError):return None
 return None

_browser_lock=threading.Lock()

def browser_preview(path, rev):
 """Only the derived review movie may be converted for a browser without AVC."""
 from preview8 import ff
 dest=path.with_name('review-'+rev+'.webm')
 with _browser_lock:
  if dest.is_file() and dest.stat().st_mtime_ns>=path.stat().st_mtime_ns:return dest
  with tempfile.TemporaryDirectory(dir=path.parent) as d:
   out=Path(d)/'browser.webm'
   subprocess.run([str(ff),'-nostdin','-loglevel','error','-threads','2','-i',str(path),
    '-vf','scale=960:-2','-c:v','libvpx','-deadline','realtime','-cpu-used','6','-threads','4',
    '-b:v','1800k','-g','30','-c:a','libopus','-b:a','128k',str(out)],check=True,
    capture_output=True,timeout=600,creationflags=subprocess.CREATE_NO_WINDOW)
   out.replace(dest)
  return dest

def serve(h,key):
 match=re.fullmatch('([a-f0-9]{32})-([a-f0-9]{20})[.](mp4|webm)',key)
 if match:
  from project_cut import load,version
  project,rev,ext=match.groups()
  path=local_preview(project,rev)
  if not path or version(load(project)[1])!=rev:return h.send_error(404)
  if ext=='webm':return stream(h,browser_preview(path,rev),True)
  return stream(h,path,False)
 from project_cut import load
 webm=key.endswith('.webm')
 key=key.removesuffix('.webm')
 _,s=load(key)
 info=s['nativeReview']
 name=info['after']
 if Path(name).name!=name or not name.endswith('.mp4') or not name.startswith(info['draft']):raise ValueError('未登记导出文件')
 base=Path(__file__).resolve().parent/'wip'/'exports'
 file=(base/name).resolve()
 if file.parent!=base.resolve() or not file.is_file():return h.send_error(404)
 if webm:
  preview=Path(__file__).resolve().parent/'wip'/(key+'.webm')
  if not preview.is_file() or preview.stat().st_mtime<file.stat().st_mtime:return h.send_error(404)
  file=preview
 return stream(h,file,webm)

def stream(h,file,webm):
 size=file.stat().st_size
 r=h.headers.get('Range')
 a,b=0,size-1
 if r:
  m=re.fullmatch(r'bytes=(\d+)-(\d*)',r)
  if not m:return h.send_error(416)
  a=int(m[1]);b=min(int(m[2] or b),b)
  if a>b:return h.send_error(416)
 h.send_response(206 if r else 200)
 h.send_header('Accept-Ranges','bytes')
 h.send_header('Content-Type','video/webm' if webm else 'video/mp4')
 h.send_header('Cross-Origin-Resource-Policy','same-origin')
 h.send_header('Content-Length',str(b-a+1))
 if r:h.send_header('Content-Range',f'bytes {a}-{b}/{size}')
 h.end_headers()
 try:
  with file.open('rb') as f:
   f.seek(a)
   while a<=b:
    buf=f.read(min(262144,b-a+1))
    if not buf:break
    h.wfile.write(buf);a+=len(buf)
 except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass

