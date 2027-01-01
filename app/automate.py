"""Run a local production from a Codex-authored brief. No Jianying agent or remote calls."""
from handoff import call,origin,review
from pathlib import Path
from preview8 import render,ff
import json,sys,urllib.request,subprocess,uuid
import numpy as np,threading
job_lock=threading.Lock()
base=Path(__file__).resolve().parent

def produce_local(packet):
 req=urllib.request.Request(origin+'/dir/produce',json.dumps(packet).encode(),headers={'Content-Type':'application/json','Origin':origin})
 with urllib.request.urlopen(req,timeout=1200) as res:return json.load(res)

def save(file,data):
 tmp=file.with_suffix('.tmp')
 tmp.write_text(json.dumps(data,indent=2,ensure_ascii=False),'utf8')
 tmp.replace(file)
def audit_video(file,count):
 data=subprocess.check_output([str(ff),'-v','error','-threads','3','-i',str(file),'-an','-vf','scale=160:90','-fps_mode','passthrough','-pix_fmt','gray','-f','rawvideo','-'])
 frames=np.frombuffer(data,np.uint8).reshape(-1,90,160)
 if len(frames)!=count or min(frames.std((1,2)))<3:raise ValueError('长度或黑帧检查失败')
 return frames

def main(packet,fix):
 packet.update(independent=True,review=True)
 entry=produce_local(packet)
 key=entry['project']
 work=base/'wip'/'automatic'/key
 work.mkdir(parents=True,exist_ok=True)
 log=work/'job.json'
 state=json.loads(log.read_text('utf8')) if log.exists() else dict(project=key,first=entry['name'],target=fix)
 if state['target']!=fix:raise ValueError('已有任务的返修目标不同')
 current=call('read',key=key)
 def make(snapshot):
  from desk_media import preview
  from screened import local_preview
  preview(key,snapshot['rev'])
  return audit_video(local_preview(key,snapshot['rev']),entry['frames'])
 if current['rev']!=state.get('rev',current['rev']):raise ValueError('工作台计划已更新，停止自动覆盖')
 if not log.exists():
  if current['rev']!=entry['rev'] or current['delivery'] or current['plan'].get('nativeReview'):raise ValueError('只接管新建未修改的计划')
  state.update(rev=current['rev'],review=review(current['plan']))
  save(log,state)
 if 'firstMovie' not in state:
  first=make(current)
  from screened import local_preview
  state['firstMovie']=str(local_preview(key,current['rev']))
  save(log,state)
 else:first=audit_video(Path(state['firstMovie']),entry['frames'])
 if fix and not state.get('repaired'):
  chosen=next(x for x in state['review'] if x['id']==fix)
  alt=chosen.get('alternative')
  if not alt or not chosen.get('flags'):raise ValueError('无匹配的复核问题或可用替换')
  current=call('adopt',key=key,rev=state['rev'],id=fix,uid=alt['assetId'])
  state.update(rev=current['rev'],repaired=alt);save(log,state)
 final=make(current)
 changed=np.flatnonzero(np.abs(first.astype(float)-final).mean((1,2))>10)
 if fix:
  shots=current['plan']['shots']
  index=next(i for i,v in enumerate(shots) if v['id']==fix)
  start=sum(round(v['duration']*30) for v in shots[:index])
  end=start+round(shots[index]['duration']*30)
  if not len(changed) or changed.min()<start or changed.max()>=end:raise ValueError('审片差异超出目标镜头')
 state.update(frames=len(final),changed=changed.tolist(),renderer='local',status='本地成片已核验')
 save(log,state)
 return dict(entry,automatic=True,changed=len(changed),rev=current['rev'])

def launch(packet):
 with job_lock:
  packet.pop('automatic',None)
  return main(packet,(packet.pop('repairShot',None) or '').strip() or None)
if __name__=='__main__':
 packet=json.loads(Path(sys.argv[1]).read_text('utf-8-sig'))
 print(launch(packet))

