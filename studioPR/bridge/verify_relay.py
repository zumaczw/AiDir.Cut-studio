"""No desktop launch, model or real sequence edits."""
import tempfile,json,shutil,time,urllib.parse,os,wave
from unittest.mock import patch
from pathlib import Path
from PIL import Image
import review,contexts,mcp,direct,studio,relay
from workflow import Flow
def reject(fn):
 try:fn()
 except ValueError as e:print('Blocked',str(e)[:38]);return
 raise AssertionError
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp);root=d/'tmp'/'work';root.mkdir(parents=True)
 h=['25',str(d/'test.prproj'),'当前序列','0','320x180','tmp','3','3','10160640000','TIMELINE2','free','free']
 mcp.active=lambda:[h[1],h[5],h[8],h[2]];direct.root=lambda:root
 store=[];writes=[]
 def invoke(op,sequence_key=''):
  if op=='timeline-write':
   cmds=(root/'jobs'/(sequence_key+'.tsv')).read_text(encoding='utf8').splitlines()
   assert len(cmds)==5
   t,a,b,p=cmds[4].split('\t')
   assert a=='0' and b=='50'
   store[:]=[r for r in store if r[0]!=t]
   store.append([t,'0','2',Path(p).name,'0','online',p,str(len(writes))])
   writes.append(t)
  return '\n'.join('\t'.join(r) for r in [h]+store)
 direct.invoke=invoke
 w=contexts.resolve(Flow(root,dict(review=tmp)),contexts.info()['scope']);w.tools=review.baseflow.tools
 studio.index_dir=lambda w:d
 direct.current(w,True)
 def run(op,**kw):return relay.execute(w,dict(op=op,version=w.ledger()['version'],index=0,shot='S01',rev=studio.read(w)['rev'],**kw))
 def place(out,k,op,track='A2'):return run(op,key=k,snapshot=out['v1Token'],target=out['trackToken'],lane=track)
 def open_task(kind):
  with patch.object(relay,'installed',return_value=True),patch.object(os,'startfile') as launch:
   response=run('open',kind=kind,brief='单镜测试')
   uri=urllib.parse.urlparse(launch.call_args.args[0]);q=urllib.parse.parse_qs(uri.query)
   base=relay.workspace(w)
   if kind=='image':
    assert uri.scheme=='codex' and uri.netloc=='new' and Path(q['path'][0])==base
    (base/'thread.txt').write_text('11111111-1111-1111-1111-111111111111')
   else:assert uri.netloc=='threads' and uri.path=='/11111111-1111-1111-1111-111111111111'
   job=list(studio.read(w)['relayJobs'])[-1]
   assert str(relay.task_dir(w,job)) in response['taskPrompt']
   return relay.task_dir(w,job)/'output'
 with patch.object(relay,'installed',return_value=False):reject(lambda:run('open',kind='image'))
 image=open_task('image');audio=open_task('audio');video=open_task('video')
 pic=image/'橙色.png'
 Image.new('RGB',(300,200),'orange').save(pic)
 os.utime(pic,(time.time()-4,)*2)
 x=run('sync');k=x['shots'][0]['options'][0]
 assert not writes and not x['shots'][0].get('pick')
 Image.new('RGB',(300,200),'blue').save(pic);os.utime(pic,(time.time()-8,)*2)
 studio.encode(w,'-loop',1,'-i',pic,'-t',.4,'-pix_fmt','yuv420p',video/'v.mp4')
 with wave.open(str(audio/'tone.wav'),'wb') as f:f.setparams((1,2,48000,0,'NONE','NONE'));f.writeframes(bytes(96000))
 for f in [audio/'tone.wav',video/'v.mp4']:os.utime(f,(time.time()-4,)*2)
 x=run('sync');q=x['shots'][0]
 assert not writes and len(q['options'])==3 and len(q['audioOptions'])==1
 assert run('sync')['unchanged']
 k2=next(key for key,u in x['library'].items() if u['relayKind']=='image' and u['relayVersion']==2)
 vid=next(key for key,u in x['library'].items() if u['relayKind']=='video')
 aud=q['audioOptions'][0]
 import shot_design
 repairBrief={'requirements':'可灵故事板，修复包装','kind':'image'}
 shot_design.enrich(w,studio.read(w),0,dict(repair=k,refs=[str(pic)]),image,repairBrief)
 assert repairBrief['repair']['source'] and repairBrief['panels'] and repairBrief['fusion'] and '首尾帧' in repairBrief['creativePrompt']
 print('PASS repair, storyboard and reference mix')
 y=place(x,k,'adopt');reject(lambda:place(x,k2,'replace'))
 z=place(y,vid,'adopt');z=place(z,k2,'replace')
 z=place(z,aud,'adopt');z=place(z,aud,'adopt')
 z=place(z,aud,'replace')
 assert writes==['V2','V3','V1','A2','A3','A2'],writes
 reject(lambda:place(z,aud,'replace','A1'))
 h[5]='other';reject(lambda:run('sync'))
 h[5]='tmp'
 import sound
 with patch.object(relay,'installed',return_value=True),patch.object(os,'startfile') as launch:
  for purpose in ('music','fx'):
   response=run('audioOpen',purpose=purpose,duration=1,brief='测试'+purpose)
   assert launch.call_args.args[0].startswith('codex://threads/')
   job=list(studio.read(w)['relayJobs'])[-1]
   folder=relay.task_dir(w,job)
   assert json.loads((folder/'task.json').read_text('utf8'))['requirements']=='测试'+purpose
   fp=folder/'output'/(purpose+'.wav')
   studio.encode(w,'-f','lavfi','-i','sine=duration=1:sample_rate=48000',fp)
   os.utime(fp,(time.time()-4,)*2)
   result=run('sync')
   assert not result.get('unchanged'),result.get('message')
   assert sound.get(w)[1]['items'][-1]['kind']==purpose
   assert run('sync')['unchanged']
 print('PASS one thread for all types, music and fx returned once')
 print('PASS: link, versions, image/video/audio, V1/V2/A2, no automatic writes or wrong sequence')
