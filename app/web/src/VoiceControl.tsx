import {useState} from 'react'
import type {Bank} from './VoiceLibrary'
import {post} from './Direction'
import type {State} from './director_workspace/LocalCut'

export type Profile={preset:string,direction:string,speed:number,pitch:number,pause:number,gain:number,normalize:boolean,fit:boolean}
export type Settings={profiles?:Record<string,Profile>,sharedWords?:string,dictionary?:string,version?:string}
const standard={preset:'原声音色',direction:'',speed:1,pitch:0,pause:.12,gain:0,normalize:true,fit:false}
export type Selection={version:string,start:number,end:number,prompt:string,peaks?:number[],level?:number,clipped?:boolean,manual?:boolean}

export function VoiceControl({c,role,bank,update,speed,fit,words,change,read}:{c:State,role:string,bank:Bank,update:(v:Settings)=>void,speed:number,fit:boolean,words:string,change:(s:string)=>void,read:(p:Profile)=>void}){
 const [cfg,set]=useState<Profile>(bank.profiles?.[role]||standard),[global,edit]=useState(bank.sharedWords||'')
 const [busy,wait]=useState(false),[status,report]=useState('')
 async function apply(action:string,interpret=false){
  const shared=action==='sharedWords'
  if(shared&&!confirm('替换本机跨项目读音词典？项目内同名词条优先。'))return
  if(interpret&&!confirm('只将预设和演绎文字交给当前 Agent 解析，可能使用其额度。后续合成复用本次设置。继续吗？'))return
  wait(true)
  try{
   const data=await post<Settings>('voiceDesk',{key:c.key,action,role,profile:{...cfg,speed,fit},words:shared?global:words,confirmed:interpret||shared,interpret,version:bank.version})
   update(data)
   if(['profile','reset'].includes(action)){
    const v=data.profiles?.[role]||standard
    set(v);read(v)
   }
   report(action==='reset'?'已恢复当前角色默认参数，保留音色。':action==='words'||shared?'已保存读音词典，字幕不变。':'已应用到当前角色，分镜与自由配音均生效。')
  }catch(e){report(String(e))}finally{wait(false)}
 }
 return <details className="ds-extra"><summary>角色风格、停顿与响度 · {role}</summary>
  <fieldset className="ds-tools" disabled={busy}>
  <select aria-label="朗读风格" value={cfg.preset} onChange={e=>set({...cfg,preset:e.target.value})}>
   {['原声音色','商业宣传','大气纪录片','自然对话','活力短视频','科技未来','温暖治愈','新闻播报','悬疑反转','激情号召'].map(s=><option key={s}>{s}</option>)}</select>
  <textarea value={cfg.direction} onChange={e=>set({...cfg,direction:e.target.value})} placeholder="如 开头低沉，后半逐渐加快"/>
  {([['pitch','音调（半音）',-4,4,.1],['gain','增益（dB）',-12,6,.5],['pause','句间停顿（秒）',0,1.5,.01]] as const).map(([k,label,min,max,step])=>
   <label key={k}>{label} · {cfg[k]}<input type="range" value={cfg[k]} min={min} max={max} step={step} onChange={e=>set({...cfg,[k]:+e.target.value})}/></label>)}
   <label><input type="checkbox" checked={cfg.normalize} onChange={e=>set({...cfg,normalize:e.target.checked})}/>统一响度 · -18 LUFS</label>
   <small>本机处理音调、语速和分句停顿，前后段可分别调整。</small>
   <div className="ds-flex">
    <button onClick={()=>apply('profile')}>应用到当前角色</button>
    <button disabled={!cfg.direction.trim()} onClick={()=>apply('profile',true)}>Agent 解析并应用</button>
    <button onClick={()=>apply('reset')}>恢复默认</button>
   </div>
   <details><summary>发音词典 · 本机与项目</summary>
   <label>项目优先<textarea value={words} onChange={e=>change(e.target.value)} placeholder="原词=读法"/></label>
   <button onClick={()=>apply('words')}>保存项目词典</button>
   <label>跨项目<textarea value={global} onChange={e=>edit(e.target.value)}/></label>
   <button onClick={()=>apply('sharedWords')}>保存共享词典</button></details>
   <output>{busy?'正在处理设置…':status}</output>
  </fieldset>
 </details>
}

export function TrimVoice({s,uid,project,apply,reset,busy}:{s:Selection,uid:string,project:string,apply:(a:number,b:number)=>void,reset:()=>void,busy:boolean}){
 const [start,from]=useState(s.start/24000),[end,to]=useState(s.end/24000)
 const range=end-start
 return <details className="ds-extra"><summary>选段与样声质量 · {s.clipped?'可能削波':s.level==null?'请试听':s.level+' dBFS'}</summary>
 <div className="ds-tools">
 <div className="dir-wave">{s.peaks?.map((v,i)=><i key={i} style={{height:Math.max(2,v/328)+'%'}}/>)}</div>
 <div className="ds-flex">{['起点（秒）','终点（秒）'].map((label,i)=><label key={label}>{label}<input disabled={busy} type="number" min={0} step=".05" value={i?end:start} onChange={e=>(i?to:from)(+e.target.value)}/></label>)}</div>
 <small>选取 5 至 15 秒单人干声 · 当前 {range.toFixed(2)} 秒</small>
 <div className="ds-flex"><button disabled={busy||range<5||range>15||start<0} onClick={()=>apply(start,end)}>应用选区并识别</button>
 <button disabled={busy} onClick={reset}>恢复自动选段</button></div>
 {s.version&&<audio controls preload="none" aria-label="选中片段试听" src={'/dir/audition/'+project+'/'+uid+'/'+s.start+'/'+s.end}/> }
 </div></details>
}
