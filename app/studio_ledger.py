"""Durable receipts. No automatic replay of paid work."""
import json,sqlite3,time
from contextlib import contextmanager,closing

@contextmanager
def connection(root):
    folder=root/'wip'/'receipts'
    folder.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(folder/'jobs.sqlite',timeout=12)) as db,db:
        db.execute('CREATE TABLE IF NOT EXISTS jobs(scope TEXT, token TEXT, project TEXT, operation TEXT, digest BLOB, started REAL, response TEXT, PRIMARY KEY(scope,token))')
        yield db

def begin(root,scope,token,b,digest):
    with connection(root) as db:
        db.execute("DELETE FROM jobs WHERE started<?",(time.time()-30*86400,))
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='cut_receipts'").fetchone():
            db.execute("DELETE FROM cut_receipts WHERE token NOT IN (SELECT token FROM jobs WHERE scope='flow')")
        db.execute('INSERT INTO jobs VALUES(?,?,?,?,?,?,?)',(scope,token,b.get('key','home'),b.get('op','author'),digest,time.time(),'{}'))

def finish(job):
    if 'receipt' not in job:return
    root,scope,token=job['receipt']
    with connection(root) as db:
        db.execute('UPDATE jobs SET response=? WHERE scope=? AND token=?',(json.dumps(dict(job['response'],elapsed=int(job['end']-job['start']))),scope,token))

def track_cut(root,token,journal):
    with connection(root) as db:
        db.execute('CREATE TABLE IF NOT EXISTS cut_receipts(token TEXT PRIMARY KEY, journal TEXT)')
        db.execute('INSERT OR REPLACE INTO cut_receipts VALUES(?,?)',(token,journal.name))

def recover_cut(root,token):
    with connection(root) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='cut_receipts'").fetchone():return
        row=db.execute('SELECT journal FROM cut_receipts WHERE token=?',(token,)).fetchone()
        if not row:return
        folder=root/'wip'/'decisions'
        path=folder/row[0]
        if path.parent!=folder or not path.is_file():return
        try:
            result=json.loads(path.read_text('utf8'))['result']
            cut=root/'.stories'/'.aicut'/result['project']/'cut.json'
            if str(cut)!=result['path'] or not cut.is_file():return
            payload=dict(phase='ready',result=result,recovered=True)
            db.execute("UPDATE jobs SET response=? WHERE scope='flow' AND token=? AND response='{}'",(json.dumps(payload),token))
            return payload
        except (OSError,ValueError,KeyError,TypeError):return

def lookup(root,scope,token,digest=None):
    with connection(root) as db:
        row=db.execute('SELECT digest,response FROM jobs WHERE scope=? AND token=?',(scope,token)).fetchone()
    if not row:return None
    if digest is not None and row[0]!=digest:raise ValueError('编号已用于其他任务')
    return json.loads(row[1]) or (scope=="flow" and recover_cut(root,token)) or dict(phase='failed',interrupted=True,error='服务重启，提交结果未确认。请核对回传任务，未重新扣费提交。')

def records(root,key):
    with connection(root) as db:
        rows=db.execute('SELECT scope,token,operation,started,response FROM jobs WHERE project=? ORDER BY started DESC LIMIT 50',(key,)).fetchall()
    import plan_jobs
    output=[]
    for scope,token,op,started,response in rows:
        live=(plan_jobs.tasks if scope=='flow' else plan_jobs.plans).jobs.get(token)
        status=json.loads(response) or (live['response'] if live and live.get('receipt')==(root,scope,token) else {'phase':'interrupted','error':'请先核对回传结果，未自动重新提交。'})
        output.append(dict(op=op,token=token,start=started,scope=scope,phase=status['phase'],error=status.get('error','')))
    return output
