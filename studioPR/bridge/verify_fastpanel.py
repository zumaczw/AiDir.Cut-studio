import tempfile,os,threading,subprocess as sp,json
from pathlib import Path
import review,mcp,contexts,direct,astra,studio
from PIL import Image
from workflow import Flow
with tempfile.TemporaryDirectory() as tmp:
 d=Path(tmp);tools=review.baseflow.tools
 review.baseflow=Flow(d/'old'/'desk',{'review':tmp})
 # Exercise image import with local fixture, never bill a request.
 fixture=Path(__file__).resolve().parents[2]/'ChatGPT-图片回传测试.png'
 if not fixture.is_file():
  fixture=d/'fixture.png'
  Image.new('RGB',(640,360),'orange').save(fixture)
 astra.generate_image=lambda *args:fixture
 astra.decide=lambda *args:(_ for _ in ()).throw(AssertionError('no remote requests'))
 import edit_recipe
 edit_recipe.library=lambda w:d/'recipes'
 studio.index_dir=lambda w:d
 seq=['id']
 mcp.active=lambda:[str(d/'project.prproj'),seq[0],'8467200000','新建序列'+seq[0]]
 direct.root=lambda:d
 _resolve=contexts.resolve
 def resolve(base,scope):
  w=_resolve(base,scope);w.tools=tools;return w
 contexts.resolve=resolve
 raw=d/'raw';raw.mkdir()
 import sound
 source=str(raw/'src.mp4')
 assert sound.ff(type('Local',(),dict(tools=tools,project=d))(),'-f','lavfi','-i','color=orange:s=144x240:r=30:d=3','-f','lavfi','-i','sine=duration=3:sample_rate=48000','-c:v','libx264',source).returncode==0
 def local_decision(task,payload,fields,pics=()):
  if 'index' in fields and 'offset' in fields:return [dict(index=0,offset=10,reason='模拟调整')]
  if 'category' in fields:return [dict(category='动作',lead='画面',rhythm='快',sound='同期声',seconds=2,scenes=[dict(shot='S01',kind='action',seconds=2,mood='轻快')])]
  if 'takes' in fields:return [dict(takes=[],tracks=[])]
  if 'targets' in fields:return [dict(action='finish',reason='OK',targets=[])]
  if 'action' in fields:return [dict(action='finish',reason='ok',targets=[])]
  if 'strategy' in fields:return [dict(strategy='test',listen=[],inspect=[],dialogue=[],music=[],ending='',actions=[dict(shot='S01',src='V1',begin=.5,end=2.5,sound=True)])]
  if 'cuts' in fields:return [dict(warnings='S01 画面存疑' if os.getenv('FAST_ISSUE') else '',cuts=[dict(shot='S01',src='V1',offset=.5,until=2,why='test',alternates='')])]
  assert 'fixes' in fields
  return [dict(summary='ok',passed=True,fixes=[])]
 astra.decide=local_decision
 review.login.status=lambda **kwargs:dict(ok=True,state='ready',message='ChatGPT 已登录')
 savedAudio=''

 def invoke(op,sequence_key=None):
  global source,savedAudio
  if op=='timeline-write':
   task=(d/'jobs'/(sequence_key+'.tsv')).read_text(encoding='utf8').splitlines()
   assert task[1]=='B'
   if task[4]=='PATCH1':
    assert len(task)==6 and task[5].startswith('V1\t0\t60\t') and task[5].endswith('\t10\tvideo\t1')
   elif task[4]=='NATIVE1':
    assert len(task)==9 and task[7].endswith('\t15\tvideo') and task[8].endswith('\t127008000000\taudio')
    savedAudio='\nA1\t0\t2\tAudio\t0\tonline\t'+source+'\t25'
   else:
    assert len(task)==5
    track,start,end,new=task[4].split('\t')
    assert (track,start,end)==('V1','0','60') and Path(new).is_file()
    source=new
  return '\t'.join(['25',str(d/'project.prproj'),'新建序列'+seq[0],'0','1920x1080',seq[0],'3','3','8467200000','TIMELINE2','free','free','VONLY1','PCM1','NATIVE1','DOC:12345678900123','CUT2','PATCH1:'])+('\nV1\t0\t2\tA\t0\tonline\t'+source+'\t24' if seq[0]=='B' else '')+savedAudio
 direct.invoke=invoke
 import relay,shutil,budget
 def tempbind(w):
  f=d/'budget.json';budget.current.set(f);return f
 budget.bind=tempbind
 relay.installed=lambda:True
 def fakeLaunch(folder,shot,kind):
  assert kind=='image' and (folder/'task.json').exists()
  shutil.copyfile(fixture,folder/'output'/'demo.png')
 relay.launch=fakeLaunch
 seqgif=d/'loop.gif'
 steps=[Image.new('RGB',(80,80),c) for c in ['orange','cyan','yellow']]
 steps[0].save(seqgif,save_all=True,append_images=steps[1:],duration=100,loop=0)
 astra.generate_gif=lambda *a:seqgif
 class Test(review.H):
  def do_GET(self):
   if self.path in ('/warn','/stop'):
    budget.delta(d/'budget.json',dict(usedPercent=0),dict(usedPercent=9 if self.path=='/warn' else 7))
    return self.send({})
   if self.path=='/wrapper':return self.send(b'<iframe src="/panel" width="600" height="610"></iframe>','text/html')
   if self.path=='/change':seq[0]='B';return self.send({})
   if self.path=='/unlock':
    import director_gate
    w=contexts.resolve(review.baseflow,contexts.info()['scope'])
    director_gate.synced(w,'test',0,{'V1':[0]})
    return self.send({})
   super().do_GET()
 srv=review.ThreadingHTTPServer(('127.0.0.1',0),Test)
 review.host='127.0.0.1:'+str(srv.server_port);review.origin='http://'+review.host
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 edge=Path(os.environ['ProgramFiles(x86)'])/'Microsoft/Edge/Application/msedge.exe'
 js=r"""
const {chromium}=require('playwright-core');
(async()=>{
const b=await chromium.launch({executablePath:process.argv[1],headless:true,args:['--disable-background-networking','--disable-extensions']});
try{
const p=await b.newPage();p.setDefaultTimeout(12500)
let errors=[]
p.on('pageerror',e=>{errors.push(e.message);console.log(e.stack)})
p.on('response',async r=>{if(r.status()>=400)console.log(r.url(),r.status(),(await r.text()).slice(0,190))})
await p.goto(process.argv[2]+'/wrapper')
const f=p.frames()[1]
await f.waitForSelector('#studioMsg',{state:'attached'})
await f.locator('#chatLogin').filter({hasText:'ChatGPT 已登录'}).waitFor()
await f.locator('#chatLogin').click()
await f.locator('#chatLogin').filter({hasText:'ChatGPT 已登录'}).waitFor()
console.log('ChatGPT account recheck passed')
if(await f.innerText('#heading')!=='Codex 导演剪辑')throw Error('wrong initial page')
if(await f.getByText('查看 AI 导演方案',{exact:true}).isEnabled())throw Error('empty start')
await p.request.get(process.argv[2]+'/change')
await f.waitForFunction(()=>document.querySelector('#headerTitle').innerText.endsWith('B'))
await f.waitForFunction(()=>!work && !!document.querySelector('#studioMsg'))
console.log('switched',await f.innerText('#headerTitle'))
await f.locator('#directorDesk').waitFor()
if(await f.locator('#directorDesk textarea').inputValue())throw Error('leaked instructions')
if(await f.locator('#steps button:enabled').count()!==1)throw Error('second sequence bypass')
await f.locator('input[placeholder^="粘贴本地素材"]').fill(process.argv[3])

await f.locator('#cutDuration').fill('00:00:02:00')
await f.getByText('查看 AI 导演方案',{exact:true}).click()
await f.getByText('确认执行',{exact:true}).click()
await f.getByText('确认开始剪辑',{exact:true}).click()
if(await f.locator('select[aria-label="剪辑模式"]').inputValue()!=='quick')throw Error('wrong default')
if(process.env.FAST_ISSUE){
 await f.getByText('S01 画面存疑',{exact:true}).waitFor()
 await f.getByText(process.env.FAST_ISSUE==='stop'?'中断执行':'继续执行',{exact:true}).click()
 if(process.env.FAST_ISSUE==='stop'){
  await f.getByText(/已中断 · 主轨未写入/).waitFor()
  if(await f.evaluate(()=>s.directorMode==='review'))throw Error('unexpected commit')
  console.log('PASS interrupted');return
 }
}
try{await f.waitForFunction(()=>s.directorMode==='review'&&!work,null,{timeout:18000})}catch(e){console.log(await f.innerText('.deskDraft'),await f.innerText('#hint'));throw e}
console.log('PASS applied')
await f.locator('nav button').filter({hasText:'补充素材'}).click()
await f.waitForFunction(()=>!work)
await f.locator('#supplementPath').fill(process.argv[3])
await f.getByRole('button',{name:'AI 检索并自动铺排'}).click()
await f.getByText('确认执行',{exact:true}).click({timeout:3500}).catch(()=>{})
await f.locator('#body').filter({hasText:'并无适合当前序列的镜头'}).waitFor()
await f.getByText('查看素材列表',{exact:true}).click()
await f.getByText('采用到播放头',{exact:true}).waitFor()
console.log('PASS supplement no-match and manual list')
await f.locator('nav button').filter({hasText:'视频粗剪'}).click()
const card=f.locator('[data-shot-candidate="0"]')
await card.getByText('应用剪点',{exact:true}).waitFor()
if(await card.getByText(/生成图片|动态方卡|三维动效/).count())throw Error('creation leak')
const times=card.locator('input')
if(await times.first().inputValue()!=='00:00:00:15')throw Error('source time mismatch')
await times.first().fill('00000009');await times.first().blur()
if(await times.last().inputValue()!=='00:00:02:09')throw Error('out sync failure')
await times.last().fill('00000210');await times.last().blur()
if(await times.first().inputValue()!=='00:00:00:10')throw Error('in sync failure')
await card.getByText('AI 调整当前镜头',{exact:true}).click()
await card.getByText('分析并填入剪点',{exact:true}).click()
await f.getByText('确认执行',{exact:true}).click()
await f.waitForFunction(()=>!work)
console.log(await f.innerText('#studioMsg'))
await card.getByText(/模拟调整/).waitFor()
await card.getByText('应用剪点',{exact:true}).click()
await f.getByText('确认执行',{exact:true}).click()
await f.locator('#studioMsg').filter({hasText:'其他镜头及音轨保持不变'}).waitFor()
await f.locator('nav button').filter({hasText:'最终交付'}).click()
await f.locator('#finishLearn').waitFor()
await f.locator('#finishCut').waitFor()
console.log('PASS linked trim, applied only to V1, delivery buttons')
await f.waitForFunction(()=>!work)
let requests=[]
await p.route('**/finish',async route=>{
 const x=route.request().postDataJSON()
 requests.push(x)
 await route.fulfill({json:x.op==='preview'?{count:0,mb:0,sequence:'isolated',token:'dummy'}:{message:'已写入隔离报告'}})
})
await f.evaluate(()=>{s.actual=9;panelPage()})
await f.locator('#learnNote').fill('为了强调动作')
await f.locator('#finishLearn').click()
await f.locator('#body').filter({hasText:'前后抽帧'}).waitFor()
await f.locator('#close').click()
await f.waitForFunction(()=>!work)
if(requests.length!==1||requests[0].shareEvidence)throw Error('pre-approval leak')
await f.locator('#finishLearn').click()
await f.getByText('确认执行',{exact:true}).click()
await f.locator('#finishMsg').filter({hasText:'已写入隔离报告'}).waitFor()
if(!requests[2].shareEvidence||requests[2].learnMode!=='deep-v2'||requests[2].note!=='为了强调动作')throw Error('learning state')
await f.waitForFunction(()=>!work)
await f.evaluate(()=>{s.actual=9;panelPage()})
await f.locator('#learnNote').fill('不应发送')
await f.locator('#finishCut').click()
await f.getByText('确认执行',{exact:true}).click()
await f.waitForFunction(()=>!work)
if(requests[4].shareEvidence||requests[4].learn||requests[4].note)throw Error('ordinary approval')
console.log('PASS learning disclosure, cancel, note, consent, ordinary finish isolation')

if(errors.length)throw Error(errors.join())
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
"""
 try:sp.run(['node','-e',js,str(edge),review.origin,str(raw)],cwd=tools/'motion',timeout=60,check=True)
 finally:srv.shutdown()
