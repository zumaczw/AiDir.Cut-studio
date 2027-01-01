"""Use real FFmpeg, a temporary Premiere fixture, and a stubbed decision model."""
from pathlib import Path
from types import SimpleNamespace
import tempfile,json,gzip
from PIL import Image
import addon,astra,contexts,cut_learning as learn,direct,director_gate,edit_recipe as er,finish,studio,sound,shot_media

def blocked(fn):
 try:fn()
 except ValueError:return
 raise AssertionError('expected refusal')

with tempfile.TemporaryDirectory() as temp:
 base=Path(temp).resolve();raw=base/'补充';raw.mkdir()
 proj=base/'私密项目.prproj';proj.write_bytes(gzip.compress(b'<PremiereData><Sequence/><VideoClipTrackItem/></PremiereData>'))
 wd=base/'.director-projects'/'one'/'work';wd.mkdir(parents=True)
 state=dict(stage=9,state='review')
 w=SimpleNamespace(d=wd,scope='one',target=(str(proj),'seq'),project=wd.parent,tools=Path('../..').resolve()/'.director-tools',active=lambda v:state,register=lambda p:dict(url='/m',name=Path(p).name),events=lambda:[],ledger=lambda:state,decide=lambda x:state.update(state='done'))
 src=(base/'原片.mp4').resolve();pic=raw/'成品.jpg'
 res=sound.ff(w,'-f','lavfi','-i','color=c=red:d=5:s=144x240:r=25','-c:v','libx264',src)
 assert not res.returncode
 Image.new('RGB',(180,280),'green').save(pic)
 contexts.verify=lambda w:None
 studio.index_dir=lambda w:base
 er.library=lambda w:base/'library'
 def shot(j):
  c=studio.shot({'原句':'私人对白','画面描述':'蓝色'})
  c.update(id='S0'+str(j),dur=1,options=[k],pick=k,offset=0,start=25*(j-1),end=25*j)
  return c
 k=studio.media_key(src)
 s=dict(shots=[shot(1),shot(2)],directorDraft='a'*32,library={k:dict(path=str(src),seconds=5)},rev=0,style='',speaker=None,uploads=[],samples=[])
 studio.save(w,s)
 h=['25',str(proj),'1','0','1080x1920','seq','2','3','10160640000','TIMELINE2','free','free','VONLY1','PCM1','NATIVE1','DOC:123456789012345','CUT2','PATCH1:']
 data=[[lane,str(a),str(b),name,'0','online',str(src),str(j)] for j,(lane,a,b,name) in enumerate([('V1',0,1,'AC 1 原片'),('V1',1,2,'AC 2 原片'),('V2',0,1,'花字'),('A1',0,2,'台词')])]
 w.clips=data;w.clipHeader=h
 direct.current=lambda *a,**kw:(h,data.copy())
 director_gate.synced(w,s['directorDraft'],1,{})
 learn.capture(w,s)
 before=data.copy()
 def submit(w,h,old,body):
  assert body[0].startswith('PATCH1') and not any('FULL' in r for r in body)
  for r in body[1:]:
   lane,a,b,p,off,kind,j=r.split('\t')
   row=[lane,str(int(a)/25),str(int(b)/25),'AC '+j+' '+Path(p).name,'0','online',p,studio.uid()]
   if lane=='V1':data[int(j)-1]=row
   else:data.append(row)
  return data.copy()
 direct.submit=submit
 def call(op,**kw):
  return studio.action(w,dict(op=op,version='test',rev=studio.read(w)['rev'],snapshot=shot_media.v1_key(data),**kw))
 import budget,shot_design
 budget.check_open=lambda:None
 astra.decide=lambda *args:[dict(index=0,offset=12,reason='test')]
 data[1][1]='1.12';data[1][4]='0.4'
 advice=call('adviseShot',index=1,shot='S02')
 assert advice['a']==28 and advice['b']==50 and advice['offset']==12
 data[2][3]='changed'
 blocked(lambda:call('trimShot',index=1,shot='S02',key=k,sourceIn=12,sourceOut=34,aiSignature=advice['signature']))
 data[2][3]='花字';data[1][1]='1';data[1][4]='0'
 blocked(lambda:call('trimShot',index=1,shot='S02',key=k,sourceIn=12,sourceOut=37,aiSignature=advice['signature']))
 assert '首尾' in shot_design.prompt(s,0,'可灵故事板')
 print('PASS manual cuts, upper-track stale rejection, V1 stale rejection, prompt')
 astra.decide=lambda *args:[dict(matches=[])]
 out=call('supplement',folder=str(raw))
 assert '并无适合' in out['supplementNotice'] and data==before and len(out['supplementItems'])==1,out['message']
 astra.decide=lambda *args:[dict(matches=[dict(asset='M1',shot='S01',sourceIn=0,confidence=.95,reason='色彩')])]
 out=call('supplement',folder=str(raw))
 assert data[-1][0]=='V3' and data[:4]==before,out['message']
 out=call('appendAt',key=studio.media_key(pic),frames=25,sourceIn=0)
 assert data[-1][0]=='V4' and data[:4]==before
 h[3]='1.2'
 out=call('appendAt',key=studio.media_key(pic),frames=15,sourceIn=0)
 assert data[-1][0:3]==['V2','1.2','1.8']
 assert addon.lane_for([*h[:-1],'PATCH1:2'],[],1,20)=='V3'
 assert addon.lane_for(h,[('V2',24,50)],0,25)=='V3'
 blocked(lambda:call('trimShot',index=1,key=k,shot='S02',sourceIn=121,sourceOut=146))
 astra.decide=lambda *args:[dict(index=0,offset=25,reason='test')]
 advice=call('adviseShot',index=1,shot='S02')
 out=call('trimShot',index=1,key=k,shot='S02',sourceIn=advice['offset'],sourceOut=50,aiSignature=advice['signature'])
 assert out['shots'][1]['live']['offset']==25 and data[0]==before[0] and data[2:4]==before[2:4]
 out=call('trimShot',index=0,key=studio.media_key(pic),shot='S01',sourceIn=0,sourceOut=25)
 assert data[0][6]==str(pic) and data[3]==before[3]
 print('PASS no hit / automatic V3 / occupied / pointer / locked / trim / replace / preserved A1')
 contexts.verify=lambda w:None
 finish.inventory=lambda w:('seq','example',{src.name.casefold()},'')
 called=[]
 finish.recycle=lambda paths:called.append(paths)
 generated=studio.folder(w)/('f'*32+'.mp4');generated.write_bytes(b'mock');studio.generated(w,generated)
 req=dict(version='test',revision=0,learn=True)
 def preview():return finish.handle(w,dict(req,op='preview'))['token']
 def confirm(token,flag=True):return finish.handle(w,dict(req,op='confirm',token=token,learn=flag))
 blocked(lambda:confirm(preview(),False))
 token=preview();data[0][4]='0.1';blocked(lambda:confirm(token));data[0][4]='0'
 astra.decide=lambda *a:(_ for _ in ()).throw(ValueError('timeout'))
 blocked(lambda:confirm(preview()))
 assert state['state']=='review' and not called
 def decide(task,inputs,fields,*args):
  blob=json.dumps(inputs,ensure_ascii=False)
  assert all(k not in blob for k in [str(base),'私人','成品','原片','私密'])
  assert inputs[0]['savedProjectObjectCounts']['Sequence']==1 and inputs[0]['sequenceChanges']['V1']['counts']=={'替换':1,'调整取段':1}
  return [dict(evidence='替换一镜',hypothesis='可能突出主体',advice='关键动作使用特写')]
 astra.decide=decide
 result=confirm(preview())
 assert called==[[generated]] and '关键动作' in result['message']
 assert learn.examples(w,dict(target=1))[0]['advice']=='关键动作使用特写'
 assert src.exists() and pic.exists() and proj.exists()
 req['learn']=False
 astra.decide=lambda *a:(_ for _ in ()).throw(AssertionError('normal finish must not learn'))
 confirm(preview(),False)
 print('PASS bound consent / changed timeline / failed learning no cleanup / private comparison / advice reused / ordinary finish')
