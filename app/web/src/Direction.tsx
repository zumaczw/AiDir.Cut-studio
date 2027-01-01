import {SaveRecipe} from './SaveRecipe'
import {readSrt,toSrt,fixText} from './editHelpers'
import {Effort} from './Effort'
import {useEffect,useState,type ReactNode} from 'react'
import type {State} from './director_workspace/LocalCut'
import './direction.css'
import {Rhythm} from './Rhythm'
import {DirectionAdvice} from './EditorialTools'
import {tracked,submitTask} from './TaskProgress'

export async function post<T>(op:string,body:object={},route='/dir/flow'):Promise<T>{
 if(route==='/dir/flow'&&tracked(op))return submitTask<T>(op,body)
 const r=await fetch(route,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...body,op})})
 const data=await r.json()
 if(!r.ok)throw Error(data.error||'服务未就绪')
 return data
}
function download(name:string,text:string){
 const link=document.createElement('a')
 link.href=URL.createObjectURL(new Blob(['\uFEFF',text],{type:'text/plain;charset=UTF-8'}))
 link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000)
}
export type Reference={motionBeats?:{start:number,end:number,peak:number}[],cuts:number[],seconds:number,beats:number[],images:string[]}
function consent(){return confirm('将本次文本和相关剪辑数据交给本机登录的 Agent 处理，使用其账户额度。不会调用剪映 Agent。继续吗？')}
function useAction(){
 const [msg,M]=useState(''),[busy,B]=useState(false)
 async function run(f:()=>Promise<string>){
  if(busy)return
  B(true);M('处理中，请保留当前页面…')
  try{M(await f())}catch(e){M(String(e))}finally{B(false)}
 }
 return {run,busy,msg,clear:()=>M('')}
}
export async function pick(){return (await post<{path:string}>('pick')).path}
export function ReferenceView({r}:{r:Reference}){
 return <div className="ref-proof"><b>{r.seconds.toFixed(1)} 秒 · {r.cuts.length-1} 个镜段 · {r.beats.length} 个节拍</b>
 <p>切点 / 秒　{r.cuts.slice(0,20).join('　')}</p>
 {r.motionBeats?.length?<details><summary>运动变化峰值 · 亮度改变也可能形成峰值</summary>{r.motionBeats.slice(0,60).map((p,i)=><small key={i}>{p.start}s – {p.end}s · {p.peak}s　</small>)}</details>:null}
 {r.images.length>0&&<details><summary>查看参考帧与切点前后画面</summary>{r.images.map((x,i)=><img key={i} src={'data:image/jpeg;base64,'+x}/>)}</details>}</div>
}
export const steps=['分镜脚本','旁白制作','素材审核','生成审看','视频粗剪','视觉包装','音乐音效','字幕花字','最终交付']
const guide=['核对叙事顺序与分镜。可重新拉片，选择想保留的节奏。','检查每镜台词与可读时长。在原生旁白区审听，或直连已有旁白。','点击镜头比较候选。已锁定的镜头不会被自动重选。','按镜头生成图片，或登记已有图像与视频，审核后再采用。','检查 V1、V2、A1、A2 与字幕。可调整画中画、时长和混音。','生成方卡或调整镜头缓推。渲染只产生新的包装素材。','分析本机声音的节拍、能量与冲击，安排音乐或音效落点。','识别 A1 旁白或 V1 现场声。确认时码和文字后导出 SRT。','在剪辑与后期同步后，核对剪映保存内容，再记录终稿取舍。']
type RecordState={notes:Record<string,string>,checks:Record<string,string>,reviews:unknown[]}
type Saved={token:string,state:RecordState}
type AudioInfo={beats:number[],attacks:number[],impact:number,bpm:number,energy:number[]}
type Speech={quiet?:number,skipped?:number,changed?:number,cached?:number,failed?:number,used?:number,lanes?:string[],lines:[number,number,string][],words?:unknown[],srt:string,miss?:number}
type Suggested={shots?:{id:string,assetId:string,start:number,reason:string}[],plan?:object,notes:string[],rev?:string}
type Memory={conclusion?:string,title:string,note:string,seconds:number,count:number,rev:string}
type GuideProps={ratio?:string,frame?:number,c:State,initial:number,selected?:string,select?:(x:string)=>void,fixed?:number,content?:(step:number,index:number)=>ReactNode}
export function Guide({c,initial,selected,select:onSelect,fixed,frame,content,ratio}:GuideProps){
 const {key:id,baseline,openPlayground,updatePlan}=c
 const [step,G]=useState(initial),[doc,U]=useState<Saved>(),[note,N]=useState('')
 const [drafts,remember]=useState<Record<number,string>>({})
 const idx=fixed??Math.max(0,c.plan?.shots.findIndex(v=>v.slateId===selected)??0)
 const [level,depth]=useState('auto')
 const [source,V]=useState('mix'),[bad,Bad]=useState(''),[good,Good]=useState('')
 const [creative,brief]=useState(''),[visualRef,inspire]=useState(''),[asset,illustrate]=useState(''),[beat,syncBeat]=useState('')
 const pool=Array.from(new Map([...(c.plan?.assets||[]),...c.catalog.items].map(a=>[a.id,a])).values())
 const [titleSeconds,titleLength]=useState('2')
 const [motion,animate]=useState('pop'),[opaque,background]=useState(false),[sparks,particles]=useState(false),[y,vertical]=useState(.66)
 const [graphicType,graphicChoose]=useState('lower'),[accent,setAccent]=useState(()=>localStorage.getItem('ds-accent-'+id)||'#2882df')
 const [sendFrames,setSendFrames]=useState(false)
 const [path,P]=useState(''),[ref,R]=useState<Reference>(),[sound,A]=useState<AudioInfo>(),[captionResult,setCaptionResult]=useState<{data:Speech,rev:string,source:string,key:string}>(),[lang,L]=useState('')
 const [suggest,Q]=useState<Suggested>()
 const [memo,W]=useState<Memory[]>([]),[text,X]=useState(''),[start,Z]=useState(0)
 useEffect(()=>{
  if(initial!==6)return
  const cue=(e:Event)=>Z((e as CustomEvent<number>).detail)
  window.addEventListener('ds-audio-cue',cue)
  return ()=>window.removeEventListener('ds-audio-cue',cue)
 },[initial])
 const {run,busy,msg,clear}=useAction()
 const noteKey='dir-note-'+id+'-'+initial
 useEffect(()=>{
  if(doc && !content)sessionStorage.setItem(noteKey,note)
 },[note,noteKey,doc])
 useEffect(()=>{
  let stopped=false
  post<Saved>('state',{key:id}).then(saved=>{
   if(!stopped){U(saved);N(sessionStorage.getItem(noteKey)??saved.state.notes[initial]??'')}
  }).catch(()=>{})
  return ()=>{stopped=true}
 },[id,initial])
 const key=id,s=c.plan,v=s?.shots[idx],rev=c.rev
 const speech=captionResult?.key===key&&captionResult.rev===rev&&captionResult.source===source?captionResult.data:undefined
 const [proofFirst,setProof]=useState(false),[layoutFirst,setLayout]=useState(false)
 function Y(data?:Speech){setCaptionResult(data?{data,rev,source,key}:undefined)}
 useEffect(()=>{Q(undefined);setCaptionResult(undefined);V('mix')},[key,rev,c.plan?.voiceId])
 async function captions(apply:boolean){
  if(apply&&!confirm('识别后按实际时码替换所有未锁镜头的显示字幕，静音区不显示字幕。保留分镜原文。'+(proofFirst||layoutFirst?'将把文本和必要的分镜上下文发给当前 Agent，可能产生用量。':'仅使用本机识别。')))return '未开始'
  const r=await post<Speech>('captionRead',{key,rev,source})
  Y(r)
  const report='已对齐 '+r.lines.length+' 条 · '+r.lanes?.join(' / ')+' · 复用配音原文 '+r.used+' · 缓存 '+r.cached+' · 无对白 '+(r.quiet||0)+' · 读取失败 '+r.failed
  if(!apply)return report
  if(r.failed||!r.lines.length)return report+'。有音轨读取失败或内容为空，未自动采用。'
  let result=r
  if(proofFirst){
   result=await post<Speech>('captionProof',{key,rev,confirmed:true,lines:r.lines,words:r.words,lex:localStorage.getItem('voice-words-'+key)||''})
   Y(result)
   if(result.skipped)return '有 '+result.skipped+' 条未完成校对。保留识别结果，请核对后手动采用。'
  }
  if(layoutFirst){
   result=await post<Speech>('translate',{key,rev,confirmed:true,lines:result.lines,words:result.words,language:lang})
   Y(result)
   if(result.miss)return '有 '+result.miss+' 条待核对，未自动采用。'
  }
  cut('captionTrack',{lines:result.lines})
  return report+'。已提交本版工作台字幕。'
 }
 useEffect(()=>Q(undefined),[idx])
 useEffect(()=>{
  const reload=()=>post<Saved>('state',{key}).then(saved=>U(saved)).catch(()=>{})
  window.addEventListener('dir-reviews',reload)
  return ()=>window.removeEventListener('dir-reviews',reload)
 },[key])
 const data=c
 const audio=(s?.assets||pool).filter(x=>x.type==='audio'),a=(s?.assets||pool).find(x=>x.path===path)
 const graphics=c.catalog.items.filter(x=>x.type==='video'&&x.origin==='generated')
 const dur=s?.shots.reduce((n,x)=>n+x.duration,0)||0
 function media(p:string){P(p);A(undefined);R(undefined);setSendFrames(false)}
 function load(i:number){
  if(busy||step===i)return
  remember(prev=>({...prev,[step]:note}))
  N(drafts[i]??doc?.state.notes[i]??'')
  G(i);X('');Q(undefined);media('');clear()
  if(i===4)post<Saved>('state',{key}).then(saved=>U(current=>current?{...current,state:{...current.state,reviews:saved.state.reviews}}:saved)).catch(()=>{})
 }
 async function save(done:boolean){
  if(!doc)throw Error('请重新打开流程')
  const state={...doc.state,notes:{...doc.state.notes,[step]:note},checks:{...doc.state.checks}}
  if(done)state.checks[step]=rev||'manual'
  else delete state.checks[step]
  U(await post<Saved>('record',{key,token:doc.token,state}))
  window.dispatchEvent(new Event('dir-reviews'))
  return done?'已记录本步人工核对，不代替整版审批。':'已保存断点'
 }
 function cut(op:string,extra:object={}){
  c.send(op,extra)
 }
 function recommend(mode:'vision'|'match',single=false){
  if(mode==='vision'&&!confirm('向 Agent 发送未锁定目标镜头的脚本、未处理批注及每镜最多四张候选缩略图，使用 Agent 额度。先生成建议，确认后应用。继续吗？'))return
  void run(async()=>{
   Q(undefined)
   const r=await post<Suggested>(mode,{key,rev,confirmed:true,note,id:single?v?.id:undefined})
   Q({...r,rev});return '请核对推荐结果，采用前不会改变时间线。'
  })
 }
 const chooser=<div className="dir-line dc-file-location"><input placeholder="本机媒体绝对路径" value={path} onChange={e=>media(e.target.value)}/>
 <button type="button" onClick={()=>run(async()=>{const p=await pick();if(p)media(p);return p?'已选择原文件':'未选择'})}>选择文件</button>
 {s&&<button type="button" disabled={!path} onClick={()=>cut('register',{path,...(step===3&&v?{id:v.id}:{})})}>{step===3?'登记为本镜候选':'登记到素材库'}</button>}</div>
 const select=v&&onSelect&&<select aria-label="当前镜头" value={idx} onChange={e=>onSelect(s!.shots[+e.target.value].slateId)}>{s?.shots.map((x,i)=><option key={x.id} value={i}>{x.id} · {(x.caption||x.visualBrief||x.text).slice(0,24)} · {x.duration}s {x.locked?'锁定':''}</option>)}</select>
 const lettering=['lower','kinetic','title','emotion','caption'].includes(graphicType)||step===7&&['auto','counter','gather','disperse','card'].includes(graphicType)
 const graphicalTime=lettering?5:15
 const graphicTarget=frame??Math.round((s?.shots.slice(0,idx).reduce((n,x)=>n+x.duration,0)||0)*30)
 function makeGraphic(agent:boolean){
  if(agent&&!confirm('发送本次文案、创意、品牌规范与所选参考和设计图的缩略图给安装方 Agent，可能使用其额度。仅制作候选，继续吗？'))return
  void run(async()=>{
   const r=await post<{path:string,guide:string,scenes:number,beats:number}>('graphic',{key,rev,ratio,text:note,style:graphicType,direction:creative,accent,motion,alpha:lettering||!opaque,sparks,y,frames:Math.round(Number(titleSeconds)*30),title:lettering,agent,confirmed:agent,reference:visualRef,asset,beat})
   await c.refreshCatalog();media(r.path)
   return '已加入资产中心 · '+r.guide+(r.scenes?' · '+r.scenes+' 场 · '+r.beats+' 个节奏点':'')+'。请先预览画面节奏再采用。'
  })
 }
 const context=JSON.stringify({note,script:step===0?baseline.slice(0,16000):undefined,shots:s?.shots.map(x=>({id:x.id,caption:x.caption,duration:x.duration,locked:x.locked,zoom:x.zoom})),mix:s?.mix,motionBeats:ref?.motionBeats?.slice(0,100),cuts:ref?.cuts,beats:ref?.beats?.slice(0,100),feedback:doc?.state.reviews})
 function ask(op:string){
  const frames=op==='director'&&sendFrames&&ref?.images?.length?ref.images.slice(0,3):undefined
  if(frames?!confirm('将当前分镜、要求、剪点和 '+frames.length+' 张参考帧表发给本机登录的 Agent。可能使用额度，继续吗？'):!consent())return
  void run(async()=>{const r=await post<{text:string}>(op,{key,text:context,sheets:frames,confirmed:true});X(r.text);return '已返回建议，供确认后采用'})
 }
 return <div className="dir-flow">
 {content&&<nav className="timeline-tabs" aria-label="制作流程">{steps.map((x,i)=><button type="button" key={x} disabled={busy||c.busy||!doc} aria-pressed={i===step} onClick={()=>load(i)}><small>{doc?.state.checks[i]?(doc.state.checks[i]===rev?'✓':'○'):'0'+(i+1)}</small>{x}</button>)}</nav>}
 <div className="dir-stage">
 {content&&<div className="dir-hint"><span>{guide[step]}</span>{step<8&&<button type="button" disabled={busy||!doc} onClick={()=>load(step+1)}>下一步 · {steps[step+1]} →</button>}</div>}
 {!content&&<p>{!s&&[5,7].includes(step)?'可以先独立渲染候选，建立时间线后在素材资产中采用。':guide[step]}</p>}
 {content?.(step,idx)}
 {!doc&&<output>正在读取制作记录，若长时间未响应请刷新。</output>}
 <fieldset disabled={busy||c.busy||!doc}><div className="dc-controls">
 {step===0&&<>
 {content&&<details><summary>本项目导演方案 · {baseline.length} 字</summary><pre>{baseline}</pre></details>}
 <Effort/>
 <DirectionAdvice c={c} text={note}/>
 <select aria-label="拉片颗粒度" value={level} onChange={e=>{depth(e.target.value);setSendFrames(false);R(undefined)}}><option value="auto">自动选择</option><option value="low">章节</option><option value="medium">主要镜头</option><option value="high">细致拉片</option></select>
 {chooser}<button type="button" disabled={!path&&!ref} onClick={()=>media('')}>移除参考视频</button>
 <button type="button" disabled={!path} onClick={()=>run(async()=>{setSendFrames(false);R(await post<Reference>('reference',{path,level}));return '已提取剪辑节奏'})}>参考片拉片</button>
 {!!ref?.images?.length&&<label><input type="checkbox" checked={sendFrames} onChange={e=>setSendFrames(e.target.checked)}/>向 Agent 附带参考抽帧表，留空仅提供时序</label>}
 <button type="button" onClick={()=>ask('director')}>Agent 编排分镜</button>{ref&&<ReferenceView r={ref}/>}
 <Rhythm current={ref} take={item=>{P('');R(item);if(item.principle&&!note.includes(item.principle))N([note,item.principle].filter(Boolean).join('\n'))}} disabled={busy}/></>}
 {[1,2,3,6].includes(step)&&chooser}
 {step===1&&s&&<><p>{s.shots.map(x=>x.id+' '+x.caption.length+' 字 / '+x.duration+' 秒').join('　')}</p>
 <button type="button" disabled={a?.type!=='audio'||a.duration>dur} onClick={()=>cut('timeline',{voiceId:a?.id})}>采用为旁白</button></>}
 {[1,3].includes(step)&&<button type="button" onClick={openPlayground}>独立试生成（可导入项目）</button>}
 {[2,3,5].includes(step)&&select}
 {step===2&&s&&<><button type="button" onClick={()=>cut('plan')}>本机自动重选</button><button type="button" onClick={()=>recommend('vision')}>Agent 看图选镜</button></>}
 {step===3&&<button type="button" disabled={!note.trim()} onClick={()=>{if(consent())void run(async()=>{const r=await post<{path:string}>('image',{key,confirmed:true,text:note});await c.refreshCatalog();media(r.path);return '图片已加入资产中心，可登记为候选'})}}>Agent 按说明生成图片</button>}
 {step===4&&s&&<> {select}<button type="button" disabled={v?.locked} onClick={()=>recommend('vision',true)}>按批注推荐替换本镜</button><button type="button" onClick={()=>ask('repair')}>Agent 按批注提出返修</button></>}
 {step===5&&v&&<><button type="button" disabled={v.locked} onClick={()=>cut('timeline',{shots:[{id:v.id,zoom:1.04}]})}>缓推至 104%</button><button type="button" disabled={!note.trim()} onClick={()=>run(async()=>{const r=await post<{path:string}>('card',{key,text:note,frames:Math.round(v.duration*30)});await c.refreshCatalog();media(r.path);return '方卡已回传，可在下方预览并插入空轨'})}>用说明渲染方卡</button>
 {chooser}{a?.type==='video'&&!graphics.some(x=>x.path===path)&&<button type="button" onClick={()=>{cut('insert',{id:v.id,uid:a.id})}}>铺到本镜空轨</button>}</>}
 {[1,6].includes(step)&&audio.length>0&&<select value={a?.id||''} onChange={e=>media(audio.find(x=>x.id===e.target.value)?.path||'')}><option value="">选择库中音频</option>{audio.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select>}
 {[1,6].includes(step)&&a?.type==='audio'&&<audio style={{width:'100%'}} controls preload="none" src={'/dir/listen/'+id+'/'+a.id}/>}
 {step===6&&<><button type="button" disabled={!audio.length||!s} onClick={()=>recommend('match')}>自动选配音乐音效</button><button type="button" disabled={!path} onClick={()=>run(async()=>{A(await post<AudioInfo>('sound',{path}));return '已分析节拍与冲击点'})}>分析声音</button>
 {sound&&<><p>BPM {sound.bpm||'未检出'} · 最强冲击 {sound.impact}s · 节拍 {sound.beats.slice(0,12).join(' / ')}</p><div className="dir-wave">{sound.energy.map((x,i)=><i key={i} style={{height:x+'%'}}/>)}</div></>}
 {s&&a?.type==='audio'&&<><button type="button" onClick={()=>cut('timeline',{musicId:a.id})}>采用为音乐</button> 音效落点（秒）<input type="number" min={0} max={dur} value={start} onChange={e=>Z(+e.target.value)}/><button type="button" disabled={start>=dur||start<0} onClick={()=>{const offset=Math.max(0,(sound?.impact||0)-start),at=Math.max(0,start-(sound?.impact||0));cut('insert',{uid:a.id,id:v!.id,role:'sfx',frame:Math.round(at*30),sourceFrame:Math.round(offset*30),frames:Math.floor(Math.min(a.duration-offset,dur-at)*30)})}}>对齐冲击并采用</button></>}</>}
 {[5,7].includes(step)&&<details open><summary>透明动效与花字</summary>
  <div className="dir-line">
  <select aria-label="花字版式" value={graphicType} onChange={e=>graphicChoose(e.target.value)}>
   <option value="auto">自动匹配</option><option value="card">动态章节卡</option><option value="stick">火柴人剧情</option><option value="board">白板手绘</option><option value="strip">动态漫画</option><option value="actor">角色动作与表情</option><option value="teach">知识科普</option><option value="idea">抽象概念</option><option value="book">绘本故事</option><option value="compose">多场景编排</option><option value="imitate">参考动作编排</option><option value="custom">自由图形</option>
   <option value="lower">人物条</option><option value="title">标题</option><option value="kinetic">逐字动效</option><option value="counter">数字增长</option><option value="flow">流程图</option><option value="tree">结构图</option><option value="bars">柱状图</option><option value="trend">趋势图</option><option value="timeline">里程碑时间轴</option><option value="route">路线示意</option><option value="brand">品牌标志</option><option value="product">产品展台</option><option value="reaction">动态表情</option><option value="comic">漫画气泡</option><option value="emotion">情绪花字</option><option value="caption">对白标签</option><option value="gather">粒子聚合</option><option value="disperse">粒子消散</option><option value="warp">星空穿梭</option><option value="hud">科技 HUD</option><option value="wipe">图形转场</option><option value="ambient">氛围光效</option>
  </select>
  <label>入场<select value={motion} onChange={e=>animate(e.target.value)}><option value="pop">弹出</option><option value="rise">上浮</option><option value="slide">滑入</option><option value="static">静态</option></select></label>
  <label>项目色 <input type="color" value={accent} onChange={e=>{setAccent(e.target.value);localStorage.setItem('ds-accent-'+id,e.target.value)}}/></label>
  </div>
  <div className="dir-line">
   <label><input type="checkbox" disabled={lettering} checked={!lettering&&opaque} onChange={e=>background(e.target.checked)}/> 带背景</label>
   <label><input type="checkbox" checked={sparks} onChange={e=>particles(e.target.checked)}/> 点缀粒子</label>
   <label>标题位置<input type="range" min="0" max="1" step=".01" value={y} onChange={e=>vertical(+e.target.value)}/></label>
  </div>
  <label>画面文案或图表数据<textarea aria-label="包装文案" placeholder="例如 华东 36 → 华南 52" rows={2} value={note} onChange={e=>N(e.target.value)}/></label>
  <label>创意与排版要求<textarea aria-label="创意与排版要求" maxLength={900} rows={2} placeholder="例如 保留原文，第二行作为提示小字" value={creative} onChange={e=>brief(e.target.value)}/></label>
  <details className="ds-extra"><summary>参考效果、设计素材与声音节奏</summary><div className="ds-tools">
   <label>参考效果<select value={visualRef} onChange={e=>inspire(e.target.value)}><option value="">无参考</option>{pool.filter(a=>a.type!=='audio').map(a=><option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
   <label>入画设计素材<select value={asset} onChange={e=>illustrate(e.target.value)}><option value="">不指定</option>{pool.filter(a=>a.type==='image').map(a=><option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
   <label>多场景节奏<select value={beat} onChange={e=>syncBeat(e.target.value)}><option value="">不跟随声音</option>{pool.filter(a=>a.type==='audio').map(a=><option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
   <button type="button" onClick={()=>run(async()=>{const p=await pick();if(!p)return '未关联';await post('linkMedia',{key,paths:p});await c.refreshCatalog();return '已直连，请从列表中选择用途'})}>关联本地参考</button>
   <small>本机只提取参考色。Agent 可参考视频抽帧表。多场景按所选声音开头的节奏点吸附，不添加声音。</small>
  </div></details>
  <div className="dir-line">时长（秒）<input type="number" min={.17} max={graphicalTime} step={.01} value={titleSeconds} onChange={e=>titleLength(e.target.value)}/>
   {v&&<button type="button" onClick={()=>N(v.titleNote||v.caption||v.visualBrief||v.text)}>取本镜文案</button>}
   <button type="button" disabled={lettering&&!note.trim()||Number(titleSeconds)>graphicalTime} onClick={()=>makeGraphic(false)}>{!lettering&&opaque?'生成带背景预览':'生成透明预览'}</button>
   <button type="button" disabled={lettering&&!note.trim()||Number(titleSeconds)>graphicalTime} onClick={()=>makeGraphic(true)}>Agent 设计并预览</button></div>
   <small>{lettering?'最长 5 秒。姓名单独一行，每组单位与职务另起一行。粒子文字最多 20 字。':'最长 15 秒。流程图与层级图用换行或箭头分隔 2 至 6 项。'}</small>
  </details>}
  {[5,7].includes(step)&&graphics.length>0&&<div className="dir-line">
    <select aria-label="生成的包装" value={graphics.find(x=>x.path===path)?.path||''} onChange={e=>media(e.target.value)}>
     <option value="">选取已生成的包装</option>
     {graphics.map((x,i)=><option key={x.id} value={x.path}>{i+1} · {x.name} · {x.duration.toFixed(1)} 秒</option>)}
    </select>
    {graphics.filter(x=>x.path===path).map(x=><div key={x.id} className="ds-graphic">
     {/[\\/]generated[\\/](?:remotion|motion)[\\/]/.test(x.path)?<video muted controls preload="metadata" style={{maxWidth:'100%'}} src={'/dir/motion/'+key+'/'+x.id}/>:<img src={'/dir/frame/'+key+'/'+x.id+'/'+Math.floor(x.duration*15)} alt="包装预览"/>}
     <button type="button" disabled={!v||v.locked} onClick={()=>{
       cut('graphicPlace',{frame:graphicTarget,uid:x.id})
     }}>采用到第 {graphicTarget} 帧的空轨</button>
    </div>)}
  </div>}
  {step===7&&s&&<><select aria-label="识别音源" value={source} onChange={e=>{V(e.target.value);Y(undefined)}}><option value="mix">有效现场声和各轨配音</option><option value="allVoices">各轨配音</option><option value="voice">A1 旁白</option><option value="video">V1 现场声</option></select><button type="button" disabled={!s} onClick={()=>run(()=>captions(false))}>识别所选原声</button>
 <details className="ds-extra"><summary>自动识别与导入 SRT</summary>
 <label><input type="checkbox" checked={proofFirst} onChange={e=>setProof(e.target.checked)}/>Agent 智能校对</label>
 <label><input type="checkbox" checked={layoutFirst} onChange={e=>setLayout(e.target.checked)}/>Agent 语义断行{lang?'与'+lang+'双语字幕':''}</label>
 <button type="button" disabled={!s||s.shots.every(x=>x.locked)} onClick={()=>run(()=>captions(true))}>识别并采用到未锁镜头</button>
 <label>或导入已有 SRT 预览<input type="file" accept=".srt,text/plain,application/x-subrip" onChange={e=>{
  const file=e.target.files?.[0];e.target.value=''
  if(file&&s)void run(async()=>{
   if(file.size>5000000)throw Error('请分段导入，每份不超过 5 MB')
   const lines=readSrt(await file.text(),s.shots.reduce((sum,x)=>sum+Math.round(x.duration*30),0))
   Y({lines,words:[],srt:toSrt(lines)})
   return '已读取 '+lines.length+' 条。请核对后按逐句时码采用。'
  })
 }}/></label>
 </details>
 <select value={lang} onChange={e=>L(e.target.value)}>{['','英语','日语','韩语','西班牙语','法语'].map(x=><option key={x} value={x}>{x||'仅原文'}</option>)}</select>
 {speech&&<><button type="button" onClick={()=>{if(consent())void run(async()=>{const r=await post<Speech>('captionProof',{key,rev,confirmed:true,lines:speech.lines,words:speech.words,lex:localStorage.getItem('voice-words-'+key)||''});Y(r);return '仅校对文本，更新 '+r.changed+' 条，保留未返回的 '+(r.skipped||0)+' 条。未重新识别音频。'})}}>Agent 按脚本校对</button>
 <button type="button" onClick={()=>{if(consent())void run(async()=>{const r=await post<Speech>('translate',{key,confirmed:true,lines:speech.lines,words:speech.words,language:lang});Y(r);return '待核对 '+r.miss+' 条'})}}>Agent 语义断行与双语</button><button type="button" onClick={()=>download('A1.srt',speech.srt)}>导出 SRT</button><div className="dir-line"><input placeholder="识别出的专名" value={bad} onChange={e=>Bad(e.target.value)}/><input placeholder="正确写法" value={good} onChange={e=>Good(e.target.value)}/><button type="button" disabled={!bad||!good} onClick={()=>{const lines=fixText(speech.lines,bad,good);Y({...speech,lines,srt:toSrt(lines),words:[]})}}>校正专名</button></div>
 <pre>{speech.srt}</pre>
 <button type="button" disabled={!s} onClick={()=>{if(confirm('按逐句时码替换未锁镜头的显示字幕？分镜和配音原文保留。'))cut('captionTrack',{lines:speech.lines})}}>按逐句时码采用</button>
 <button type="button" disabled={!s} onClick={()=>{let t=0;const rows=(s?.shots||[]).flatMap(x=>{const from=t;t+=x.duration;const value=speech.lines.filter(([a,b])=>(a+b)/2>=from&&(a+b)/2<t).map(l=>l[2]).join(' ');return !value||x.locked?[]:[{id:x.id,text:value}]});if(rows.length&&confirm('按对白中点归到 '+rows.length+' 个未锁镜头。草稿字幕随镜头计时，逐句原时码请另存 SRT。'))cut('captions',{rows})}}>按镜头采用识别字幕</button></>}
 {s?.shots.some(x=>x.captionParts)&&<button type="button" onClick={()=>cut('captionTrack',{reset:true})}>恢复分镜字幕</button>}
 {select}{v&&<button type="button" disabled={v.locked||!note.trim()} onClick={()=>cut('captions',{rows:[{id:v.id,text:note}]})}>将说明写为本镜字幕</button>}</>}
 {step===8&&<><SaveRecipe c={c}/><button type="button" disabled={!data?.delivery&&!data?.sync} onClick={()=>cut('inspectDraft')}>保存回读</button><button type="button" onClick={()=>ask('learn')}>Agent 复盘取舍</button>
 <button type="button" disabled={!data?.delivery&&data?.sync?.rev!==rev} onClick={()=>run(async()=>{await post('finish',{key,rev,note});return '已记录本版终稿及剪辑参数，未清理工程或素材。'})}>记录已交付终稿</button>
 <button type="button" disabled={!s} onClick={()=>{if(confirm('将当前工作台时间线标记为终稿并保存独立版本？不写剪映，不学习品牌参数。'))void run(async()=>{await post('finish',{key,rev,note,local:true,confirmed:true});return '已保存工作台终稿版本，仍未同步剪映。'})}}>工作台定稿</button>
 <button type="button" disabled={!s} onClick={()=>{
  if(!confirm('将当前工作台版本定稿，把脚本摘要、剪辑取舍与批注交给安装方 Agent 复盘，可能使用 Agent 额度。仅学习本版实际使用的精修参数，不写剪映。继续吗？'))return
  void run(async()=>{
   const reply=await post<{text:string}>('learn',{key,text:context,confirmed:true})
   X(reply.text)
   await post('finish',{key,rev,note,local:true,learn:true,conclusion:reply.text,confirmed:true})
   return '已记录本版复盘。已绑定品牌时，保留实际采用的精修参数。'
  })
 }}>确定终稿并 AI 学习</button></>}
 {[0,8].includes(step)&&<><button type="button" onClick={()=>run(async()=>{const r=await post<{items:Memory[]}>('memory',{text:note});W(r.items);return '检索到 '+r.items.length+' 份本机终稿'})}>检索跨项目经验</button>{memo.map(m=><p key={m.rev}>{m.title} · {m.count} 镜 / {m.seconds}s　{m.note}{m.conclusion&&<small> · {m.conclusion}</small>}<button type="button" disabled={!m.note&&!m.conclusion} onClick={()=>N([note,m.conclusion||m.note].filter(Boolean).join('\n'))}>填入本步说明</button></p>)}</>}
  {suggest&&suggest.rev===rev&&<div className="ref-proof">
 {suggest.notes.map((t,i)=><p key={i}>{t}</p>)}
 {suggest.shots?.map(row=><div className="dir-line" key={row.id}><img style={{width:104}} src={'/dir/frame/'+id+'/'+row.assetId+'/'+Math.round(row.start*30)}/>{row.id}　{row.reason}</div>)}
 {suggest.plan&&<button type="button" onClick={()=>cut('timeline',suggest.plan)}>应用选配 · 保留旁白</button>}
 {!!suggest.shots?.length&&<button type="button" onClick={()=>cut('direct',{shots:suggest.shots,individual:step===4})}>采用推荐镜头</button>}
 </div>}
 </div>
 <div className="dc-comment">{![5,7].includes(step)&&<textarea rows={2} aria-label="本步说明" placeholder={['写下分镜要求或剪辑风格','旁白要求与发音提示','选片要求或必须保留的画面','输入本镜图片生成描述','补充本次返修要求','输入方卡、花字或图解文案','配乐与音效说明','输入本镜字幕或花字文案','记录终稿取舍与复盘要求'][step]} value={note} onChange={e=>N(e.target.value)}/>}
 {text&&<><pre>{text}</pre>
 {step===0&&updatePlan&&<button type="button" onClick={()=>{if(confirm('将本次分镜作为附录加入当前方案，保留原文。继续吗？'))void run(async()=>{if(!await updatePlan(baseline+'\n\n## 导演分镜建议\n'+text))throw Error('方案未更新，请核对项目版本');window.dispatchEvent(new Event('dir-refresh'));return '分镜已加入原生导演方案'})}}>附加到项目方案</button>}
 <button type="button" onClick={()=>N(note+'\n'+text)}>加入说明</button></>}
 <div className="dir-line"><button type="button" onClick={()=>run(()=>save(false))}>保存断点</button><button type="button" className="go" onClick={()=>run(()=>save(true))}>确认本步</button>
 <small>{doc?.state.checks[step]===rev?'本版本已核对':doc?.state.checks[step]?'旧版已核对，当前版本待确认':'切换时暂存说明，保存后可跨会话恢复'}</small></div></div></fieldset>
 {busy&&<progress aria-label='处理进度'/>}<output>{msg}</output>{!content&&location.hostname !== "127.0.0.1"&&<output>{c.msg}</output>}
 </div></div>
}

