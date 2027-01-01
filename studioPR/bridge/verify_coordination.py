"""Post-update offline checks. Uses temp paths, test data and mock responses only."""
import copy,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
import coordination as links, director_flow as df, adaptive,fastcut,studio,clockrate,craft,visual_memory as vm,art,editable,freeform,astra,motion
class Workflow(unittest.TestCase):
 def setUp(self):
  folder=tempfile.TemporaryDirectory()
  self.addCleanup(folder.cleanup)
  self.d=Path(folder.name).resolve()
  self.w=NS(d=self.d,scope='a'*32,tools=self.d/'tools',target=['test'])
  clockrate.configure('10160640000','480x270')
 def test_repeat_split(self):
  old=[dict(id='A',pieceId='A#1',originId='A#1'),dict(id='B',pieceId='A#1/1',originId='A#1',options=['ret'])]
  state=dict(shots=old,library={'ret':dict(relayKind='image')},relayJobs={'t':dict(index=1,shot='B')})
  for j in range(3):
   prev=state['shots']
   items=[dict(id=str(i),sourceShot=x['id']) for i,x in enumerate([prev[0]]+prev)]
   links.rebind(state,items,{x['id']:x for x in prev})
   self.assertEqual(len({x['pieceId'] for x in items}),len(items))
   self.assertEqual(items[-1]['options'],['ret'])
   self.assertEqual(state['relayJobs']['t']['index'],len(items)-1)
   state['shots']=items
 def test_scope_and_axes(self):
  self.assertFalse(craft.rhythm_only('不仅仅参考节奏，也参考构图'))
  self.assertTrue(craft.rhythm_only('只参考节奏'))
  self.assertIn('Motion Canvas',craft.choose('不要水墨改成图表动画'))
  self.assertNotIn('Ink in Motion',craft.routing('不要水墨','原水墨产品片'))
  (self.d/'Design.jsx').write_text('/* p.设计变化 */ const x=p["运动强度"]; // p.信息密度','utf8')
  self.assertEqual(['运动强度'],art.supported(self.d))
 def test_role_during_job(self):
  st=dict(rev=2,shots=[dict(id='S01',turns=[])])
  snap=dict(rev=2,basis=links.fingerprint(st))
  for field in ('bindings','relayJobs','voiceSettings'):
   st[field]={'test':1};studio.save(self.w,st,candidate=True)
   self.assertTrue(links.same(snap,studio.read(self.w)))
  st['shots'][0]['turns'].append('changed')
  self.assertFalse(links.same(snap,st))
 def test_method_memory(self):
  craft.trace(self.w,'素材回传',['Agent'],'1 个版本','已回传')
  self.assertEqual(vm.read(self.d/'method-log.json',[])[0]['status'],'已回传')
  with patch.object(vm,'INDEX',[('effects','one'),('effects','two')]),patch.object(vm,'profile',return_value={}),patch.object(vm,'summary',return_value=''),patch.object(vm,'stats',return_value={'x':[dict(lane='art',category='effects',kept=True,suggestion='two',recipe='custom/pop',kind='custom')]}):
   self.assertEqual(vm.suggest(self.w,'动画',False)['recipe'],'two')
 def test_real_role_bind(self):
  import cast
  f=self.d/'mock.wav';f.touch()
  s=dict(rev=1,shots=[dict(studio.shot({'台词':'你好','角色':'甲'}),id='S01')],engine='qwen',refText='参考',refName='模拟',reference=str(f),preview=str(f))
  snap=dict(rev=1,basis=links.fingerprint(s))
  cast.bind(s,dict(role='甲',engine='qwen',refText='参考'))
  studio.save(self.w,s,candidate=True,domain='voice')
  self.assertTrue(links.same(snap,studio.read(self.w)))
  self.assertEqual(s['versions']['voice'],2)
  s['shots'][0]['turns'][0]['text']='新台词'
  self.assertFalse(links.same(snap,s))
 def test_reference_intent(self):
  for note in ['不要只参考节奏，运镜也要','不想只参考节奏，构图也要参考','不仅仅参考节奏，还要构图']:self.assertFalse(craft.rhythm_only(note))
  for note in ['只借鉴卡点，不要沿用画面','参考视频仅借用剪辑速度，不要运镜和配色']:self.assertTrue(craft.rhythm_only(note))
 def test_controls_json(self):
  f=self.d/'Design.jsx'
  f.write_text('export const x=props=>props.运动强度','utf8')
  art.declare(self.d)
  self.assertEqual(art.supported(self.d),['运动强度'])
  f.write_text('export const x=({信息密度})=>信息密度','utf8')
  self.assertEqual(art.supported(self.d),['信息密度'])
  (self.d/'controls.json').write_text('{"schema":1,"manual":true,"axes":["设计变化"]}','utf8')
  self.assertEqual(art.supported(self.d),['设计变化'])
 def test_lock(self):
  f=self.d/'mock';f.touch()
  ctx=dict(script=[dict(id='S1'),dict(id='S2')],audio=dict(total=100,clips=[]),manual={'S2':dict(src='V1',off=0)})
  ans=dict(cuts=[dict(shot='S1',src='V1',offset=0,until=2),dict(shot='S2',src='V1',offset=0,until=4)])
  media=dict(V1=dict(role='scene',path=str(f),secs=8,still=False))
  def black(w,d,media,i,n,sync):
   media['BLACK']=dict(path=str(f),secs=2,role='placeholder',still=False)
   return 'BLACK'
  run=lambda:fastcut.normalize(self.w,self.d,ans,ctx,media,lambda *a:None)
  self.assertEqual([50,0],[i['off'] for i in run()])
  media['V1']['secs']=2
  with patch.object(fastcut,'black',black):
   self.assertEqual(['BLACK','V1'],[i['src'] for i in run()])
   ctx['manual']['S2']['src']='GAP'
   self.assertEqual(['V1','BLACK'],[i['src'] for i in run()])
 def test_bindings(self):
  def row(sid):return dict(studio.shot({'台词':'你好','角色':'甲'}),id=sid)
  a,b,c=map(row,['S01','S02','S03'])
  b['options']=['ret'];b['audioOptions']=['audio'];a['options']=['orphan']
  st=dict(shots=[a,b,c],library={'ret':dict(created=True),'audio':{},'orphan':dict(created=True)},bindings={'甲':{}},relayJobs={'b':dict(index=1,shot='S02'),'a':dict(index=0,shot='S01')},voiceResults={'1.0':dict(path='sample',placed='obsolete'),'0.0':dict(path='skip')},voiceHistory={'1.0':[dict(path='sample')]})
  items=[dict(row('S01'),sourceShot='S02'),dict(row('S02'),sourceShot='S02',turns=[],line='')]
  links.rebind(st,items,{v['id']:v for v in [a,b,c]})
  self.assertEqual(st['relayJobs']['b'],dict(index=0,shot='S01',pieceId=items[0]['pieceId']))
  self.assertEqual(st['relayJobs']['a']['index'],-1)
  self.assertIn('ret',items[0]['options']);self.assertIn('audio',items[0]['audioOptions'])
  self.assertNotIn('ret',items[1]['options']);self.assertEqual(st['unassigned'],['orphan'])
  self.assertEqual(st['voiceResults'],{'0.0':dict(path='sample')})
  self.assertIn('甲',st['bindings']);self.assertTrue(st['savedTakes'])
 def test_retry_guards(self):
  import director_gate,budget,contexts,direct,timeline
  from contextlib import ExitStack
  w=self.w;w.active=lambda v:None
  s=dict(rev=3,shots=[dict(id='S1')],bindings={'甲':{}},relayJobs={'x':dict(files={'done':1})})
  meta=dict(scope=w.scope,native=True,rev=3,sig='expected',version='v',basis=links.fingerprint(s),brandStamp='',config=dict(audio='auto'),effort='low')
  h=['NATIVE1']+['']*11;h[7]='3';h[11]='free'
  df.save(self.d,'meta',meta);df.save(self.d,'resume',dict(previous=None))
  x=dict(op='directorResume',version='v',key='draft',rev=3)
  with ExitStack() as stack:
   for m,k,v in [(director_gate,'mode','first'),(budget,'check_open',None),(contexts,'verify',None),(studio,'read',s),(direct,'current',(h,[])),(timeline,'signature','expected'),(df,'taskdir',self.d),(df,'heartbeat',dict(state='cancelled')),(df,'describe',dict(resumable=True)),(df,'launch_job','resumed')]:
    stack.enter_context(patch.object(m,k,return_value=v))
   self.assertEqual(df.dispatch(w,x),'resumed')
   s.update(rev=4,candidateBase=3)
   self.assertEqual(df.dispatch(w,x),'resumed')
   with patch.object(timeline,'signature',return_value='edited'),self.assertRaises(ValueError):df.dispatch(w,x)
   s['shots'][0]['line']='新台词'
   with self.assertRaises(ValueError):df.dispatch(w,x)
 def test_late_orphan(self):
  import relay,contexts,os
  from PIL import Image
  w=self.w;w.active=lambda v:None
  out=self.d/'output';out.mkdir();f=out/'one.png'
  Image.new('RGB',(10,10),'red').save(f);os.utime(f,(1,1))
  state=dict(rev=2,library={},shots=[dict(studio.shot({'台词':'新镜头'}),id='S01')],relayJobs={'late':dict(index=-1,shot='S01',scope=w.scope,kind='image',files={})})
  def add(w,s,f):
   k=studio.media_key(f);s['library'][k]=dict(path=str(f),seconds=0);return k
  with patch.object(relay,'task_dir',return_value=self.d),patch.object(relay,'ingest',return_value=f),patch.object(contexts,'verify'),patch.object(studio,'add',side_effect=add),patch.object(studio,'view',return_value='ok'):
   self.assertEqual(relay.sync(w,state)[0],1)
   self.assertEqual(relay.sync(w,state)[0],0)
   k=state['unassigned'][0];self.assertNotIn(k,state['shots'][0]['options'])
   self.assertEqual(relay.execute(w,dict(index=0,shot='S01',version='v',rev=3,op='assign',key=k)),'ok')
   st=studio.read(w);self.assertEqual(st['unassigned'],[]);self.assertIn(k,st['shots'][0]['options'])
 def test_arrival(self):
  s=dict(shots=[{'id':'S01','options':[],'line':'原文'}],rev=4)
  meta=dict(rev=4,basis=links.fingerprint(s))
  s.update(candidateBase=4,rev=5);s['shots'][0]['options'].append('image')
  self.assertTrue(links.same(meta,s))
  s['shots'][0]['line']='改词';self.assertFalse(links.same(meta,s))
 def test_brand(self):
  def select(name):
   vm.local_manage(self.w,dict(op='save',name=name,colors='#112233 #000000 #FFFFFF'))
   return adaptive.identity(self.w,{},dict(rev=1),[],'seq')
  self.assertNotEqual(select('A'),select('B'))
  with patch.object(astra,'decide',return_value=[dict(accent='#ffee00',ink='#ffffff',base='#ff0000',speed=1,x=30,y=60,reverse=False,caption='',kind='custom',motion='static')]),patch('studio.read',return_value={'shots':[]}):
   def design(style):return motion.design(self.w,dict(copy='测试',style=style,kind='auto'),{},0,50)
   self.assertEqual(design('')['motion'],'static')
   self.assertEqual(design('纯红背景，白字')['base'],'#ff0000')
   params={'时长秒':4};editable.cinema_params(self.w,dict(cine=editable.CINE[0],style='缓慢推近'),params)
   self.assertEqual(params['强调色'],'#112233')
 def test_style(self):
  item=dict(median=2,rhythm='仅参考节奏，保留脚本顺序、人物和实际声音。每镜2秒',language=dict(movement='推近'))
  self.assertNotIn('仅参考',str(craft.style(item)))
  self.assertNotIn('推近',str(craft.style(item,True)))
  self.assertNotIn('hypit',craft.choose('仅参考节奏','剪辑'))
  self.assertFalse({'IP as Logo','Vibe Motion Dance','电影摄影'}&craft.choose('不要人物，不用标志，不用音乐，保留转场','剪辑').keys())
  self.assertTrue({'Cinetic','hypit','OpenMontage','IP as Logo','Motion Canvas','Vibe Motion Dance'}<=craft.choose('品牌Logo、图表、音乐节拍、参考片复刻、穿越转场','剪辑').keys())
 def test_refine(self):
  with patch.object(editable,'HOME',self.d):
   p=editable.create(self.w.scope,dict(主文案='标题',文字色='#ffffff',强调色='#aabbcc'),480,270,25)
   layers=[dict(kind=k,color=color,x=0,y=0,u=50,v=50,start=0,end=1) for k,color in [('ring','#aabbcc'),('title','#ffffff')]]
   freeform.compile_scene(p,dict(layers=layers,image=''))
   self.assertEqual(art.supported(p),['运动强度'])
   ans=dict(变化=8,运动=7,密度=5,偏心=0,留白=4,速度=1,文字='#ffffff',背景='#000000',强调='#556677',理由='测试')
   with patch.object(astra,'single',return_value=ans):
    new,_=art.polish(self.w,p,dict(agent=True,note='保留白字'))
   self.assertEqual(editable.read(new/'params.json')['层01_color'],'#556677')
   self.assertEqual(editable.read(p/'params.json')['层01_color'],'#aabbcc')
if __name__=='__main__':unittest.main(verbosity=2)
