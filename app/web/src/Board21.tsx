import {useState,useEffect,useRef} from 'react'
import {createPortal} from 'react-dom'
import './board21.css'
import {Lanes} from './Lanes'
import {post} from './Direction'
import type {State,Shot} from './director_workspace/LocalCut'
type Node={id:string,x:number,y:number,kind:string,text:string,uid?:string}
type Graph={nodes:Node[],edges:[string,string][]}
type History={head:string,versions:{id:string,parent:string,graph:Graph}[]}
export function Board21({c,v,make,close,inline=false,choose}:{inline?:boolean,choose?:(i:number)=>void,c:State,v:Shot,make:(i:number,t:string,ref?:string)=>void,close:()=>void}){
 const [state,set]=useState<History>(),[parent,base]=useState(''),[msg,note]=useState('读取画布…')
 const media=[...new Map([...c.catalog.items,...c.plan!.assets].filter(x=>x.type!=='audio').map(x=>[x.id,x])).values()]
 const [g,edit]=useState<Graph>({nodes:[
 {id:'a',kind:'素材',uid:v.assetId,text:'',x:40,y:55},{id:'b',kind:'描述',text:v.visualBrief||v.text,x:40,y:300},
 {id:'c',kind:'图片',text:'保留场景光线与构图，生成补镜',x:345,y:160},{id:'d',kind:'视频',text:'镜头缓慢向前推进',x:650,y:55},
 {id:'e',kind:'包装',text:'透明标题',x:650,y:300},{id:'f',kind:'时间线',text:'',x:955,y:160}],
 edges:[['a','c'],['b','c'],['c','d'],['b','e'],['d','f'],['e','f']]})
 const [source,link]=useState(''),[zoom,scale]=useState(inline?.8:1)
 const shots=c.plan!.shots,index=shots.findIndex(x=>x.id===v.id)
 const starts=shots.map((_,i)=>shots.slice(0,i).reduce((a,b)=>a+b.duration,0))
 const total=starts.at(-1)!+shots.at(-1)!.duration
 const [pos,position]=useState(0)
 const locked=v.locked||c.busy
 const [caption,captionTo]=useState(v.caption)
 useEffect(()=>{captionTo(v.caption)},[v.caption])
 const [dirty,mark]=useState(false)
 const cache='dir-graph:'+c.key+':'+v.slateId
 useEffect(()=>{if(dirty)try{localStorage.setItem(cache,JSON.stringify({g,parent,head:state?.head}))}catch{note('本地缓存不可用，请保存分支')}},[g,dirty,parent])
 useEffect(()=>{edit(old=>({...old,nodes:old.nodes.map(n=>n.id==='a'?{...n,uid:v.assetId}:n)}))},[v.assetId])
 const drag=useRef<{id:string,x:number,y:number}|null>(null)
 const ctx={id:v.id,key:c.key,rev:c.rev}
 useEffect(()=>{post<History>('boardRead',ctx).then(h=>{set(h);base(h.head);if(h.head)edit(h.versions.at(-1)!.graph)
 const cached=JSON.parse(localStorage.getItem(cache)||'null')
 if(cached&&cached.head===h.head){edit(cached.g);base(cached.parent);mark(true)}
 note('拖动标题调整位置，点击两个端口连线，点线断开')}).catch(e=>note(String(e)))},[])
 async function save(){
  if(!state)return
  try{const h=await post<History>('boardSave',{...ctx,graph:g,head:state.head,parent});set(h);base(h.head);mark(false);localStorage.removeItem(cache);note('分支已保存 · '+h.head.slice(0,5))}
  catch(e){note(String(e))}
 }
 function update(id:string,patch:Partial<Node>){mark(true);edit(old=>({...old,nodes:old.nodes.map(n=>n.id===id?{...n,...patch}:n)}))}
 function port(id:string){
  mark(true)
  if(!source){link(id);return}
  if(source!==id&&!g.edges.some(([a,b])=>a===source&&b===id)){
   const reached=new Set([id])
   for(let i=0;i<g.nodes.length;i++)for(const [a,b] of g.edges)if(reached.has(a))reached.add(b)
   if(reached.has(source))note('不能循环连接')
   else edit({...g,edges:[...g.edges,[source,id]]})
  }
  link('')
 }
 function execute(n:Node){
  const seen=new Set<string>(),inputs:Node[]=[]
  function visit(id:string){
   if(seen.has(id))return
   seen.add(id)
   for(const [a,b] of g.edges)if(b===id)visit(a)
   const x=g.nodes.find(x=>x.id===id)!;inputs.push(id==='a'?{...x,uid:v.assetId}:x)
  }
  visit(n.id)
  const ref=inputs.filter(x=>x.uid).at(-1)?.uid
  if(n.kind==='时间线'){
   const direct=g.edges.filter(e=>e[1]===n.id).map(e=>e[0]==='a'?v.assetId:g.nodes.find(x=>x.id===e[0])?.uid).filter(Boolean)
   if(direct.length!==1){note('请将一个已生成的素材节点直接连到时间线');return}
   c.send('insert',{uid:direct[0],id:v.id,full:true,frames:Math.round(v.duration*30)});close();return
  }
  make(n.kind==='包装'?5:n.kind==='视频'?1:0,inputs.map(x=>x.text).filter(Boolean).join('\n'),ref)
 }
const board=<div className={'board21'+(inline?' board-inline':'')} role={inline?'region':'dialog'} aria-label="自由节点画布">
 <header><b>✦　创作画布　/　{v.id}　{v.scene}</b>
 <select aria-label="历史分支" value={parent} onChange={e=>{const h=state?.versions.find(x=>x.id===e.target.value);if(h){edit(h.graph);base(h.id);link('')}}}>
 <option disabled value="">尚未保存</option>{state?.versions.map((h,i)=><option key={h.id} value={h.id}>V{i+1} · {h.id.slice(0,5)} ← {h.parent.slice(0,5)||'初始'}</option>)}</select>
 <button onClick={save}>保存分支</button><button onClick={close}>{inline?'进入剪辑与后期 →':'返回工作区 ×'}</button></header>
 <nav>{['素材','描述','图片','视频','包装','时间线'].map(kind=><button key={kind} onClick={()=>{mark(true);edit({...g,nodes:[...g.nodes,{id:crypto.randomUUID(),kind,text:'',x:80+g.nodes.length*32%800,y:520,uid:kind==='素材'?v.assetId:undefined}]})}}>＋ {kind}</button>)}
 <input aria-label="缩放" type="range" min=".5" max="1.4" step=".1" value={zoom} onChange={e=>scale(+e.target.value)}/>{source?'选择目标节点':msg}</nav>
 <div className="cut21">
 <b>V1　{v.id}　{v.locked?'已锁定':'实时联动'}</b>
 <label>源入点 <input aria-label="画布入点帧" type="number" min={0} key={'in'+v.start+v.id} disabled={locked} defaultValue={Math.round(v.start*30)} onKeyDown={e=>{if(e.key==='Enter')e.currentTarget.blur()}} onBlur={e=>{const f=+e.target.value;if(f!==Math.round(v.start*30))c.send('adjustShot',{id:v.id,assetId:v.assetId,sourceFrame:f,outFrame:f+Math.round(v.duration*30)})}}/> 帧</label>
 <label>时长 <input aria-label="画布时长帧" key={'len'+v.duration} type="number" min={1} disabled={locked} defaultValue={Math.round(v.duration*30)} onKeyDown={e=>{if(e.key==='Enter')e.currentTarget.blur()}} onBlur={e=>{if(+e.target.value!==Math.round(v.duration*30))c.send('ripple',{id:v.id,frames:+e.target.value})}}/> 帧</label>
 <label>字幕 <input aria-label="画布字幕" maxLength={500} disabled={locked} value={caption} onChange={e=>captionTo(e.target.value)} onKeyDown={e=>{if(e.key==='Enter')e.currentTarget.blur()}} onBlur={()=>{if(caption!==v.caption)c.send('captions',{rows:[{id:v.id,text:caption}]})}}/></label>
 <span>{c.busy?'保存中…':c.msg||'剪辑改动自动写入工作台'}</span></div>
 <main><div style={{transform:'scale('+zoom+')',transformOrigin:'0 0',width:2400,height:1600,position:'relative'}}>
 <svg width="2400" height="1600">{g.edges.map(([a,b],i)=>{
 const l=g.nodes.find(x=>x.id===a)!,r=g.nodes.find(x=>x.id===b)!
 return <path key={a+b} d={`M${l.x+215} ${l.y+85} C${l.x+278} ${l.y+85} ${r.x-63} ${r.y+85} ${r.x} ${r.y+85}`} fill="none" stroke="#5493da" strokeWidth="3" onClick={()=>{mark(true);edit({...g,edges:g.edges.filter((_,j)=>i!==j)})}}/>
 })}</svg>
 {g.nodes.map(n=><section key={n.id} style={{left:n.x,top:n.y}}>
 <b onPointerDown={e=>{e.currentTarget.setPointerCapture(e.pointerId);drag.current={id:n.id,x:e.clientX/zoom-n.x,y:e.clientY/zoom-n.y}}} onPointerUp={()=>{drag.current=null}} onPointerCancel={()=>{drag.current=null}} onPointerMove={e=>{const d=drag.current;if(d?.id===n.id)update(n.id,{x:Math.min(2170,Math.max(12,e.clientX/zoom-d.x)),y:Math.min(1380,Math.max(0,e.clientY/zoom-d.y))})}}>⠿　{n.id==='a'?'V1 主画面':n.kind}</b>
 <button disabled={n.id==='a'} aria-label={'删除'+n.kind} onClick={()=>{mark(true);link('');edit({nodes:g.nodes.filter(x=>x!==n),edges:g.edges.filter(e=>!e.includes(n.id))})}}>×</button>
 {n.kind==='素材'?<><img src={'/dir/frame/'+c.key+'/'+(n.id==='a'?v.assetId:n.uid)+'/'+(n.id==='a'||v.assetId===n.uid?Math.round(v.start*30):12)}/><select aria-label={n.id==='a'?'画布主素材':'参考素材节点'} disabled={n.id==='a'&&locked} value={n.id==='a'?v.assetId:n.uid} onChange={e=>{if(n.id==='a')c.send('adjustShot',{id:v.id,assetId:e.target.value,sourceFrame:0,outFrame:Math.round(v.duration*30)});else update(n.id,{uid:e.target.value})}}>{media.map(m=><option key={m.id} value={m.id}>{m.name}</option>)}</select></>:n.kind==='时间线'?<p>已关联 {v.id}　·　{v.duration.toFixed(1)} 秒<br/>直连一个素材后叠加到空轨</p>:<textarea value={n.text} onChange={e=>update(n.id,{text:e.target.value})}/>}
 {!['描述','素材'].includes(n.kind)&&<button disabled={n.kind==='时间线'&&(c.busy||v.locked)} onClick={()=>execute(n)}>{n.kind==='时间线'?'插入时间线':'带入创作 →'}</button>}
 <button className="port" aria-label={'连接'+n.kind} aria-pressed={source===n.id} onClick={()=>port(n.id)}>●</button></section>)}
 </div></main></div>
 return inline&&choose?<>{board}<div className="ds-editor canvas-tracks"><Lanes c={c} peaks={[]} index={index} starts={starts} total={total} time={starts[index]+pos} seek={t=>{const i=Math.max(0,starts.filter(x=>x<=t).length-1);position(t-starts[i]);choose(i)}} setIndex={choose}/></div></>:createPortal(board,document.body)
}
