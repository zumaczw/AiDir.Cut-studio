import {Guide,steps,post} from '../Direction'
import {Tasks} from '../Tasks'
import {createContext,useContext,useEffect,useState,type ReactNode} from 'react'
export type Shot={captionParts?:{start:number,end:number,text:string,y?:number}[],x?:number,y?:number,gain?:number,startZoom?:number,saturation?:number,framing?:string,motionNote?:string,fxNote?:string,titleNote?:string,voiceRole?:string,speech?:string,pronunciation?:string,fade?:number,rotation?:number,endX?:number,visionReason?:string,decisionSource?:string,visualBrief?:string,text:string,captionDelayFrames?:number,id:string,slateId:string,assetId:string,locked:boolean,start:number,duration:number,captionY:number,zoom:number,scene:string,caption:string,ranking:{id:string,start:number,score:number,warning:string}[]}
type Layer={assetId:string,start:number,duration:number,inSec:number}
export type Insert={sourceId?:string,events?:[number,string][],handled?:number[],uid:string,track:string,role:string,assetId:string,duration:number,start:number,inSec:number,gain?:number}
export type SavedSegment={id:string,volume?:number,clip?:{transform?:{x?:number,y?:number}},keyframes?:unknown[],target:{start:number,duration:number},source?:{start:number,duration:number},text?:string,path?:string}
export type Data={sync?:{rev:string,title:string,path:string,count:number,generation:string},savedDraft?:{title?:string,studio?:boolean,changed?:boolean,branch?:boolean,name:string,token:string,tracks:{name:string,type:string,segments:SavedSegment[]}[]},preview?:boolean,suggestion?:{id:string,assetId:string,start:number,reason:string},legacyDrafts?:string[],rev:string,delivery?:{path:string,tracks:number},versions?:{id:string,date:string,op:string}[],plan?:{canvasSize?:[number,number],variant?:{style:string,note:string},voicePending?:{job:string,error:string}[],pendingAdditions?:{uid:string,frame:number,frames:number,source:number,role:string,error?:string}[],layers?:Insert[],nativeReview?:{mode?:string,visible?:Record<string,number[][]>,draft:string,after:string,frames:number,delay:number,first:number},notes?:Record<string,string>,mix?:Record<string,number>,musicId?:string,voiceId?:string,overlay?:Layer,sfx?:Layer,shots:Shot[],assets:{id:string,path:string,name:string,type:string,duration:number}[]}}
type ProjectTools={baseline:string,openPlayground:()=>void,updatePlan?:(text:string)=>Promise<boolean>}
export type Linked=NonNullable<Data['plan']>['assets'][number]&{origin?:string,tags?:string[]}
export type Catalog={items:Linked[],boards:Record<string,string>,found?:number,skipped?:number,warning?:string}
export type State=Data & ProjectTools & {catalog:Catalog, refreshCatalog:()=>Promise<void>,key:string,busy:boolean,msg:string,send:(op:string,params?:object)=>void}
const Context=createContext<State|null>(null)
export function useCut(){return useContext(Context)}
export function CutProvider({projectId,children,...tools}:{projectId:string,children:ReactNode}&ProjectTools){
 const [catalog,library]=useState<Catalog>({items:[],boards:{}})
 async function refreshCatalog(){
  library(await post<Catalog>('catalog',{key:projectId}))
 }
 useEffect(()=>{if(location.hostname === "127.0.0.1")void refreshCatalog().catch(()=>{})},[projectId])
 useEffect(()=>{
  const mark=(e:Event)=>set(x=>x.rev===(e as CustomEvent<string>).detail?{...x,preview:true}:x)
  window.addEventListener('ds-preview',mark);return ()=>window.removeEventListener('ds-preview',mark)
 },[projectId])
 const [data,set]=useState<Data>({rev:''}),[busy,B]=useState(false),[msg,M]=useState('')
 async function send(op:string,params={}){
  if(busy)return
  B(true);M('')
  try{
   const r=await fetch('/dir/cut',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key:projectId,op,rev:data.rev,...params})})
   const d=await r.json()
   if(!r.ok)throw Error(d.error||'无法读取实拍计划')
   if(op!=='read'&&d.rev!==data.rev&&typeof BroadcastChannel!=='undefined'){
    const bus=new BroadcastChannel('dir-cut-'+projectId)
    bus.postMessage(d.rev);bus.close()
   }
   set(d);M(d.result?.openStatus?d.result.title+' · '+d.result.openStatus+' · '+d.result.path:d.diff?.unreadable?"保存文件已变化，无法直接解析时间线。保留剪映原工程，未推断人工剪点。":d.diff?(d.diff.changed?"检测到差异 · "+d.diff.changes.join(" / ")+(d.diff.materials?" · 素材信息已变更":""):"与交付版本一致 · "+d.diff.tracks+" 轨"):d.native?d.native.status||('剪映播放头约 '+d.native.position+' 秒 · '+(d.plan.shots[d.native.index]?.id||'')):d.result?'草稿已就绪 · '+(d.result.path||d.result.name):op==='inspectDraft'?'已读取剪映保存的时间线':op==='read'||op==='suggest'?'':'工作台已保存')
  }catch(e){M(String(e))}finally{B(false)}
 }
 useEffect(()=>{if(location.hostname === "127.0.0.1"&&/^[a-f0-9]{32}$/.test(projectId))void send('read')},[projectId])
 useEffect(()=>{
  if(typeof BroadcastChannel==='undefined'||location.hostname !== "127.0.0.1"||!projectId)return
  const bus=new BroadcastChannel('dir-cut-'+projectId)
  let pending=false
  function refresh(){if(pending&&!busy){pending=false;void send('read')}}
  bus.onmessage=e=>{if(e.data!==data.rev){pending=true;refresh()}}
  const focus=()=>{pending=true;refresh()}
  window.addEventListener('focus',focus)
  return ()=>{bus.close();window.removeEventListener('focus',focus)}
 },[projectId,data.rev,busy])
 useEffect(()=>{const sync=()=>void send('read');window.addEventListener('dir-refresh',sync);return ()=>window.removeEventListener('dir-refresh',sync)})
 return <Context.Provider value={{...data,...tools,catalog,refreshCatalog,key:projectId,busy,msg,send}}>{children}</Context.Provider>
}
function still(c:State,id:string,start:number){return '/dir/frame/'+c.key+'/'+id+'/'+Math.round(start*30)}
export function DirectorTools({stages,label,index=0}:{stages:number[],label:string,index?:number}){
 const c=useContext(Context)
 const [active,setActive]=useState(-1)
 if(!c||location.hostname !== "127.0.0.1"||(!c.plan&&!stages.includes(0)))return null
 return <div className="dc-inline" onClick={e=>e.stopPropagation()}>
  {stages.map(i=><button type="button" key={i} onClick={()=>setActive(i===active?-1:i)} aria-expanded={i===active}>
    {stages.length===1?label:steps[i]} {active===i?'−':'＋'}
  </button>)}
  {active>=0&&<Guide key={active} c={c} initial={active} fixed={index}/>}
 </div>
}
export function LocalShot({id,embed=false}:{id:string,embed?:boolean}){
 const c=useContext(Context),v=c?.plan?.shots.find(x=>x.slateId===id)
 if(!c||!v)return null
 const asset=(uid:string)=>c.plan?.assets.find(x=>x.id===uid)
 return <div className="cutbox" onClick={e=>e.stopPropagation()}>
 <p>{v.decisionSource||"视觉检索"} · {v.visionReason}</p><strong>{v.id} · {v.caption||v.visualBrief}</strong>　<span title={asset(v.assetId)?.path}>{asset(v.assetId)?.name}　{v.duration}s</span>
 {!embed&&<DirectorTools stages={[3,5,7]} label="镜头创作" index={c.plan?.shots.indexOf(v)}/>}
 <div className="cutstrip">{v.ranking.map(x=><button type="button" key={x.id} title={asset(x.id)?.path} aria-pressed={x.id===v.assetId} disabled={c.busy||v.locked||x.id===v.assetId||x.warning==='源区间重叠'} onClick={()=>c.send('use',{shot:id,uid:x.id})}>
 <img loading="lazy" src={still(c,x.id,(x.id===v.assetId?v.start:x.start)+v.duration/2)}/>{x.id===v.assetId?'已选':x.warning} · {x.score.toFixed(3)}</button>)}</div>
  {!v.locked&&<button disabled={c.busy} onClick={()=>c.send('suggest',{id:v.id})}>推荐未用原片</button>}
 {c.suggestion?.id===v.id&&<div className="decision"><img src={still(c,c.suggestion.assetId,c.suggestion.start+v.duration/2)}/><div>{asset(c.suggestion.assetId)?.name} · {c.suggestion.reason}<button disabled={c.busy} onClick={()=>c.send('adopt',{id:v.id,uid:c.suggestion?.assetId})}>采纳至工作台</button></div></div>}
 <div key={c.rev}><button disabled={c.busy} onClick={()=>c.send('lock',{shot:id})}>{v.locked?'解锁镜头':'锁定镜头'}</button>
 　入点秒 <input aria-label="入点秒" disabled={v.locked} type="number" step="0.033333" defaultValue={v.start}/>　结束缩放 <input aria-label="结束缩放" disabled={v.locked} type="number" step=".01" defaultValue={v.zoom}/> 字幕 Y <input type="number" step=".05" disabled={v.locked} defaultValue={v.captionY}/>
 <button disabled={c.busy||v.locked} onClick={e=>{const fields=e.currentTarget.parentElement!.querySelectorAll('input');c.send('trim',{shot:id,start:fields[0].value,zoom:fields[1].value,y:fields[2].value})}}>应用</button></div>
 <output>{c.busy?'处理中…':c.msg}</output></div>
}
export function LocalOverview({sections}:{sections:Record<number,ReactNode>}){
 return <>{sections[0]}{sections[1]}{sections[3]}{sections[8]}</>
}

export function useLocalClips(){
 const c=useContext(Context)
 return (ids:string[])=>{
  if(!c?.plan||!ids?.length)return null
  const clips=c.plan.shots.filter(v=>ids.includes(v.slateId))
  if(clips.length!==ids.length)return null
  const first=clips[0]
  return {file:c.plan.assets.find(a=>a.id===first.assetId)?.name,start:first.start,zoom:first.zoom,image:still(c,first.assetId,first.start+first.duration/2),length:clips.reduce((t,v)=>t+v.duration,0).toFixed(1)+' 秒',locked:clips.every(v=>v.locked)}
 }
}

export function Timeline({c,tab}:{c:State,tab:number}){
 const s=c.plan!
 const total=s.shots.reduce((a,b)=>a+b.duration,0)
 const asset=(id?:string)=>s.assets.find(a=>a.id===id)
 const bars=(label:string,items:{label:string,start:number,duration:number}[])=><div className="track" key={label}><b>{label}</b><div>{items.map((x,i)=><span key={i} title={x.label+' · '+x.start.toFixed(2)+'s'} style={{left:100*x.start/total+'%',width:100*x.duration/total+'%'}}>{x.label}</span>)}</div></div>
 const options=(kind:string)=>[<option value="" key="">关闭</option>,...s.assets.filter(a=>a.type===kind).map(a=><option key={a.id} value={a.id}>{a.name}</option>)]
 const num=(key:string,value:number)=><input name={key} type="number" step="any" min="0" required defaultValue={value}/>
 const starts=s.shots.map((_,i)=>s.shots.slice(0,i).reduce((a,b)=>a+b.duration,0))
 const lanes=[['overlay','V2 叠画'],['sfx','A2 音效']] as const
 const audio=[['voiceId','A1 旁白'],['musicId','A3 配乐']] as const
 return <div className="timeline">
 {tab===4&&<div className="targeted"><Tasks projectId={c.key} refresh={()=>c.send("read")}/></div>} 
 {tab===0&&<div className="timeline-body">
 {bars('V1 主画面',s.shots.map((v,i)=>({label:v.id,duration:v.duration,start:starts[i]})))}
 {lanes.map(([k,t])=>bars(t,s[k]?[{...s[k],label:asset(s[k].assetId)?.name||t}]:[]))}
 {audio.map(([k,t])=>bars(t,s[k]?[{label:asset(s[k])?.name||t,start:0,duration:Math.min(total,asset(s[k])?.duration||0)}]:[]))}
 {bars('T 字幕',s.shots.map((v,i)=>({label:v.caption,duration:v.caption?v.duration-(v.captionDelayFrames||0)/30:0,start:starts[i]+(v.captionDelayFrames||0)/30})))}
 <form onSubmit={e=>{
 e.preventDefault();const f=new FormData(e.currentTarget)
 const layer=(k:string)=>f.get(k)?{assetId:f.get(k),start:f.get(k+'start'),duration:f.get(k+'duration'),inSec:f.get(k+'inSec')}:null
 c.send('timeline',{overlay:layer('overlay'),sfx:layer('sfx'),musicId:f.get('musicId'),voiceId:f.get('voiceId'),mix:Object.fromEntries(['music','fx','inSec','outSec'].map(k=>[k,f.get(k)])),shots:s.shots.filter(v=>!v.locked).map(v=>({id:v.id,duration:f.get(v.id+'dur'),delay:f.get(v.id+'delay')})).filter(x=>{const v=s.shots.find(y=>y.id===x.id)!;return Number(x.duration)!==v.duration||Number(x.delay)!==(v.captionDelayFrames||0)})})
 }}>
 <details><summary>镜长与字幕 · 30 fps</summary>{s.shots.map(v=><fieldset key={v.id} disabled={v.locked}>{v.id}　时长秒 {num(v.id+'dur',v.duration)} 字幕延后帧 {num(v.id+'delay',v.captionDelayFrames||0)}</fieldset>)}</details>
 {lanes.map(([k,t])=><details key={k}><summary>{t}</summary><select name={k} defaultValue={s[k]?.assetId||''}>{options(k==='overlay'?'video':'audio')}</select><br/>起点 {num(k+'start',s[k]?.start||0)} 长度 {num(k+'duration',s[k]?.duration||1)} 源入点 {num(k+'inSec',s[k]?.inSec||0)}</details>)}
 <details><summary>旁白、配乐与混音</summary>{audio.map(([k,t])=><div key={k}>{t} <select name={k} defaultValue={s[k]||''}>{options('audio')}</select></div>)}
 {Object.entries({music:'配乐 %',fx:'音效 %',inSec:'淡入秒',outSec:'淡出秒'}).map(([k,t])=><label key={k}>{t}{num(k,s.mix?.[k]??(k==='music'?50:k==='fx'?100:0))}</label>)}</details>
 <button disabled={c.busy}>保存多轨精剪</button></form></div>}
 {tab===1&&s.shots.map(v=><div className="decision" key={v.id}><img src={still(c,v.assetId,v.start+v.duration/2)}/><div><b>{v.id} · {v.decisionSource||'本机检索'} · {v.caption}</b><br/>{v.visionReason||v.text}</div></div>)}
 {tab===2&&s.assets.map(a=><div className="decision" key={a.id} title={a.path}>{a.type==='video'&&<img loading="lazy" src={still(c,a.id,.5)}/>}<div><b>{a.name}</b> · {a.duration.toFixed(1)}s<br/><small>{a.path}</small><br/>{s.notes?.[a.id]} {s.shots.filter(v=>v.assetId===a.id).map(v=>v.id).join(' ')}</div></div>)}
 {tab===3&&<>{s.nativeReview&&<p>已核验导出　{s.nativeReview.after}</p>}<p>{c.delivery?.path}</p>
 {c.legacyDrafts?.map(name=><div key={name}>{name} <button disabled={c.busy} onClick={()=>c.send("oldCompare",{name})}>核对旧草稿</button></div>)}{c.versions?.map(x=><div key={x.id}>{x.date} · {({insert:"插入空轨",moveLayer:"移动片段",reorder:"镜头重排",ripple:"波纹修剪",removeLayer:"移除片段",useGraphic:"采用包装",captions:"字幕调整",register:"登记素材",importLinks:"扩充选片范围",verified:"原生核验",adopt:"采纳推荐",direct:"导演决策",timeline:"精剪",lock:"锁定调整",plan:"全片重选",trim:"剪点调整",restore:"恢复",use:"选片"} as Record<string,string>)[x.op]||x.op} 前 <button disabled={c.busy} onClick={()=>c.send('restore',{id:x.id})}>恢复此版</button></div>)}</>}
 </div>
}




export function useDirectAssets(filter:string){
 const c=useContext(Context)
 if(!c||location.hostname !== "127.0.0.1")return {available:false,items:[]}
 const s=c.plan
 const all=[...new Map([...(s?.assets||[]),...c.catalog.items].map(a=>[a.id,a as Linked])).values()]
 const items=all.filter(a=>filter==='all'||(filter==='linked'&&a.origin!=='generated')||filter===a.type).map(a=>
  <article key={'linked-'+a.id} className="asset-center-item dc-asset">
   <div className="asset-center-preview">
    {a.type==='audio'?<audio controls preload="none" src={'/dir/listen/'+c.key+'/'+a.id}/>:<img loading="lazy" alt={a.name} src={still(c,a.id,.5)}/>}
   </div>
   <div><b title={a.name}>{a.name}</b><p>{a.origin==='generated'?'本机生成':'原片直连'} · {a.duration.toFixed(1)} 秒　{s?.shots.filter(v=>v.assetId===a.id).map(v=>v.id).join(' ')}</p>
    {(s?.notes?.[a.id]||a.tags)&&<p>{s?.notes?.[a.id]||a.tags?.join(" · ")}</p>}
   </div>
   <details><summary>原文件位置</summary><small>{a.path}</small></details>
  </article>)
 return {available:true,items}
}

type Feedback={id:string,rev:string,shot:string,label:string,asset:string,frame:number,kind:string,note:string,done:boolean}
export function ReviewDesk({project,rev,shots,focus,select,video,hasVideo}:{hasVideo:boolean,project:string,rev:string,shots:Shot[],focus:string,select:(s:string)=>void,video:()=>HTMLVideoElement|null}){
 const key='aicut.review.v1.'+project
 const [items,set]=useState<Feedback[]>(()=>{try{return JSON.parse(localStorage.getItem(key)||'[]')}catch{return []}})
 const [filter,show]=useState('全部'),[kind,choose]=useState('修改'),[note,write]=useState(''),[error,warn]=useState('')
 const start=(i:number)=>Math.round(30*shots.slice(0,i).reduce((n,s)=>n+s.duration,0))
 const index=Math.max(0,shots.findIndex(s=>s.slateId===focus))
 const [cursor,move]=useState({index:0,offset:0})
 const offset=cursor.index===index?cursor.offset:0

 if(!shots.length)return null
 const shot=shots[index],max=Math.max(0,start(index+1)-start(index)-1)
 const frame=start(index)+Math.min(offset,max)
 function persist(next:Feedback[]){
  try{
   if(JSON.stringify(items)!==(localStorage.getItem(key)||'[]'))throw Error()
   localStorage.setItem(key,JSON.stringify(next));set(next);warn('');return true
  }catch{warn('未保存，请检查本机存储或刷新同步其他窗口的记录');return false}
 }
 function save(){
  if(persist([{id:crypto.randomUUID(),rev,shot:shot.slateId,label:shot.id,asset:shot.assetId,frame,kind,note:note.trim(),done:kind==='通过此镜'},...items])){write('');show('全部')}
 }
 function jump(i:number,f:number){
  select(shots[i].slateId)
  const v=video()
  if(v){v.pause();v.currentTime=f/30}
  move({index:i,offset:f-start(i)})
 }
 function download(){
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([JSON.stringify({project,fps:30,items},null,2)],{type:'application/json'}))
  a.download=project+'-review.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
 }
 return <details open className="review-desk" style={{border:'1px solid #dac8b4',padding:10,borderRadius:8,marginBlock:10}}>
 <summary style={{cursor:'pointer',fontWeight:600}}>审片意见 · {shot.id}　待处理 {items.filter(x=>!x.done).length}　｜　逐镜审核与记录导出</summary>
 <section style={{display:'flex',gap:8,flexWrap:'wrap',alignItems:'center',paddingBlock:10}}>
 <select aria-label="审片镜头" value={index} onChange={e=>{const i=Number(e.target.value);jump(i,start(i))}}>{shots.map((s,i)=><option key={s.id} value={i}>{s.id}</option>)}</select>
 镜内帧 <input type="number" style={{width:70}} min={0} max={max} value={frame-start(index)} onChange={e=>jump(index,start(index)+Math.min(max,Math.max(0,Math.floor(+e.target.value))))}/>
 计划 F{frame} · {(frame/30).toFixed(3)} 秒
 {hasVideo&&<button onClick={()=>{const f=Math.min(start(shots.length)-1,Math.floor(video()!.currentTime*30));const i=shots.findIndex((_,j)=>start(j+1)>f);jump(i,f)}}>取播放头</button>}
 <button onClick={download}>导出记录</button></section>
 {['修改','补素材','字幕','声音','通过此镜','退回'].map(x=><button key={x} style={kind===x?{background:'#924323',color:'white'}:{}} aria-pressed={kind===x} onClick={()=>choose(x)}>{x}</button>)}
 <div style={{display:'flex',gap:8,marginBlock:10}}><input style={{flex:1,minWidth:0}} placeholder="填写本镜修改要求或通过理由" value={note} onChange={e=>write(e.target.value)}/><button disabled={!note.trim()&&kind!=='通过此镜'} onClick={save}>保存批注</button></div>
 <button onClick={async()=>{try{
   const d=await post<{state:{reviews:Feedback[]},token:string}>('state',{key:project})
   const reviews=[...items,...d.state.reviews.filter(x=>!items.some(i=>i.id===x.id))]
   await post('record',{key:project,token:d.token,state:{...d.state,reviews}})
   if(persist(reviews)){warn('已同步至项目，可在视频粗剪中提出返修。');window.dispatchEvent(new Event('dir-reviews'))}
  }catch(e){warn(String(e))}}}>同步项目批注</button>
 <small>默认保存在当前浏览器 · 逐镜通过不会批准整版或触发返修。{error}</small>
 <div>反馈记录　{['全部','待处理','已处理','当前镜头'].map(x=><button key={x} aria-pressed={filter===x} style={{fontWeight:filter===x?800:400}} onClick={()=>show(x)}>{x}</button>)}</div>
 {items.filter(x=>filter==='全部'||(filter==='当前镜头'?x.shot===shot.slateId:x.done===(filter==='已处理'))).map(x=><div key={x.id} style={{overflowWrap:'anywhere',padding:6}}>
 <button disabled={x.rev!==rev||!shots.some(s=>s.slateId===x.shot)} onClick={()=>jump(shots.findIndex(s=>s.slateId===x.shot),x.frame)}>{x.label} · F{x.frame}{x.rev!==rev?' · 历史版本':''}</button> {x.kind}　{x.note} <button onClick={()=>persist(items.map(y=>y===x?{...y,done:!y.done}:y))}>{x.done?'重新打开':'标记已处理'}</button></div>)}
 </details>
}

