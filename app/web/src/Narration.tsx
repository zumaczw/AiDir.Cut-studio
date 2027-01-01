import {useEffect,useState} from 'react'
import {pick,post} from './Direction'
import type {Caps,Common} from './GenerateDesk'
import type {Linked} from './director_workspace/LocalCut'

import {TrimVoice,VoiceControl,type Selection as Sample} from './VoiceControl'
type Check={seconds:number,truncated:boolean,pauses:number,pauseMs:number,sample?:Sample,sampleError?:string}
import {groupBindings,groupKey,speakers,type Member} from './editHelpers'
import {Batch,CastFields,qwenBank,QWEN_NAME,type Voice as Clone,type Bank} from './VoiceLibrary'
type Props=Common&{state?:Caps,source:Linked[],initialRole?:string,initial?:string,reference?:string}

export function Narration({c,index,playhead,jobs,projectAssets=[],source,reference='',initial='',initialRole}:Props){
 const key=c.key,shot=c.plan?.shots[index]
 const line=shot?.caption?.match(/^([^：:]{1,15})[：:]\s*(.+)$/)
 const [role,setRole]=useState(initialRole||shot?.voiceRole||line?.[1]||'旁白')
 const roleNames=['旁白',role,...c.plan?.shots.map(x=>x.voiceRole||x.caption.match(/^([^：:]{1,15})[：:]/)?.[1]||'旁白')||[]]
 const roles=Array.from(new Set([...roleNames,...roleNames.flatMap(speakers)]))
 const [castEdit,assign]=useState<Member[]>()
 const identity='dir-cast-'+key+'-'+role
 const draft='dir-lines-'+key+'-'+(shot?.slateId||shot?.id||'project')
 const [text,write]=useState(()=>initial||(sessionStorage.getItem(draft)??shot?.speech??line?.[2]??shot?.caption??''))
 const [ref,selectRef]=useState(()=>reference||localStorage.getItem(identity)||'')
 const [bank,setBank]=useState<Bank>(),[cloneId,chooseClone]=useState(()=>reference?'':localStorage.getItem(identity+'-clone')||'')
 const engine='qwen'
 const [method,methodSet]=useState('control'),[title,titleSet]=useState(''),[guide,advise]=useState('')
 const [words,learn]=useState(()=>localStorage.getItem('voice-words-'+key)||'')
 const [fit,fitSet]=useState(false)
 const [speed,setSpeed]=useState(1)
 const [busy,wait]=useState(''),[message,report]=useState('')
 const [check,checked]=useState<{uid:string,info?:Check,error?:string}>(),[retry,scan]=useState(0)
 const [prompt,setPrompt]=useState(''),[span,trim]=useState<number[]>(),[demo,writeDemo]=useState(''),[suggestion,suggest]=useState('')
 const fromVideo=source.find(a=>a.id===ref&&a.type==='video')
 const currentVideo=source.find(a=>a.id===shot?.assetId&&a.type==='video')
 function setWords(value:string){learn(value);localStorage.setItem('voice-words-'+key,value)}
 useEffect(()=>{
  if(!bank)return
  const p=bank.profiles?.[role]
  setSpeed(p?.speed??1);fitSet(p?.fit??false)
 },[role,bank?.profiles?.[role]])
 useEffect(()=>{
  if(bank?.dictionary&&!localStorage.getItem('voice-words-'+key))learn(bank.dictionary)
 },[bank?.dictionary,key])
 function chooseSpan(a?:number,z?:number){
  trim(a!=null&&z!=null?[Math.round(a*24000),Math.round(z*24000)]:undefined)
  scan(i=>i+1);chooseClone('');checked(undefined);setPrompt('');report('')
 }
 function requestLine(intent:string){
  if(!text.trim()||!confirm('发送当前台词、角色和分镜文字给已连接 Agent，可能使用 Agent 额度。仅返回建议，继续吗？'))return
  void task('编写朗读建议',async()=>{
   const r=await post<{text:string}>('voiceDirection',{key,intent,text,shot:shot?.slateId,role,confirmed:true})
   if(intent==='demo')writeDemo(r.text.trim().slice(0,100))
   else suggest(r.text.trim())
   return '已返回建议，未提交配音。'
  })
 }
 function free(){
  if(reason||busy||(!selected&&!cast)||playhead==null||!shot)return
  const frame=playhead
  void task('生成自由配音',async()=>{
   const r=await post<{uid:string}>('speakClone',{key,role,confirmed:true,free:true,fit:false,text,words,...(cast?{cast}:{cloneId:selected!.id,engine,speed})})
   window.dispatchEvent(new Event('dir-job'))
   if(!r.uid)throw Error('未返回候选')
   c.send('placeFree',{frame,uid:r.uid})
   return '已生成候选。按点击时的播放头请求放置，结果见时间轴提示。'
  })
 }
 const cast=castEdit??groupBindings(key,role,bank?.voices)
 const analyze=!cast
 const audioAssets=projectAssets.filter(x=>x.media_type.startsWith('audio'))
 const previous=jobs.find(j=>j.kind==='voice'&&(!j.shot||j.shot===shot?.slateId))
 const selected=bank?.voices.find(v=>v.id===cloneId&&v.referenceId===ref&&v.engine==='qwen')
 const retired=!!bank&&!!cloneId&&!selected&&!bank.voices.some(v=>v.id===cloneId)
 const fidelity=method==='hifi'
 function detectVoice(v:Clone){methodSet(v.mode==='hifi'?'hifi':'control')}
 useEffect(()=>{if(selected)detectVoice(selected)},[selected?.id])
 const engineProblem=bank?.engines?.find(m=>m.id===engine)?.error
 const info=check?.uid===ref?check.info:undefined
 const sample=info?.sample
 const pending=!!ref&&!info&&!check?.error
 const unavailable=engineProblem||bank?.error||(!bank?'正在检测本机音色…':!bank.engines?.some(e=>e.id===engine)?'本机 Qwen3-TTS 未就绪，请刷新工作台。':'')
 const cloneReason=unavailable||(!ref?'请先上传或选择样声。':check?.error||info?.sampleError||
    (!sample?'正在本机选择片段并识别原文…':fidelity&&!prompt.trim()?'请填写选中片段的样声原文。':''))
 const reason=!text.trim()?'请输入需要朗读的台词。':unavailable||(cast?
   (cast.length>12?'一次最多 12 人合读。':!groupKey(cast)?'请为每个合读角色选择可用音色。':''):
   !selected?'请先生成克隆音，或选择已有音色。':check?.error||(pending?'正在检查样声…':''))

 function edit(value:string){write(value);sessionStorage.setItem(draft,value)}
 function choose(uid:string){
  trim(undefined);selectRef(uid);chooseClone('');checked(undefined);setPrompt('');report('');scan(i=>i+1)
 }
 function switchRole(r:string){
  assign(undefined)
  methodSet('control');setRole(r);choose(localStorage.getItem('dir-cast-'+key+'-'+r)||'')
  chooseClone(localStorage.getItem('dir-cast-'+key+'-'+r+'-clone')||'')
 }
 function recover(job:Common['jobs'][number]){
  const uid=job.referenceId||source.find(a=>a.path===job.reference)?.id||''
  edit(job.text);choose(uid)
  if(selected?.referenceId===uid)chooseClone(selected.id)
  report(job.reference&&!uid?'已恢复台词，原样声已不在素材库。':'已恢复台词与参考设置，未提交。')
 }
 function saveVoice(v:Clone){
  if(v.engine!=='qwen'){report('该音色来自旧版，请用授权样声重新建立 Qwen 音色。');return}
  const prefix='dir-cast-'+key+'-'+v.role
  localStorage.setItem(prefix,v.referenceId)
  localStorage.setItem(prefix+'-engine',engine)
  localStorage.setItem(prefix+'-clone',v.id)
  setBank(old=>({...old,voices:[v,...(old?.voices||[]).filter(x=>x.id!==v.id)]}))
  if(role===v.role){selectRef(v.referenceId);chooseClone(v.id);detectVoice(v)}
 }
 useEffect(()=>{
  let active=true
  const load=()=>post<Bank>('voiceClones',{key}).then(r=>{
   if(active)setBank(old=>old?.voices.length?old:qwenBank(r))
  }).catch(e=>{if(active)setBank({voices:[],error:String(e)})})
  void load()
  return ()=>{active=false}
 },[key])
 useEffect(()=>{
  const recovered=(e:Event)=>{
   const {ticket,result}=(e as CustomEvent).detail
   if(ticket?.key===key&&ticket.op==='cloneVoice'&&result?.voice)saveVoice(result.voice)
   if(ticket?.key===key&&ticket.op==='speakClone'&&result?.uid)window.dispatchEvent(new Event('dir-job'))
  }
  window.addEventListener('dir-task',recovered)
  return ()=>window.removeEventListener('dir-task',recovered)
 },[key,role])
 useEffect(()=>{
  if(!ref||!analyze){checked(undefined);return}
  let active=true
  checked({uid:ref});setPrompt('')
  post<Check>('voiceAnalyze',{key,reference:ref,sample:true,...(span?{span}:{})}).then(info=>{
   if(active){checked({uid:ref,info});setPrompt(info.sample?.prompt||'')}
  }).catch(e=>{if(active)checked({uid:ref,error:e instanceof Error?e.message:String(e)})})
  return ()=>{active=false}
 },[key,ref,retry,analyze,span])
 async function task(label:string,action:()=>Promise<string>){
  if(busy)return
  wait(label);report('')
  try{report(await action())}catch(e){report(String(e))}finally{wait('')}
 }
 function clone(){
  if(!sample||cloneReason)return
  void task('正在用本机 Qwen 建立音色和试听，首次加载需要几分钟',async()=>{
   const r=await post<{voice:Clone}>('cloneVoice',{key,reference:ref,role,confirmed:true,...(sample?{start:sample.start,end:sample.end,version:sample.version,manual:!!span}:{}),...(demo.trim()?{audition:demo}:{}),prompt,engine,name:title,mode:fidelity?'hifi':'control'})
   saveVoice(r.voice)
   return '已选中克隆音。核对台词后点击「生成配音」。'
  })
 }
 function send(){
  if(reason||busy)return
  if(cast){
   void task('按角色合读',async()=>{
    await post('speakClone',{key,cast,confirmed:true,role,shot:shot?.slateId,text,words})
    window.dispatchEvent(new Event('dir-job'))
    return '已混合为一条候选。请试听后再采用。'
   })
   return
  }
  if(selected){
   void task('正在用本机 Qwen 按台词生成配音，首次加载需要几分钟',async()=>{
    await post('speakClone',{key,cloneId:selected.id,confirmed:true,role,shot:shot?.slateId,text,speed,engine,fit,words})
    window.dispatchEvent(new Event('dir-job'))
    return '配音已回传，请在下方试听后决定是否插入时间轴。'
   })
   return
  }
 }
 return <div className="ds-make ds-voice">
  <div className="qwen-summary">
   <b>{QWEN_NAME}</b><small>{unavailable||'本机合成 · 使用时加载，完成后释放显存'}</small>
  </div>
  {retired&&<small role="status" className="qwen-notice">该角色上次使用的音色已不可用。可重新用授权样声生成 Qwen 音色，历史配音和时间轴保留。</small>}
  {previous?.status==='failed'&&<div className="ds-row"><small>上次未完成 · {previous.text.slice(0,12)}…</small><button disabled={!!busy} onClick={()=>recover(previous)}>恢复台词及参考</button></div>}
  {cast?<div className="ds-info">
   <label>角色<select disabled={!!busy} value={role} onChange={e=>switchRole(e.target.value)}>{roles.map(r=><option key={r}>{r}</option>)}</select></label>
   <small>各角色分别朗读下方同一句台词，沿用各自语速和音调，混合为一条候选。切换到单个角色可设置音色。</small>
   <CastFields cast={cast} set={assign} voices={bank?.voices||[]} label="本镜" busy={!!busy}/>
  </div>:<>
  <div className="ds-kinds qwen-method" role="group" aria-label="克隆方式">
   {([['control','快速克隆'],['hifi','高保真克隆']] as const).map(([id,label])=>
     <button type="button" key={id} disabled={!!busy} aria-pressed={method===id} onClick={()=>{if(id!==method){methodSet(id);chooseClone('');report('')}}}>{label}</button>)}
  </div>
  <small>{fidelity?'高保真模式需要核对样声片段原文。':'快速模式提取音色，无需填写样声原文。'}</small>
  <div className="voice-fields">
   <label>角色<select disabled={!!busy} value={role} onChange={e=>switchRole(e.target.value)}>{roles.map(r=><option key={r}>{r}</option>)}</select></label>
   <label>音色名称<input disabled={!!busy} placeholder="自动命名" value={title} onChange={e=>titleSet(e.target.value)}/></label>
  </div>
  <label>样声 · 素材资产<select disabled={!!busy} value={ref} onChange={e=>choose(e.target.value)}><option value="">选择已关联的样声</option>{source.map(x=><option key={x.id} value={x.id}>{x.type==='video'?'原声 · ':''}{x.name}</option>)}</select></label>
  <div className="ds-flex">
   <button disabled={!!busy} onClick={()=>task('关联样声',async()=>{
    const path=await pick()
    if(!path)return ''
    const r=await post<{items:Linked[]}>('linkMedia',{key,paths:path})
    await c.refreshCatalog()
    const file=r.items.find(x=>x.path.toLowerCase()===path.toLowerCase())
    if(!file||file.type!=='audio')throw Error('请选择音频文件，或从当前镜头选择原声')
    choose(file.id);return '已直连本机样声'
   })}>上传样声</button>
   {currentVideo&&shot&&<button disabled={!!busy||currentVideo.duration-shot.start<5} onClick={()=>{
    choose(currentVideo.id);chooseSpan(shot.start,Math.min(currentVideo.duration,shot.start+Math.min(15,Math.max(5,shot.duration))))
   }}>从本镜原声选段</button>}
   {audioAssets.length>0&&<select aria-label="从项目引用库关联" value="" disabled={!!busy} onChange={e=>{
    const asset=e.target.value
    if(asset)void task('关联声音',async()=>{
     const d=await post<{uid:string}>('projectLink',{key,asset,reference:true})
     await c.refreshCatalog();choose(d.uid);return '已关联现有项目资产'
    })
   }}><option value="">从引用库选择声音</option>{audioAssets.map(x=><option key={x.id} value={x.id}>{x.display_name||x.id}</option>)}</select>}
   {ref&&<button disabled={!!busy} onClick={()=>scan(i=>i+1)}>重新检查</button>}
  </div>
  {ref&&!fromVideo&&<audio aria-label="样声试听" controls preload="metadata" src={'/dir/listen/'+key+'/'+ref}/>}
  {ref&&analyze&&<small role="status">{check?.error||(!info?'正在本机读取样声…':'✓ 已读取 '+info.seconds+' 秒'+(info.truncated?'（前 90 秒）':'')+(sample?' · 选段 '+(sample.start/24000).toFixed(2)+'–'+(sample.end/24000).toFixed(2)+' 秒':' · 检测到 '+info.pauses+' 处停顿'+(info.pauseMs?' · 典型停顿 '+info.pauseMs+' ms':'')))}</small>}
  {ref&&<>{sample?<TrimVoice key={ref+':'+retry} s={sample} uid={ref} project={key} apply={chooseSpan} reset={()=>chooseSpan()} busy={!!busy}/>:!pending&&<TrimVoice key={ref+':'+retry} s={{start:span?.[0]||0,end:span?.[1]||120000,prompt:'',version:''}} uid={ref} project={key} apply={chooseSpan} reset={()=>chooseSpan()} busy={!!busy}/>}</>}
  {fidelity&&sample&&<details key={ref+retry} open={!sample.prompt}>
   <summary>校对样声原文 · 仅用于克隆</summary>
   <textarea aria-label="样声原文" maxLength={500} disabled={!!busy} value={prompt} onChange={e=>setPrompt(e.target.value)} placeholder="请填写所选片段的实际原话"/>
  </details>}
  {bank?.engines&&<details className="ds-extra"><summary>克隆试听文案 · 可选</summary>
   <textarea aria-label="克隆试听文案" disabled={!!busy} maxLength={100} value={demo} placeholder="留空使用标准试听句，不影响配音台词" onChange={e=>writeDemo(e.target.value)}/>
   <button disabled={!!busy||!text.trim()} onClick={()=>requestLine('demo')}>Agent 编写试听句</button>
   <button disabled={!!busy||!text.trim()} onClick={()=>writeDemo(text.trim().slice(0,100))}>使用当前台词</button>
  </details>}
  <div className="voice-action">
   <button className="ds-primary" disabled={!!busy||!!cloneReason} onClick={clone}>生成克隆音</button>
   <small>{cloneReason===check?.error?'':cloneReason||'点击即确认样声为本人或已获授权。仅在本机生成试听。'}</small>
  </div>
  <div className="voice-fields voice-pick">
   <label>配音音色<select aria-label="配音音色" disabled={!!busy} value={selected?.id||''} onChange={e=>{
    const v=bank?.voices.find(x=>x.id===e.target.value)
    if(v&&v.referenceId!==ref)choose(v.referenceId)
    if(v)detectVoice(v)
    chooseClone(v?.id||'');report('')
   }}><option value="">选择已有克隆音</option>{bank?.voices.map(v=><option key={v.id} value={v.id}>{v.name}</option>)}</select></label>
   <label>语速<select disabled={!!busy} value={speed} onChange={e=>setSpeed(Number(e.target.value))}>{Array.from(new Set([.7,.8,.9,.95,1,1.05,1.1,1.2,1.3,speed])).sort((a,b)=>a-b).map(s=><option key={s} value={s}>{s}×</option>)}</select></label>
  </div>
  {shot&&<label className="voice-fit"><input type="checkbox" checked={fit} onChange={e=>fitSet(e.target.checked)}/>匹配镜长 · 超时时最多再提速 15%，保留完整台词</label>}
  {bank?.engines&&<VoiceControl key={role} c={c} role={role} bank={bank} update={d=>setBank(v=>v?{...v,...d}:v)} speed={speed} fit={fit} read={p=>{setSpeed(p.speed);fitSet(p.fit)}} words={words} change={setWords}/>}
  {bank?.engines&&<details><summary>Agent 演绎建议</summary>
   <button disabled={!!busy||!text.trim()} onClick={()=>{
    if(!confirm('只发送台词、角色、镜头和分镜文字给已连接 Agent，可能消耗 Agent 额度。继续吗？'))return
    void task('分析台词',async()=>{const r=await post<{text:string}>('voiceDirection',{key,text,shot:shot?.slateId,role,confirmed:true});advise(r.text);return '建议仅供选择，不改变台词。'})
   }}>Agent 分析演绎</button>
   {guide&&<><p>{guide}</p>
    {guide.split('\n').some(s=>s.includes('='))&&<button onClick={()=>{const updated=[words,...guide.split('\n').filter(s=>s.includes('='))].filter(Boolean).join('\n');learn(updated);localStorage.setItem('voice-words-'+key,updated)}}>补充读音词典</button>}</>}
  </details>}
  {selected&&<><small>克隆音试听 · {selected.name}</small><audio controls preload="none" aria-label="克隆音试听" src={'/dir/listen/'+key+'/clone-'+selected.id}/></>}
  </>}
  <label>台词<textarea rows={4} disabled={!!busy} placeholder="只输入需要朗读的台词" value={text} onChange={e=>edit(e.target.value)}/></label>
  {bank?.engines&&<div className="ds-flex"><button disabled={!!busy||!text.trim()} onClick={()=>requestLine('line')}>Agent 优化台词</button>
   {suggestion&&<><p>{suggestion}</p><button onClick={()=>{edit(suggestion);suggest('')}}>采用建议</button><button onClick={()=>suggest('')}>保留原文</button></>}
  </div>}
  <div className="ds-flex">
   {shot&&playhead!=null&&<button disabled={!!busy||!!reason||c.busy||shot.locked} title={'从第 '+playhead+' 帧开始，整段放不下则仅保留候选'} onClick={free}>生成并放至播放头</button>}
   <button className="ds-primary" disabled={!!busy||!!reason} onClick={send}>生成配音</button>
   <button disabled={!!busy} onClick={()=>{
    if(cast){
     if(!groupKey(cast)){report('请选齐所有合读音色。');return}
     for(const member of cast){
      const v=bank?.voices.find(v=>v.id===member.cloneId)
      if(!v)continue
      const k='dir-cast-'+key+'-'+member.role
      localStorage.setItem(k+'-clone',v.id);localStorage.setItem(k,v.referenceId);localStorage.setItem(k+'-engine',engine)
     }
     report('各合读角色音色已保存。');return
    }
    localStorage.setItem(identity+'-clone',selected?.id||'')
    localStorage.setItem(identity+'-engine',engine)
    localStorage.setItem(identity,ref);report('已保存本角色设置')
   }}>记住本角色设置</button>
  </div>
  <small>{busy||reason||'只朗读台词框中的文字，生成后先回传为候选。'}</small>
  {bank&&<Batch c={c} jobs={jobs} role={role} index={index} text={text} words={words} fit={fit} speed={speed} busy={!!busy} task={task} voices={bank.voices} ensemble={cast} selected={cast?undefined:selected}/>}
  {busy&&<progress/>}{message&&<output>{message}</output>}
  {jobs.filter(j=>j.kind==='voice'&&j.status!=='ready').slice(0,4).map(j=><details key={j.job}><summary>{j.status==='failed'?'历史失败记录':j.error||'等待回传'} · {j.text.slice(0,23)}</summary>{j.status==='failed'&&<><p>{j.error}</p><button disabled={!!busy} onClick={()=>recover(j)}>仅恢复到输入框</button></>}{j.folder}</details>)}
 </div>
}
