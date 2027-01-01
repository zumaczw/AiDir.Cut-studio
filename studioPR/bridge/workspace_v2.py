"""Sequence-local metadata. Media stay at their original paths. No model or media scan."""
import functools,json,sqlite3,threading,uuid,time,os,contextlib,hashlib
from pathlib import Path
from workflow import check
_writer=threading.RLock()
_guard=threading.Lock()
_locks={}
def lane(w,role='mutation'):
 key=(str(w.d),role)
 with _guard:return _locks.setdefault(key,threading.RLock())

def premiere_write(fn):
 # direct.submit already reads the live signature inside this section.
 @functools.wraps(fn)
 def submit(w,h,before,body,*args,**kwargs):
  with _writer:
   if not getattr(w,'d',None):return fn(w,h,before,body,*args,**kwargs)
   token=uuid.uuid4().hex
   op=str(body[0]).split('\t')[0]
   receipt(w,token,op,'submitting')
   try:result=fn(w,h,before,body,*args,**kwargs)
   except Exception:
    receipt(w,token,op,'check_timeline' if attempted.get() else 'not_sent')
    raise
   receipt(w,token,op,'readback')
   return result
 return submit
@contextlib.contextmanager
def db(w):
 d=Path(w.d)/'studio';d.mkdir(exist_ok=True,parents=True)
 con=sqlite3.connect(d/'workspace-v2.sqlite',timeout=4)
 try:
  with con:
   if con.execute('PRAGMA user_version').fetchone()[0]==0:
    con.executescript("""
     CREATE TABLE IF NOT EXISTS current_state(id INTEGER PRIMARY KEY, rev INTEGER, body TEXT);
     CREATE TABLE IF NOT EXISTS scripts(epoch TEXT PRIMARY KEY, archived INTEGER, name TEXT, shots INTEGER, jobs INTEGER, candidates INTEGER, body TEXT);
     CREATE TABLE IF NOT EXISTS receipts(token TEXT PRIMARY KEY, op TEXT, state TEXT, at INTEGER);
     CREATE TABLE IF NOT EXISTS refs(epoch TEXT,path TEXT,PRIMARY KEY(epoch,path));
     PRAGMA user_version=2;""")
   yield con
 finally:con.close()
def receipt(w,token,op,state):
 with db(w) as c:
  c.execute('INSERT OR REPLACE INTO receipts VALUES(?,?,?,?)',(token,op,state,int(time.time())))

from contextvars import ContextVar
from copy import deepcopy
attempted=ContextVar('premiere_attempted',default=False)
def mark_attempt():attempted.set(True)
def legacy_epoch(w):
 return 'legacy-'+hashlib.sha256(str(w.d).encode()).hexdigest()[:18]
def available(w):
 base=Path(w.d)/'studio'
 return (base/'current.json').is_file() or ((base/'workspace-v2.sqlite').exists() and current(w) is not None)
def current(w):
 base=Path(w.d)/'studio'
 if (base/'workspace-v2.sqlite').exists():
  with db(w) as c:
   row=c.execute('SELECT body FROM current_state WHERE id=1').fetchone()
   if row:return json.loads(row[0])
 f=base/'current.json'
 if f.is_file():
  item=json.loads(f.read_text('utf-8-sig'))
  item.setdefault('cutEpoch',legacy_epoch(w))
  return item
def paths(s):
 if isinstance(s,dict):
  for v in s.values():yield from paths(v)
 elif isinstance(s,list):
  for v in s:yield from paths(v)
 elif isinstance(s,str) and len(s)<4096 and Path(s).is_absolute():yield os.path.normcase(s)
def archive(c,w,s):
 epoch=s.get('cutEpoch') or legacy_epoch(w)
 jobs={k:v for k,v in s.get('relayJobs',{}).items() if not v.get('archivedFrom')}
 body=dict(s,relayJobs=jobs)
 body['library']={k:v for k,v in s.get('library',{}).items() if not v.get('archivedFrom')}
 n=sum(1 for v in body['library'].values() if v.get('relayKind'))
 c.execute('INSERT OR IGNORE INTO scripts VALUES(?,?,?,?,?,?,?)',(epoch,int(time.time()),s.get('name','旧脚本'),len(s['shots']),len(jobs),n,json.dumps(body,ensure_ascii=False)))
 c.executemany('INSERT OR IGNORE INTO refs VALUES(?,?)',((epoch,v) for v in set(paths(body))))
def commit(w,s,previous):
 # Serialize the short database+compatibility export. No model, video or timeline work here.
 with lane(w,'commit'):
  old=current(w)
  if old is not None:check(old['rev']==previous,'工程已更新，保留最新数据，请刷新后重试')
  if old and old.get('cutEpoch'):s.setdefault('cutEpoch',old['cutEpoch'])
  payload=json.dumps(s,ensure_ascii=False,separators=(',',':'))
  folder=Path(w.d)/'studio';folder.mkdir(parents=True,exist_ok=True)
  tmp=folder/(uuid.uuid4().hex+'.json.tmp')
  tmp.write_text(payload,'utf8')
  try:
   with db(w) as c:
    c.execute('BEGIN IMMEDIATE')
    version=c.execute('SELECT rev FROM current_state WHERE id=1').fetchone()
    check(not version or version[0]==previous,'工程已变更，未覆盖新数据')
    if old and old.get('cutEpoch')!=s.get('cutEpoch') and (old.get('shots') or old.get('relayJobs')):archive(c,w,old)
    c.execute('INSERT OR REPLACE INTO current_state VALUES(1,?,?)',(s['rev'],payload))
   try:tmp.replace(folder/'current.json')
   except OSError:
    # DB is authoritative, do not make the user repeat a successful write.
    s['exportNotice']='兼容快照文件被占用，工程已在本地数据库保存'
  finally:tmp.unlink(missing_ok=True)
def history(w,epoch=None):
 if not (Path(w.d)/'studio'/'workspace-v2.sqlite').exists():
  check(epoch is None,'没有历史脚本')
  return []
 with db(w) as c:
  if epoch is None:
   return [dict(zip(('epoch','name','shots','jobs','candidates','archived'),r)) for r in c.execute('SELECT epoch,name,shots,jobs,candidates,archived FROM scripts ORDER BY archived DESC,rowid DESC')]
  check(isinstance(epoch,str),'版本无效')
  row=c.execute('SELECT body FROM scripts WHERE epoch=?',(epoch,)).fetchone()
  check(row,'未找到此脚本版本')
  state=json.loads(row[0])
  return dict(name=state.get('name','旧脚本'),jobs=len(state.get('relayJobs',{})),shots=[{k:v.get(k,'') for k in ('id','desc','voice','line')} for v in state['shots']])
def rotate(w,s):
 old=s.get('cutEpoch') or legacy_epoch(w)
 name=str(s.get('name') or '旧脚本')
 archived={}
 for key,j in s.get('relayJobs',{}).items():
  archived[key]=dict(j,index=-1,archivedFrom=j.get('archivedFrom') or name,epoch=j.get('epoch') or old)
 pool={k:dict(u,archivedFrom=u.get('archivedFrom') or name) for k,u in s.get('library',{}).items() if u.get('relayKind') and u.get('path') and Path(u['path']).is_file()}
 rev=s['rev'];s.clear()
 s.update(rev=rev,cutEpoch=uuid.uuid4().hex,library=pool,unassigned=list(pool),relayJobs=archived,style='',shots=[])
def protected(w):
 result=set()
 folder=Path(w.d)/'studio'
 bases={folder}
 if getattr(w,'tools',None):
  parent=w.tools.parent/'.director-projects'
  if parent.is_dir():bases.update(p.parent for p in parent.glob('*/work/studio/workspace-v2.sqlite'))
 for base in bases:
  f=base/'workspace-v2.sqlite'
  if not f.exists():continue
  with contextlib.closing(sqlite3.connect(f.resolve().as_uri()+'?mode=ro',uri=True)) as c:
   result.update(r[0] for r in c.execute('SELECT path FROM refs'))
   if base!=folder:
    for row in c.execute('SELECT body FROM current_state'):result.update(paths(json.loads(row[0])))
 return result

def primary_signature(h,rows):
 # Appending an independent upper track is not a change to the primary cut.
 state=[[h[i] for i in (1,4,5,8,9,10,11) if i<len(h)],[r for r in rows if r[0] in ('V1','A1')]]
 return hashlib.sha256(json.dumps(state,ensure_ascii=False).encode('utf8')).hexdigest()

# One mutation channel per sequence. Progress polls, cancellation and history never
# queue behind the work they control. The writer above also covers non-HTTP callers.
_inflight={}
@contextlib.contextmanager
def operation(w,path,op=None):
 if (path,op) in (('/creative','directorGet'),('/creative','directorHistory'),('/creative','directorStop'),('/studio','historyScript')):
  yield
  return
 key=str(w.d);token=uuid.uuid4().hex
 resource='edit'
 if path=='/motion' and op in ('render','preview'):resource='render'
 if path=='/editable' and op not in ('apply','eventRetry','update'):resource='code'
 if path=='/reference-cut':resource='reference'
 if path=='/file-graph':resource='research'
 if path=='/creative' and op in ('directorProposal','prompt'):resource='plan'
 if path=='/studio' and op=='get':resource='view'
 record=dict(scope=key,path=path,op=op or '',since=time.time(),state='queued')
 with _guard:
  active=[a for a in _inflight.values() if a['scope']==key]
  if path=='/finish' or any(a['path']=='/finish' for a in active):
   check(not active,'当前序列仍有任务，请待任务结束再执行终稿清理')
  _inflight[token]=record
 try:
  with lane(w,resource):
   record['state']='running'
   if getattr(w,'target',None):
    import contexts
    contexts.verify(w)
   yield
 finally:
  with _guard:_inflight.pop(token,None)
def pending(w):
 with _guard:return [dict(path=r['path'],op=r['op'],state=r['state'],elapsed=int(time.time()-r['since'])) for r in _inflight.values() if r['scope']==str(w.d)]

def check_idle(w):
 import director_flow as df
 check(not any(str(Path(p).parent)==str(df.folder(w)) for p in list(df.running)),'导演任务仍在运行，请完成或中止后再清理')
 s=current(w) or {}
 if s.get('directorDraft'):
  d=df.taskdir(w,s['directorDraft'])
  if (d/'polish.json').is_file():
   info=df.load(d,'polish')
   check(info.get('state') not in ('working','claimed') or time.time()-(d/'polish.json').stat().st_mtime>900,'附加轨仍在处理中，请稍后再清理')
