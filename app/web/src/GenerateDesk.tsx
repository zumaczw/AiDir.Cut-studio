import {tc} from './Lanes'
import {Effort} from './Effort'
import {Language} from './EditorialTools'
import {ReviewLines,type Segment} from './VoiceLibrary'
import {Narration} from './Narration'
import {useEffect,useRef,useState} from 'react'
import {pick,post} from './Direction'
import type {State,Linked} from './director_workspace/LocalCut'
import type {ProjectAsset} from './api/types'

const kinds=['image','video','voice','music','sfx'] as const
type Kind=typeof kinds[number]
const labels={image:'图片',video:'视频',voice:'配音',music:'音乐',sfx:'音效'}
export type Caps={models?:Record<Kind,{id:string,price:number|null,reference:boolean}[]>,decisions:string,kinds:Record<Kind,string>}
type Job={castKey?:string,cloneId?:string,engine?:string,style?:string,speed?:number,words?:string,segments?:Segment[],role?:string,reference?:string,referenceId?:string,voiceId?:string,direction?:string,job:string,kind:Kind,text:string,status:string,error?:string,uid?:string,folder:string,shot:string}
function useCapabilities(){
 const [state,set]=useState<Caps>()
 useEffect(()=>{post<Caps>('capabilities').then(set).catch(()=>set(undefined))},[])
 return state
}
export function Providers(){
 const state=useCapabilities()
 return <div className="ds-providers"><b>Agent 服务</b><p>导演决策　{state?.decisions||'未检测到安装方'}</p>
 {kinds.map(k=><div key={k}><span>{labels[k]}</span><span>{state?.kinds[k]||'未检测'}</span></div>)}
 <small>外部回传只创建本机请求。已配置的项目服务可在下方另行管理。</small></div>
}
export function useReturns(c:State|null){
 const [jobs,update]=useState<Job[]>([])
 useEffect(()=>{
  if(!c)return
  let stop=false,timer=0,last='',seq=0
  async function load(){
   const request=++seq
   try{
    const r=await post<{jobs:Job[]}>('jobs',{key:c!.key})
    if(stop||request!==seq)return
    update(r.jobs)
    const ids=r.jobs.map(x=>x.uid||'').join(',')
    if(last!==ids){last=ids;await c!.refreshCatalog()}
   }finally{if(!stop&&request===seq)timer=window.setTimeout(()=>void load().catch(()=>{}),6000)}
  }
  const reload=()=>{window.clearTimeout(timer);void load().catch(()=>{})}
  reload()
  window.addEventListener('dir-job',reload)
  return ()=>{stop=true;window.clearTimeout(timer);window.removeEventListener('dir-job',reload)}
 },[c?.key])
 return jobs
}
export type Common={playhead?:number,c:State,index:number,jobs:Job[],projectAssets?:ProjectAsset[]}
function links(c:State){
 return [...new Map<string,Linked>([...(c.plan?.assets||[]),...c.catalog.items].map(a=>[a.id,a])).values()]
}
type MakerProps={initial?:string,initialRole?:string,reference?:string,kind:Kind}&Common
export function Maker(props:MakerProps){
 const state=useCapabilities()
 const shot=props.c.plan?.shots[props.index]
 if(props.kind==='voice')return <Narration {...props} key={props.c.key+':'+(shot?.id||'')} state={state} source={links(props.c).filter(a=>a.type==='audio'||a.type==='video'&&a.id===shot?.assetId)}/>
 return <MediaMaker {...props} state={state}/>
}
function MediaMaker({c,index,jobs,kind,projectAssets=[],initial='',reference='',state}:MakerProps&{state?:Caps}){
 const shot=c.plan?.shots[index]
 const [category,cat]=useState('分镜画面'),[text,write]=useState(initial),[ref,choose]=useState(reference),[note,setNote]=useState('')
 const [busy,wait]=useState(false),[msg,report]=useState('')
 const [neighbors,attach]=useState(false),[draft,setDraft]=useState(''),[seconds,length]=useState(''),[detached,detach]=useState(false)
 const source=links(c).filter(a=>a.type==='image'||a.type==='video')
 const topic=kind==='image'?'画面描述':kind==='video'?'内容、动作与镜头运动':kind==='music'?'配乐要求':'音效要求'
 const hot=state?.kinds[kind]
 const [modelId,pickModel]=useState('')
 const models=state?.models?.[kind]?.filter(m=>(!ref&&!neighbors)||m.reference)||[]
 const model=models.find(m=>m.id===modelId)||models[0]
 async function task(action:()=>Promise<string>){
  wait(true);report('')
  try{report(await action())}catch(e){report(String(e))}finally{wait(false)}
 }
 async function send(){
  if(busy)return
  const direct=hot==='安装方图片服务'
  const active=direct||hot==='已配置适配器'||hot==='通过 Agent 请求 Sound'
  if(!confirm(active?'向所选服务发送本次内容及选中的参考，可能使用相应账户额度。继续吗？':'此服务尚未直连。创建本机待回传任务，暂不调用模型。继续吗？'))return
  await task(async()=>{
   const req={key:c.key,confirmed:true,model:model?.id,quote:model?.price,requestSound:hot==='通过 Agent 请求 Sound',kind,role:category,text:text.trim(),direction:note,reference:ref,shot:detached?'':shot?.slateId,neighbors,rev:c.rev,...(seconds?{seconds:Number(seconds)}:{})}
   if(direct){
    await post('image',{...req,text:[category,text,note].join('\n')})
    await c.refreshCatalog()
    return '图片已回传，可审看后插入时间轴'
   }
   const r=await post<Job&{submitted:boolean}>('mediaJob',req)
   window.dispatchEvent(new Event('dir-job'))
   return r.submitted?'已提交，请在下方查看进度':'已创建请求，尚未生成。任务目录 '+r.folder
  })
 }
 return <div className="ds-make">
  <div className="ds-row"><b>{labels[kind]+'生成'}</b><small>{hot||'正在检测服务'}</small></div>
  {kind==='image'&&<div className="ds-kinds">{['分镜画面','角色造型','场地环境','产品与道具'].map(v=><button key={v} aria-pressed={category===v} onClick={()=>cat(v)}>{v}</button>)}</div>}
  {model&&<label>兼容模型 · 本地报价优先<select value={model.id} onChange={e=>pickModel(e.target.value)}>{models.map(m=><option key={m.id} value={m.id}>{m.id}　{m.price==null?'价格未知':'预计 ¥'+m.price+' / 次'}</option>)}</select></label>}
 <Effort/>
  <label>{topic}<textarea rows={3} placeholder={'填写本次生成要求'} value={text} onChange={e=>write(e.target.value)}/></label>
  {['video','image'].includes(kind)&&<Language c={c} index={index} ip apply={s=>{if(!text.includes(s))write([text,s].filter(Boolean).join('\n'))}}/>}
  {kind==='video'&&shot&&(c.plan?.shots?.length||0)>1&&<label><input type="checkbox" disabled={detached} checked={neighbors} onChange={e=>attach(e.target.checked)}/>把上一镜尾帧和下一镜首帧一并发给视频服务（可用时）</label>}
  {kind!=='image'&&<label>目标秒数<input type="number" min=".1" max="900" step=".1" value={seconds} onChange={e=>length(e.target.value)} placeholder="由服务决定"/></label>}
  <div className="ds-flex">
   <button disabled={busy||(!text.trim()&&!shot)} onClick={()=>{if(confirm('发送本镜文字、创作要求与风格给安装方 Agent 优化提示词？可能使用 Agent 额度，生成仍需另行点击。'))void task(async()=>{
    const r=await post<{text:string}>('promptAssist',{key:c.key,confirmed:true,kind,shot:detached?'':shot?.slateId,note,text})
    setDraft(r.text);return '建议待采用。'
   })}}>Agent 优化提示词</button>
   <button disabled={!text.trim()} onClick={()=>task(async()=>{await navigator.clipboard.writeText(text);return '已复制提示词'})}>复制提示词</button>
   <button disabled={!text.trim()} onClick={()=>task(async()=>{await navigator.clipboard.writeText([labels[kind],!detached&&shot?.id,text,note,seconds&&seconds+' 秒'].filter(Boolean).join('\n'));return '已复制文字任务，不含本机媒体路径。'})}>复制任务指令</button>
   {shot&&<button onClick={()=>{detach(!detached);attach(false)}}>{detached?'重新关联本镜':'解除本镜关联'}</button>}
  </div>
  {draft&&<><textarea aria-label="提示词建议" rows={3} value={draft} onChange={e=>setDraft(e.target.value)}/><button onClick={()=>{write(draft);setDraft('')}}>更新提示词</button></>}
  <label>风格与限制<input value={note} onChange={e=>setNote(e.target.value)}/></label>
  {['video','image'].includes(kind)&&<>
   {projectAssets.some(x=>x.media_type.startsWith('image'))&&<label>从项目引用库关联
    <select value="" disabled={busy} onChange={e=>{
     const asset=e.target.value
     if(asset)void task(async()=>{
      const d=await post<{uid:string}>('projectLink',{key:c.key,asset,reference:true})
      await c.refreshCatalog();choose(d.uid)
      return '已关联现有项目资产'
     })
    }}><option value="">选择项目中的图片</option>
    {projectAssets.filter(x=>x.media_type.startsWith('image')).map(x=><option key={x.id} value={x.id}>{x.display_name||x.id}</option>)}</select></label>}
   <label>参考素材<select value={ref} onChange={e=>choose(e.target.value)}><option value="">不使用参考</option>{source.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
   {kind==='image'&&ref&&<small>本次将发送所选图片的预览图或视频中间帧。</small>}
   <div className="ds-flex"><button disabled={busy} onClick={()=>task(async()=>{
    const path=await pick()
    if(!path)return ''
    const r=await post<{items:Linked[]}>('linkMedia',{key:c.key,paths:path})
    await c.refreshCatalog()
    const file=r.items.find(x=>x.path.toLowerCase()===path.toLowerCase())
    if(!file||file.type==='audio')throw Error('参考媒体类型不符')
    choose(file.id);return '已直连参考文件'
   })}>选择本机参考</button>
   </div>
  </>}
  <button className="ds-primary" disabled={!text.trim()||busy||!state} onClick={send}>{busy?'正在处理…':hot==='等待外部回传'?'创建'+labels[kind]+'回传任务':'生成'+labels[kind]}</button>
  {busy&&<progress/>}{msg&&<output>{msg}</output>}
  {jobs.filter(j=>j.kind===kind&&j.status!=='ready').slice(0,4).map(j=><details key={j.job}><summary>{j.error|| (j.status==='failed'?'执行失败':'等待回传')} · {j.text.slice(0,23)}</summary>{j.folder}</details>)}
 </div>
}
function VoiceSpan({c,job,first,frames,take}:{c:State,job:Job,first:number,frames:number,take:number}){
 const [start,from]=useState(first),[end,to]=useState(first+frames)
 const valid=Number.isInteger(start)&&Number.isInteger(end)&&first<=start&&start+take<=end&&end<=first+frames
 return <details className="ds-extra">
  <summary>手动采用此句</summary>
  <label>替换入点（帧）<input type="number" min={first} max={first+frames-take} value={start} onChange={e=>from(+e.target.value)}/></label>
  <label>替换出点（帧）<input type="number" min={start+take} max={first+frames} value={end} onChange={e=>to(+e.target.value)}/></label>
  <small>{valid?tc(start)+' – '+tc(end)+' · '+take+' 帧，其余留白。':'区间须处于本镜内并容纳完整台词。'}</small>
  <button disabled={!valid||c.busy} onClick={()=>{if(confirm('仅替换 A1 '+tc(start)+' – '+tc(end)+'，区间外的原声保持不变。确认采用？'))c.send('voiceSpan',{start,end,job:job.job,confirmed:true})}}>采用此版本</button>
 </details>
}
export function Returns({c,index,jobs,assets=[],only,playhead}:{assets?:ProjectAsset[],only?:Kind}&Common){
 const v=c.plan?.shots[index]
 const [msg,notify]=useState(''),[matching,setMatching]=useState('')
 async function match(id:string){
  setMatching(id)
  try{
   await post('voiceRetime',{key:c.key,id})
   window.dispatchEvent(new Event('dir-job'))
   notify('已按镜长生成新候选，原版保留。')
  }catch(e){notify(String(e))}finally{setMatching('')}
 }
 const [history,expand]=useState(false),[playing,change]=useState(''),audio=useRef<HTMLAudioElement|null>(null)
 useEffect(()=>()=>audio.current?.pause(),[])
 const adopted=new Set(c.plan?.layers?.map(x=>x.assetId)||[])
 const limit=new Set(jobs.filter((j,i)=>j.kind==='voice'&&j.uid&&j.shot&&jobs.slice(0,i).filter(u=>u.kind==='voice'&&u.shot===j.shot&&u.uid).length>=3&&!adopted.has(j.uid)).map(j=>j.uid))
 function continuity(job:Job){
  audio.current?.pause()
  if(playing===job.job){change('');return}
  const pos=c.plan?.shots.findIndex(v=>v.slateId===job.shot)??-1
  const ids=c.plan?.shots.slice(Math.max(0,pos-1),pos+2).map(x=>x.slateId===job.shot?job.uid:jobs.find(j=>j.kind==='voice'&&j.shot===x.slateId&&j.uid)?.uid).filter(Boolean)||[]
  function next(){
   const id=ids.shift()
   if(!id){change('');return}
   const el=new Audio('/dir/listen/'+c.key+'/'+id)
   audio.current=el;el.onended=next;el.play().catch(()=>{change('');notify('声音不可播放，请核对候选。')})
  }
  change(job.job);next()
 }
 const items=links(c).filter(a=>(!only||history||!limit.has(a.id))&&a.origin==='generated'&&(!only||jobs.some(j=>j.uid===a.id&&j.kind===only)))
 function place(uid:string,role?:string,id=v?.id){
  if(id)c.send('insert',{id,uid,role,full:true})
 }
 return <div className="ds-returns">
 <div className="ds-row"><h2>{only?'已回传候选':'已生成素材'}</h2><small>插入到 {v?.id||'待建时间线'} · 自动寻找空轨</small></div>
 {msg&&<output>{msg}</output>}
 {only==='voice'&&!!limit.size&&<button onClick={()=>expand(!history)}>{history?'仅看每句近三版与已采用版':'显示更早的版本 · '+limit.size}</button>}
 {only==='voice'&&!!c.plan?.voicePending?.length&&<button disabled={c.busy} onClick={()=>{if(confirm('只重试未放入的配音候选，A1 中已有声音会保留。'))c.send('placeBatch',{confirmed:true,jobs:c.plan?.voicePending?.map(x=>x.job)})}}>仅重试未放入的配音</button>}
 {only==='voice'&&c.plan?.voicePending?.map(x=><small key={x.job}>{jobs.find(j=>j.job===x.job)?.text.slice(0,15)} · 保留为候选 · {x.error}</small>)}
 <div className="ds-media-grid">
 {items.map(x=>{
  const job=jobs.find(j=>j.uid===x.id)
  const target=c.plan?.shots.find(t=>t.slateId===job?.shot)
  const pos=c.plan?.shots.findIndex(t=>t.slateId===job?.shot)??-1
  const first=c.plan?.shots.slice(0,pos).reduce((f,t)=>f+Math.round(t.duration*30),0)||0
  const single=target&&job?.kind==='voice'&&c.plan?.layers?.find(l=>l.role==='voice'&&l.track==='A1'&&l.assetId!==x.id&&Math.round(l.start*30)===first&&Math.round(l.duration*30)===Math.floor(x.duration*30+.03))
  return <article key={x.id}>
   {x.type==='video'&&/[\\\\/]generated[\\\\/](?:remotion|motion)[\\\\/]/.test(x.path)?<video controls muted preload="metadata" style={{width:'100%'}} src={'/dir/motion/'+c.key+'/'+x.id}/>:x.type==='audio'?<audio controls preload="none" src={'/dir/listen/'+c.key+'/'+x.id}/>:<img loading="lazy" src={'/dir/frame/'+c.key+'/'+x.id+'/'+Math.floor(15*x.duration)}/>}
   <b>{job?.text.slice(0,32)||x.name}</b><small>{target?.id||'项目'} · {x.duration.toFixed(2)} 秒</small>
   {job?.kind==='voice'&&<><small>{job.role} · {job.engine||'外部'}{target&&x.duration>target.duration+.034?' · 超镜长 '+(x.duration-target.duration).toFixed(2)+' 秒':''}</small>{target&&x.duration>target.duration+.001&&x.duration<=target.duration*1.15&&<button disabled={!!matching} onClick={()=>match(job.job)}>{matching===job.job?'匹配中…':'适配镜长 · 保留原版'}</button>}
    {target&&!target.locked&&<VoiceSpan key={c.rev+job.job} c={c} job={job} first={first} frames={Math.round(target.duration*30)} take={Math.floor(x.duration*30+.03)}/>}
    {target&&single&&<button disabled={c.busy||target.locked} onClick={()=>{if(confirm('只换 '+target.id+' 的 A1 配音素材，保留入点、时长与音量？'))c.send('replaceLine',{uid:x.id,id:target.id,target:single.uid})}}>等长替换 {target.id} 旁白</button>}
    {target&&only==='voice'&&location.search.includes('workspace=edit')&&<button onClick={()=>window.dispatchEvent(new CustomEvent('ds-director-jump',{detail:pos}))}>定位 {target.id}</button>}
    {target&&<button onClick={()=>continuity(job)}>{playing===job.job?'停止连听':'上下句连听'}</button>}
    {playhead!=null&&<button disabled={c.busy} onClick={()=>c.send('placeFree',{uid:x.id,frame:playhead})}>放至播放头 · {playhead} 帧</button>}
    <ReviewLines job={job} project={c.key}/></>}
   {x.type!=='audio'&&v&&<button disabled={c.busy||v.locked} onClick={()=>{if(confirm('只替换当前镜头，保留时长与声音？'))c.send('adjustShot',{id:v.id,assetId:x.id,sourceFrame:0,outFrame:Math.round(v.duration*30)})}}>替换当前镜头</button>}
   <button disabled={!v||v.locked||c.busy} onClick={()=>place(x.id,job?.kind)}>插入时间轴</button>
   {target&&target.id!==v?.id&&<button disabled={c.busy||target.locked} onClick={()=>place(x.id,job?.kind,target.id)}>放回 {target.id}</button>}
  </article>
 })}
 {assets.map(a=><article key={a.id}>
  {a.media_type.startsWith('image')?<img src={a.content_url}/>:a.media_type.startsWith('audio')?<audio controls src={a.content_url}/>:<video controls src={a.content_url}/>}
  <b>{a.display_name||a.media_type}</b><button disabled={!v||v.locked||c.busy} onClick={async()=>{
   try{const d=await post<{uid:string}>('projectLink',{key:c.key,asset:a.id});await c.refreshCatalog();place(d.uid)}
   catch(e){notify(String(e))}
  }}>插入时间轴</button>
 </article>)}
 </div>
 {!items.length&&!assets.length&&<p>生成完成后，候选会同步出现在这里和素材资产中。</p>}
 </div>
}

