import {useEffect,useState} from 'react'
import {lineStatus,lineLabels,groupKey,groupBindings,type Member} from './editHelpers'
import {post} from './Direction'
import type {Settings} from './VoiceControl'
import type {Common} from './GenerateDesk'
export type Voice={favorite?:boolean,tags?:string[],id:string,name:string,referenceId:string,role:string,engine?:string,mode?:string,style?:string}
export type Bank=Settings&{retired?:number,shared?:Voice[],archived?:Voice[],voices:Voice[],error?:string,busy?:boolean,engines?:{id:string,name:string,error:string}[]}
export const QWEN_NAME='Qwen3-TTS 1.7B Base'
export function qwenBank(bank:Bank):Bank{
 const allowed=(v:Voice)=>v.engine==='qwen'&&(v.mode==='control'||v.mode==='hifi')
 const voices=(bank.voices||[]).filter(allowed)
 return {...bank,voices,retired:(bank.retired||0)+(bank.voices?.length||0)-voices.length,
   archived:bank.archived?.filter(allowed),shared:bank.shared?.filter(allowed),
   engines:bank.engines?.filter(e=>e.id==='qwen')}
}
export type Segment={text:string,spoken:string,score?:number|null,start:number,end:number,issues:string[],asr?:string}
export function VoiceLibrary({c,index,open,jobs}:Common&{open:()=>void}){
 const [bank,set]=useState<Bank>(),[query,search]=useState(''),[error,fail]=useState('')
 const shot=c.plan?.shots[index]
 const role=shot?.voiceRole||shot?.caption?.match(/^([^：:]{1,15})[：:]/)?.[1]||'旁白'
 useEffect(()=>{let alive=true
  post<Bank>('voiceClones',{key:c.key}).then(v=>{if(alive)set(qwenBank(v))}).catch(e=>fail(String(e)))
  return ()=>{alive=false}
 },[c.key])
 const [busy,pending]=useState(false),[favorite,only]=useState(false),[choice,recommend]=useState<{id:string,why:string}>()
 async function suggest(){
  if(!confirm('只发送角色、最多 120 字台词和可选音色的角色标签给已连接 Agent。可能使用 Agent 额度，不会发送录音。继续吗？'))return
  pending(true);fail('')
  try{recommend(await post('recommendVoice',{key:c.key,confirmed:true,role,text:shot?.speech||shot?.caption||''}))}
  catch(e){fail(String(e))}finally{pending(false)}
 }
 async function manage(action:string,v:Voice){
  const name=action==='rename'?prompt('音色名称',v.name)?.trim():undefined
  if(action==='rename'&&!name)return
  const tags=action==='tags'?prompt('输入音色标签，用逗号分隔',v.tags?.join('，')||''):v.tags?.join('，')
  if(tags===null)return
  const ask:Record<string,string>={share:'将授权音色加入本机共享库？仅保存试听与原样声链接，其他项目需手动引入。',import:'将授权音色及其原文件链接加入当前项目？',removeShared:'移出共享库？已引入的项目不变。',archive:'归档这个音色？已生成的配音不受影响。'}
  if(ask[action]&&!confirm(ask[action]))return
  pending(true);fail('')
  try{
   await post('voiceDesk',{key:c.key,action:['tags','favorite'].includes(action)?'metadata':action,id:v.id,confirmed:true,name,tags,favorite:action==='favorite'?!v.favorite:v.favorite})
   set(qwenBank(await post<Bank>('voiceClones',{key:c.key})))
   if(action==='import')await c.refreshCatalog()
  }catch(e){fail(String(e))}finally{pending(false)}
 }
 function cast(v:Voice){
  const id='dir-cast-'+c.key+'-'+role
  localStorage.setItem(id,v.referenceId)
  localStorage.setItem(id+'-engine','qwen')
  localStorage.setItem(id+'-clone',v.id)
  open()
 }
 return <article className="ds-card voice-library">
  <div className="ds-flex"><h2>项目音色库</h2><button className="ds-primary" onClick={open}>制作新音色</button>
   <input placeholder="搜索角色、音色或标签" value={query} onChange={e=>search(e.target.value)}/>
   <button aria-pressed={favorite} onClick={()=>only(!favorite)}>仅收藏</button>
   <button onClick={suggest} disabled={!bank?.voices.length||busy}>Agent 推荐音色</button></div>
  <p>当前角色 · {role}　选用音色后回到配音台，原片与时间轴保持不变。</p>
  <div className="ds-flex">{bank?.engines?.map(e=><small key={e.id}>{e.name} · {e.error||'本地就绪'}</small>)}</div>
  {error&&<output>{error}</output>}
  {choice&&<output>推荐 {bank?.voices.find(v=>v.id===choice.id)?.name} · {choice.why} · 仅按标签，不代表试听结论。</output>}
  <div className="ds-media-grid">{bank?.voices.filter(v=>(!favorite||v.favorite)&&(v.name+v.role+(v.tags||[]).join(' ')).toLowerCase().includes(query.toLowerCase())).map(v=><article key={v.id}>
   <b>{choice?.id===v.id?'推荐 · ':''}{v.name}</b><small>{v.tags?.join(' / ')}</small><small>{v.role} · {QWEN_NAME} · {v.mode==='control'?'快速克隆':'高保真'}</small>
   <audio controls preload="none" src={'/dir/listen/'+c.key+'/clone-'+v.id}/>
   <small>已生成 {jobs.filter(j=>j.cloneId===v.id).length} 条候选</small>
   <button disabled={busy} onClick={()=>cast(v)}>用于{role}</button>
   <div className="ds-flex"><button disabled={busy} onClick={()=>manage('rename',v)}>改名</button>
   <button disabled={busy} onClick={()=>manage('tags',v)}>编辑标签</button>
   <button disabled={busy} aria-pressed={!!v.favorite} onClick={()=>manage('favorite',v)}>{v.favorite?'取消收藏':'收藏'}</button>
   <button disabled={busy} onClick={()=>manage('share',v)}>共享至本机</button>
   <button disabled={busy} onClick={()=>manage('archive',v)}>归档</button></div>
  </article>)}</div>
  {bank&&!bank.voices.length&&<p>尚无 Qwen 音色。上传授权样声即可建立本机音色。</p>}
  {!!bank?.retired&&<p>本项目另有 {bank.retired} 个旧版音色。已生成的录音可继续使用，新配音请选用 Qwen 音色。</p>}
  <details className="ds-extra"><summary>本机共享音色 · {bank?.shared?.length||0}</summary>
   {!bank?.shared?.length&&<small>在上方点击「共享至本机」后可跨项目复用。</small>}
   {bank?.shared?.filter(v=>(v.name+v.role).includes(query)).map(v=><div key={v.id} className="ds-flex"><b>{v.name}</b><small>{v.role} · {QWEN_NAME}</small>
    <button disabled={busy} onClick={()=>manage('import',v)}>引入项目</button>
    <button disabled={busy} onClick={()=>manage('removeShared',v)}>移出共享库</button></div>)}
  </details>
  {!!bank?.archived?.length&&<details className="ds-extra"><summary>已归档 · {bank.archived.length}</summary>
   {bank.archived.map(v=><div key={v.id} className="ds-flex"><span>{v.name}</span><button disabled={busy} onClick={()=>manage('restore',v)}>恢复音色</button></div>)}
  </details>}
 </article>
}

export function CastFields({cast,voices,set,busy,label}:{cast:Member[],voices:Voice[],set:(next:Member[])=>void,busy:boolean,label:string}){
 return <div className="voice-fields">{cast.map(({role,cloneId},i)=><label key={role}>{role} · 合读音色
  <select aria-label={label+' '+role+' 合读音色'} value={cloneId} disabled={busy} onChange={e=>set(cast.map((m,j)=>i===j?{...m,cloneId:e.target.value}:m))}>
   <option value="">选择已授权音色</option>{voices.map(v=><option key={v.id} value={v.id}>{v.name} · {QWEN_NAME}</option>)}
  </select></label>)}</div>
}
type Line={cast?:Member[],locked:boolean,shot:string,id:string,text:string,role:string,cloneId:string,use:boolean,style:string}
export function Batch({c,index,jobs,role,voices,selected,ensemble,text,words,speed,fit,busy,task}:Common&{role:string,ensemble?:Member[],
 voices:Voice[],selected?:Voice,text:string,words:string,speed:number,fit:boolean,busy:boolean,task:(label:string,action:()=>Promise<string>)=>Promise<void>}){
 const [query,find]=useState(''),[place,insert]=useState(false),[actor,only]=useState('')
 const [revision,readCut]=useState('')
 const [lines,update]=useState<Line[]>([]),[versions,setVersions]=useState(1),[running,setRunning]=useState(false),[status,notify]=useState('')
 async function stop(){
  try{await post('voiceDesk',{key:c.key,action:'stop'});notify('已请求中止，等待当前句完成。')}
  catch(e){notify(String(e))}
 }
 function state(l:Line){return lineStatus(jobs,l.shot,l.text,l.role,l.cloneId,'')}
 function select(by:string){
  update(old=>old.map(l=>({...l,use:!l.locked&&!!l.cloneId&&!!l.text.trim()&&(by==='all'||by==='role'&&l.role===role||by==='new'&&state(l)!=='ready'||by===state(l))})))
 }
 function prepare(){
  readCut(c.rev);only('');find('')
  const current=role
  update((c.plan?.shots||[]).map((s,i)=>{
   const match=s.caption.match(/^([^：:]{1,15})[：:]\s*(.+)$/)
   const original=s.voiceRole||match?.[1]||'旁白'
   const cast=i===index&&ensemble?ensemble:groupBindings(c.key,original,voices)
   const role=cast?original:i===index&&selected?current:original
   const draft=sessionStorage.getItem('dir-lines-'+c.key+'-'+(s.slateId||s.id))
   const t=i===index?text:draft??s.speech??match?.[2]??s.caption
   const saved=localStorage.getItem('dir-cast-'+c.key+'-'+role+'-clone')
   const v=i===index&&selected?selected:voices.find(v=>v.id===saved)||voices.find(v=>v.role===role)
   const cloneId=cast?groupKey(cast):v?.id||''
   return {id:s.id,locked:!!s.locked,shot:s.slateId,role,cast,cloneId,text:t,use:!s.locked&&!!t.trim()&&!!cloneId,style:''}
  }))
 }
 function change(i:number,value:Partial<Line>){update(old=>old.map((l,j)=>i===j?{...l,...value}:l))}
 const chosen=lines.filter(l=>l.use)
 return <details className="voice-batch"><summary>按分镜批量配音 · {c.plan?.shots.length||0} 镜</summary>
  <button disabled={busy} onClick={prepare}>{lines.length?'重读分镜':'读取台词与角色'}</button>
  <small> 默认跳过锁定镜头和未分配音色的镜头，只生成候选。</small>
  {!!lines.length&&<div className="ds-flex"><button disabled={busy} onClick={()=>select('all')}>全选可用</button>
   <button disabled={busy} onClick={()=>select('missing')}>仅选未生成</button>
   <button disabled={busy} onClick={()=>select('modified')}>仅选修改项</button>
   <button disabled={busy} onClick={()=>select('role')}>仅{role}</button>
   <button disabled={busy} onClick={()=>select('none')}>取消勾选</button>
   <label>每句版本<select disabled={busy} value={versions} onChange={e=>setVersions(+e.target.value)}>{[1,2,3].map(x=><option key={x}>{x}</option>)}</select></label></div>}
  {!!lines.length&&<><input aria-label="搜索分镜台词" placeholder="搜索镜号、角色、台词" value={query} onChange={e=>find(e.target.value)}/>
   <label>角色筛选<select value={actor} onChange={e=>only(e.target.value)}><option value="">全部角色</option>{Array.from(new Set(lines.map(l=>l.role))).map(v=><option key={v}>{v}</option>)}</select></label>
   <small>批量配音沿用各角色保存的语速、音调、停顿与响度。</small>
   {revision!==c.rev&&<small>剪辑已更新，请先重读分镜。</small>}
   <label><input type="checkbox" checked={place} disabled={busy} onChange={e=>insert(e.target.checked)}/>生成后将每句首个成功版本放入 A1 空位</label>
   <small>搜索不改变已勾选的范围。A1 已占用、镜头锁定或超长时仅保留候选。</small></>}
  {lines.map((l,i)=><section key={l.shot} hidden={!!actor&&actor!==l.role||!(l.id+l.role+l.text).toLowerCase().includes(query.toLowerCase())}>
   <label><input type="checkbox" checked={l.use} disabled={busy||l.locked} onChange={e=>change(i,{use:e.target.checked})}/>{l.id} · {l.role}{l.locked?' · 已锁定':' · '+lineLabels[state(l)]}</label>
   {l.cast?<CastFields cast={l.cast} label={l.id} voices={voices} busy={busy||l.locked} set={cast=>change(i,{cast,cloneId:groupKey(cast)})}/>:<select aria-label={l.id+' 音色'} value={l.cloneId} disabled={busy||l.locked} onChange={e=>change(i,{cloneId:e.target.value})}><option value="">请选音色</option>{voices.map(v=><option key={v.id} value={v.id}>{v.name} · {QWEN_NAME}</option>)}</select>}
   <textarea aria-label={l.id+' 台词'} value={l.text} disabled={busy||l.locked} onChange={e=>change(i,{text:e.target.value})}/>
  </section>)}
  {!!lines.length&&<button disabled={busy||revision!==c.rev||!chosen.length||chosen.some(l=>!l.cloneId||!l.text.trim())} onClick={()=>task('分镜配音',async()=>{
   if(place&&!confirm('为勾选的台词生成候选，并把每句首个成功版本排入本项目工作台的 A1 空位？'))return '未提交。'
   setRunning(true);notify('')
   try{
   const res=await post<{results:{job?:string,shot:string,error?:string}[],remaining?:string[],stopped?:boolean}>('voiceBatch',{key:c.key,rev:revision,confirmed:true,versions,rows:chosen.map(l=>({text:l.text,role:l.role,cast:l.cast,cloneId:l.cast?undefined:l.cloneId,shot:l.shot,engine:'qwen',...(!l.cast&&l.role===role?{speed,fit}:{})})),words})
   window.dispatchEvent(new Event('dir-job'))
   update(old=>old.map(l=>({...l,use:!!res.remaining?.includes(l.shot)||res.results.some(r=>r.shot===l.shot&&!!r.error)})))
   if(place&&!res.stopped){
    const jobs=chosen.map(l=>res.results.find(x=>x.shot===l.shot&&!x.error&&x.job)?.job).filter(Boolean)
    if(jobs.length)c.send('placeBatch',{confirmed:true,jobs})
   }
   const failed=res.results.filter(r=>r.error)
   return (res.stopped?'批次已中止，剩余条目已勾选。':'')+'已生成 '+(res.results.length-failed.length)+' 条。'+failed.map(f=>lines.find(l=>l.shot===f.shot)?.id+' · '+f.error).join(' / ')
   }finally{setRunning(false)}
  })}>批量生成 {chosen.length*versions} 条</button>}
  {running&&<><button onClick={stop}>当前句后中止</button><small>{status}</small></>}
 </details>
}

export function ReviewLines({job,project}:{job:Common['jobs'][number],project:string}){
 const [busy,set]=useState(false),[message,tell]=useState(''),[words,correct]=useState(job.words||'')
 if(!job.segments?.length)return null
 const srtTime=(s:number)=>new Date(Math.round(s*1000)).toISOString().slice(11,23).replace('.',',')
 const srt=job.segments.map((s,i)=>(i+1)+'\n'+srtTime(s.start)+' --> '+srtTime(s.end)+'\n'+s.text.trim()).join('\n\n')
 async function repair(i:number){
  set(true)
  try{
   await post('speakClone',{key:project,confirmed:true,shot:job.shot,role:job.role,cloneId:job.cloneId,
    text:job.text,speed:job.speed,engine:'qwen',words,repair:job.job,sentence:i})
   window.dispatchEvent(new Event('dir-job'));tell('已生成返修版，原版本保留。')
  }catch(e){tell(String(e))}finally{set(false)}
 }
 return <details className="voice-review"><summary>逐句核对 · {job.segments.filter(s=>s.score!==100).length} 句待复听</summary>
  <small>识别差异仅作提示。字幕按本条音频从零计时。</small>
  <a download={job.job+'.srt'} href={'data:text/plain;charset=utf-8,'+encodeURIComponent('\uFEFF'+srt)}>保存字幕 SRT</a>
  <textarea aria-label="返修读音词典" value={words} onChange={e=>correct(e.target.value)} placeholder="原词=读法"/>
  {job.segments.map((s,i)=><section key={i}>
    <b>{s.start.toFixed(2)}–{s.end.toFixed(2)}s · {s.text}</b>
    <small>{s.score==null?'转写未完成':'文字匹配 '+s.score+'% · '+(s.asr||'未识别')}</small>
    <small>{s.issues?.join(' / ')}</small>
    {job.engine==='qwen'?<button disabled={busy} onClick={()=>repair(i)}>仅重做第 {i+1} 句</button>:<small>历史候选保留试听。需要返修时，请用 Qwen 重新配音。</small>}
  </section>)}
  <output>{busy?'正在返修…':message}</output>
 </details>
}
