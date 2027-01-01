"""Offline release gates. No Adobe, external service, live state or media required."""
import unittest,tempfile,time,threading,json,os,copy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
import workspace_v2 as store,studio,adaptive,fastcut,clockrate,director_flow as flow,direct,coordination,relay

class Integration(unittest.TestCase):
 def setUp(self):
  tmp=tempfile.TemporaryDirectory()
  self.addCleanup(tmp.cleanup)
  d=Path(tmp.name)
  self.w=SimpleNamespace(d=d,scope='A',project=d,label='test')
  self.base=d/'studio';self.base.mkdir()
  self.s=dict(name='first',shots=[dict(id='S01',line='hello')],rev=3,library={},relayJobs={'tid':dict(index=0,shot='S01',kind='image',files={})})
  (self.base/'current.json').write_text(json.dumps(self.s),'utf8')
  clockrate.configure(10160640000,'1920x1080')
 def test_history(self):
  w=self.w;s=studio.read(w);first=s['cutEpoch']
  self.assertFalse((self.base/'workspace-v2.sqlite').exists())
  p=w.d/'test.png';p.touch()
  s['library']['img']=dict(path=str(p),relayKind='image')
  studio.save(w,s)
  store.rotate(w,s);s.update(name='second',shots=[dict(id='S01',line='different')])
  studio.save(w,s)
  self.assertNotEqual(first,s['cutEpoch'])
  self.assertEqual(store.history(w,first)['shots'][0]['line'],'hello')
  self.assertEqual((store.history(w)[0]['candidates'],s['relayJobs']['tid']['index']),(1,-1))
  self.assertIn(os.path.normcase(str(p)),store.protected(w))
  self.assertEqual(s['unassigned'],['img'])
  view=copy.deepcopy(s);relay.decorate(w,s,view)
  self.assertEqual(view['relayCount'],0)
  (self.base/'current.json').write_text('{}','utf8')
  self.assertEqual(studio.read(w)['name'],'second')
 def test_concurrent_save(self):
  w=self.w;barrier=threading.Barrier(2)
  def worker(name):
   s=studio.read(w);s.update(name=name);barrier.wait(2)
   try:studio.save(w,s);return name
   except ValueError:return None
  with ThreadPoolExecutor(2) as pool:winners=list(filter(None,pool.map(worker,['a','b'])))
  self.assertEqual(winners,[studio.read(w)['name']])
  self.assertEqual(studio.read(w)['rev'],4)
  self.assertEqual(json.loads((self.base/'current.json').read_text('utf8')),studio.read(w))
 def test_poll_and_finish(self):
  w=self.w
  def detect(op):
   with store.operation(w,'/creative',op):return len(store.pending(w))
  with ThreadPoolExecutor(2) as p:
   with store.operation(w,'/studio','voice'):
    self.assertEqual(p.submit(detect,'directorStop').result(2),1)
    self.assertEqual(p.submit(detect,'directorGet').result(2),1)
    with self.assertRaises(ValueError):
     with store.operation(w,'/finish'):pass
    queued=p.submit(detect,'directorApply')
    for _ in range(30):
     if any(r['state']=='queued' for r in store.pending(w)):break
     time.sleep(.01)
    self.assertFalse(queued.done())
   self.assertEqual(queued.result(2),1)
  self.assertFalse(store.pending(w))
 def test_writer(self):
  w=self.w;live=[];maximum=[]
  @store.premiere_write
  def write(w,h,before,body):
   live.append(1);maximum.append(len(live));store.mark_attempt();time.sleep(.012);live.pop()
   if body[0]=='bad':raise ValueError('after submit')
  with ThreadPoolExecutor(3) as p:
   list(p.map(lambda i:write(w,[],[],['test']),range(3)))
  self.assertEqual(max(maximum),1)
  with self.assertRaises(ValueError):write(w,[],[],['bad'])
  with store.db(w) as c:
   self.assertEqual(dict(c.execute('SELECT state,count(*) FROM receipts GROUP BY state')),{'check_timeline':1,'readback':3})
 def test_source_only(self):
  w=self.w;d=w.d;files={};before={}
  for k in ('img.png','sound.wav','cam.mov'):
   p=d/k;p.write_bytes(k.encode());before[p]=(p.stat().st_mtime_ns,p.stat().st_nlink,p.read_bytes())
   files[k]=dict(path=str(p),key=studio.media_key(p),still=k.endswith('png'),sound=k.endswith('wav'),secs=4,role='scene')
  with patch.object(studio,'encode',side_effect=AssertionError('unexpected proxy')):
   gap=fastcut.black(w,d,files,1,25,True)
   self.assertFalse(files[gap]['path'])
   flow.save(d,'media',files);flow.save(d,'covers',[dict(shot='S',src=k,off=o,a=0,b=25) for k,o in [('img.png',0),('cam.mov',12)]])
   flow.save(d,'audio',dict(clips=[dict(a=0,b=10)],music=[dict(src='sound.wav',a=0,b=28,off=7,cue='test')]))
   rows=adaptive.additional(w,d,{},lambda s:None)
   self.assertEqual([(Path(r['file']).name,r['off']) for r in rows],[('img.png',0),('cam.mov',12),('sound.wav',7)])
   self.assertGreater(max(rows[-1]['duck']),.6)
   for p,stamp in before.items():self.assertEqual(stamp,(p.stat().st_mtime_ns,p.stat().st_nlink,p.read_bytes()))
   self.assertEqual({p for p in d.rglob('*') if p.is_file() and p.suffix!='.json'},set(before))
 def test_basis_and_primary(self):
  w=self.w;s=studio.read(w);base=dict(rev=3,basis=coordination.fingerprint(s))
  studio.save(w,s,candidate=True);self.assertTrue(coordination.same(base,s))
  s['shots'][0]['line']='different';self.assertFalse(coordination.same(base,s))
  h=['x']*10;rows=[['V1','0','1']]
  sig=store.primary_signature(h,rows)
  self.assertEqual(sig,store.primary_signature(h,rows+[['V4','0','1']]))
  self.assertNotEqual(sig,store.primary_signature(h,rows+[['A1','0','1']]))
 def test_scope_and_cross_tracks(self):
  w=self.w
  import addon,timeline
  s=studio.read(w);job=dict(scope=w.scope,epoch=s['cutEpoch'],v1='test',failed=[])
  flow.save(w.d,'partial-results',{'导演分轨':job})
  self.assertIn('导演分轨',addon.pending(w,s,[]))
  store.rotate(w,s)
  self.assertEqual(addon.pending(w,s,[]),{})
  h=['','file','seq','','1920x1080','s','3','3','10160640000','TIMELINE2','free','free']
  rows=[['V1','0','1','old']]
  meta=dict(config=dict(proposal=dict(mode='quick')),sig=timeline.signature(h,rows),primary=store.primary_signature(h,rows))
  for lane in ['V2','A11','A1','V1']:
   modified=rows+[[lane,'1','2','new']]
   self.assertEqual(flow.track_match(meta,h,modified,timeline.signature(h,modified)),lane not in ('A1','V1'))
 def test_defer(self):
  import layers
  w=self.w;d=w.d;started=threading.Event();release=threading.Event()
  def slow(*arg):
   started.set();release.wait(3);return []
  with patch.object(layers,'plan',side_effect=slow),patch.object(layers,'candidates',return_value=True):
   with ThreadPoolExecutor(1) as p:
    try:
     job=p.submit(adaptive.defer,w,d,dict(proposal=True,mode='quick'))
     self.assertTrue(job.result(1))
     self.assertTrue(started.wait(1))
     self.assertEqual(flow.load(d,'polish')['state'],'working')
    finally:release.set()
    for _ in range(100):
     if flow.load(d,'polish')['state']=='ready':break
     time.sleep(.01)
    self.assertEqual(flow.load(d,'polish')['state'],'ready')
 def test_gaps(self):
  w=self.w;h=['','doc','seq','','1920x1080','1','4','4','10160640000','TIMELINE2','free','free','VONLY1','PCM1','NATIVE1','SPARSE2','CUT2']
  f=w.d/'test.mov';f.touch()
  jobs={'V1':[('V1',0,25,None,0,'gap'),('V1',25,50,f,15,'video')],'A1':[]}
  after=[['V1','1','2','test','0','online',str(f),'c']]
  with patch.object(direct,'submit',return_value=after) as sent,patch.object(direct,'current',return_value=(h,after)):
   direct.native(w,h,[],jobs)
   self.assertIn('SPARSE2\t50\t2',sent.call_args.args[3])
   self.assertEqual(len([l for l in sent.call_args.args[3] if l.startswith('V1\t')]),1)
   with self.assertRaises(ValueError):direct.native(w,[v for v in h if v!='SPARSE2'],[],jobs)
   self.assertEqual(sent.call_count,1)
if __name__=='__main__':unittest.main(verbosity=2)
