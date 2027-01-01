"""Append an independent, explicitly confirmed timeline using previously registered media only."""
import time,uuid,copy,hashlib,json
from pathlib import Path

def append_checked(p,plan,reviewed,expected,*,confirmed=False):
 import timeline_sync as ts,writer,project_cut,integrated
 from auto6 import read,save,version
 from core import stamp
 if not confirmed:raise ValueError('需要确认已核对的修改范围')
 import studio22
 if 'jy' not in studio22.hosts():raise ValueError('未启用剪映')
 old=ts.state(p)
 path=ts.project_path(old)
 ts.unlocked(path)
 idx=read(path/ts.INDEX);layout=read(path/ts.LAYOUT)
 if not any(t['id']==old['timeline'] and not t.get('is_marked_delete') for t in idx['timelines']):raise ValueError('原时间线不可用')
 if old['projectId']!=idx['id'] or layout['activeTimeline']!=old['timeline']:raise ValueError('当前时间线已改变')
 if version(plan)!=expected or version(project_cut.load(plan['slateProject'])[1])!=expected:raise ValueError('本地版本已改变')
 snap=p.parent/'sync-history'/old['generation']
 base=read(snap/'studio.json')
 if version(base)!=old['rev']:raise ValueError('同步基线无效')
 allowed={Path(m['path']).resolve() for k in ['videos','audios'] for m in read(snap/ts.CONTENT)['materials'][k]}
 for a in reviewed['assets']:
  if Path(a['path']).resolve() in allowed and stamp(a['path'])!=a['stamp']:raise ValueError('素材已变化')
 integrated.validate(reviewed)
 token=uuid.uuid4().hex
 target=p.parent/'sync-history'/token
 target.mkdir()
 folder=writer.write(reviewed,target/'stage')
 doc=read(folder/ts.CONTENT)
 if any(Path(m['path']).resolve() not in allowed for k in ['videos','audios'] for m in doc['materials'][k]):raise ValueError('新增素材请先登记')
 before={k:version(x) for k,x in [(ts.INDEX,idx),(ts.LAYOUT,layout)]}
 protected=[ts.CONTENT,ts.nested(old['timeline']),ts.META,ts.STORE]
 def hashes():return {str(k):hashlib.sha256((path/k).read_bytes()).hexdigest() for k in protected}
 digest=hashes()
 for k in protected:
  dst=target/'native'/k;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes((path/k).read_bytes())
 uid=str(uuid.uuid4()).upper();name='时间线%02d · 复核版'%(1+len(idx['timelines']))
 now=time.time_ns()//1000
 dock=next(x for x in layout['dockItems'] if old['timeline'] in x['timelineIds'])
 dock['timelineIds'].append(uid);dock['timelineNames'].append(name)
 layout['activeTimeline']=uid
 idx['update_time']=now
 idx['timelines'].append(dict(id=uid,name=name,create_time=now,update_time=now,is_marked_delete=False))
 doc.update(id=uid,name=name)
 save(target/'studio.json',reviewed);save(target/ts.CONTENT,doc)
 save(target/'protected.json',digest)
 if hashes()!=digest or version(project_cut.load(plan['slateProject'])[1])!=expected:raise ValueError('项目发生变化')
 ts.apply_files(path,{ts.nested(uid):doc,ts.INDEX:idx,ts.LAYOUT:layout},before,target/'before')
 if hashes()!=digest:raise ValueError('旧时间线有外部写入，请核对')
 info=dict(old,timeline=uid,generation=token,title=name,count=len(idx['timelines']),rev=version(reviewed),hash=version(doc),reviewedBranch=True)
 save(target/'receipt.json',info)
 integrated.checkpoint(p,plan,'nativeReviewBranch')
 save(p,reviewed);save(ts.manifest(p),info)
 return info
