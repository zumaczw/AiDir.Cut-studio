import {useEffect,useRef,useState,type PointerEvent} from 'react'
import type {State,Insert} from './director_workspace/LocalCut'

const f=(n:number)=>Math.round(n*30)
export function tc(frame:number){
 return [Math.floor(frame/108000),Math.floor(frame/1800)%60,Math.floor(frame/30)%60,frame%30].map(v=>String(v).padStart(2,'0')).join(':')
}
type Props={peaks:number[],c:State,time:number,index:number,starts:number[],total:number,seek:(n:number)=>void,setIndex:(i:number)=>void}
type Part={start:number,duration:number,label:string,uid?:string,img?:string}
type Grab={x:number,unit:number,start:number,length:number,lane:string,uid?:string,edge:boolean,idx:number,delta:number}
export function Lanes({peaks,c,time,index,starts,total,seek,setIndex}:Props){
 const s=c.plan!, current=s.shots[index]
 const key='ds-zoom:'+c.key
 const [scale,zoom]=useState(()=>Math.max(1,Math.min(24,Number(sessionStorage.getItem(key))||1)))
 const [snap,toggle]=useState(()=>sessionStorage.getItem('ds-snap:'+c.key)!=='off')
 const [cursor,select]=useState('')
 const [details,edit]=useState(false)
 useEffect(()=>{sessionStorage.setItem(key,String(scale))},[key,scale])
 useEffect(()=>{sessionStorage.setItem('ds-snap:'+c.key,snap?'on':'off')},[c.key,snap])
 useEffect(()=>{if(cursor)edit(true)},[cursor])

 const [hint,give]=useState('')
 const viewport=useRef<HTMLDivElement>(null)
 const wave=useRef<HTMLCanvasElement>(null)
 useEffect(()=>{
  const g=wave.current?.getContext('2d')
  if(!g)return
  g.clearRect(0,0,4000,40)
  g.fillStyle='#178a82'
  peaks.forEach((v,i)=>{const h=Math.max(.5,v*.19);g.fillRect(i*4000/peaks.length,20-h,4000/peaks.length,2*h)})
 },[peaks])
 useEffect(()=>{
  const el=viewport.current
  if(!el||dragging.current)return
  const needle=el.querySelector('.ds-play i')?.getBoundingClientRect(), box=el.getBoundingClientRect()
  if(needle&&(needle.x<box.x+60||needle.x>box.right-6))el.scrollLeft+=needle.x-box.x-box.width*.23
 },[time,scale])
 const dragging=useRef<Grab|null>(null)
 const inserts=s.layers||[]
 const item=inserts.find(x=>x.uid===cursor)
 const asset=(id?:string)=>s.assets.find(a=>a.id===id)
 const name=(id:string)=>asset(id)?.name||id
 const last=f(total)
 const startFrames=starts.map(f)
 const marks=[0,last,...startFrames,f(time)]
 for(const x of [s.overlay,s.sfx,...inserts])if(x&&x!==item)marks.push(f(x.start),f(x.start+x.duration))
 function press(e:PointerEvent<HTMLButtonElement>,p:Part,lane:string,idx:number){
  if(c.busy||e.button!==0)return
  if(!p.uid&&lane!=='V1')return
  const box=e.currentTarget.getBoundingClientRect()
  const edge=e.clientX>box.right-Math.min(box.width/3,12)
  e.currentTarget.setPointerCapture(e.pointerId)
  select(p.uid||'')
  dragging.current={x:e.clientX,unit:e.currentTarget.parentElement!.getBoundingClientRect().width/last,
   start:f(p.start),length:f(p.duration),lane,uid:p.uid,edge,idx,delta:0}
 }
 function move(e:PointerEvent<HTMLButtonElement>){
  const g=dragging.current
  if(!g||!e.currentTarget.hasPointerCapture(e.pointerId))return
  if(Math.abs(e.clientX-g.x)<4){g.delta=0;give('');return}
  let delta=Math.round((e.clientX-g.x)/g.unit)
  const edges=g.edge?[g.start+g.length]:[g.start,g.start+g.length]
  let nearest=Infinity
  if(snap&&!e.altKey)for(const m of marks)for(const edge of edges){
   const d=m-edge-delta
   if(Math.abs(d)<Math.abs(nearest)&&Math.abs(d*g.unit)<=9)nearest=d
  }
  if(Number.isFinite(nearest))delta+=nearest
  g.delta=g.edge?Math.max(1-g.length,delta):Math.max(-g.start,Math.min(last-g.length-g.start,delta))
  if(g.edge&&g.uid)g.delta=Math.min(last-g.length-g.start,g.delta)
  const n=g.edge?g.length+g.delta:g.start+g.delta
  const btn=e.currentTarget
  btn.style.transform=g.edge?'':('translateX('+g.delta*g.unit+'px)')
  if(g.edge)btn.style.width=100*n/last+'%'
  give((g.edge?'时长 ':'位置 ')+tc(n)+(Number.isFinite(nearest)?' · 已吸附':''))
 }
 function release(e:PointerEvent<HTMLButtonElement>,cancel=false){
  const g=dragging.current
  if(!g)return
  dragging.current=null;give('')
  e.currentTarget.style.transform=''
  e.currentTarget.style.width=100*g.length/last+'%'
  if(cancel)return
  if(!g.delta){seek(g.start/30);return}
  if(!g.uid){
   const v=s.shots[g.idx]
   if(g.edge)c.send('ripple',{id:v.id,frames:g.length+g.delta})
   else{
    const mid=g.start+g.length/2+g.delta
    const dest=Math.max(0,startFrames.filter(x=>x<=mid).length-1)
    if(dest!==g.idx){c.send('reorder',{id:v.id,index:dest});setIndex(dest)}
   }
  }else{
   const row=document.elementFromPoint(e.clientX,e.clientY)?.closest<HTMLElement>('[data-lane]')?.dataset.lane
   c.send('moveLayer',{uid:g.uid,frame:g.start+(g.edge?0:g.delta),frames:g.length+(g.edge?g.delta:0),track:g.edge?g.lane:row})
  }
 }
 function track(lane:string,title:string,kind:string,parts:Part[]){
  const more=inserts.filter(x=>x.track===lane).map(x=>({...x,label:name(x.assetId)}))
  const blocks:Part[]=[...parts,...more]
  return <div key={lane} data-lane={lane} className={'ds-track '+kind}><b>{lane}　{title}</b>
   <div>{blocks.map((p,i)=><button key={p.uid||i} type="button" data-draggable={!!p.uid||lane==='V1'}
    onPointerDown={e=>press(e,p,lane,i)} onPointerMove={move}
    onPointerUp={e=>release(e)} onPointerCancel={e=>release(e,true)}
    onClick={e=>{if(!e.detail||(!p.uid&&lane!=='V1')){select(p.uid||'');seek(p.start)}}}
    title={p.label+' · '+tc(f(p.start))}
    aria-pressed={p.uid?cursor===p.uid:lane==='V1'?i===index:undefined}
    style={{left:100*p.start/total+'%',width:100*p.duration/total+'%'}}>
     {p.img&&<img draggable={false} loading="lazy" src={p.img}/>}{p.label}
     {(p.uid||lane==='V1')&&<i className="ds-grip"/>}</button>)}</div>
  </div>
 }
 function audio(id?:string){return id?[{start:0,duration:Math.min(total,asset(id)?.duration||0),label:name(id)}]:[]}
 const extras=Array.from(new Set(inserts.map(x=>x.track))).filter(t=>!['V2','A1','A2','A3'].includes(t))
 const extra=(video:boolean)=>extras.filter(t=>t.startsWith(video?'V':'A')).sort((x,y)=>(video?-1:1)*(Number(x.slice(1))-Number(y.slice(1)))).map(t=>track(t,video?'包装':'声音',video?'ds-overlay':'ds-a2',[]))
 return <section className="ds-card ds-sequence">
  <div className="ds-row"><h2>剪辑时间轴</h2><small className={hint?'a-hint':''} title="拖主画面换序，拖右边缘波纹修剪，按住 Alt 暂停吸附">{hint||'拖动换序　·　Alt 暂停吸附'}</small>
   {!!c.versions?.length&&<button type="button" aria-label="撤销上次剪辑" title="撤销上次剪辑" disabled={c.busy} onClick={()=>c.send('restore',{id:c.versions![0].id})}>撤销</button>}
   <button aria-pressed={snap} onClick={()=>toggle(!snap)}>吸附 {snap?'开':'关'}</button>
   <button aria-expanded={details} aria-pressed={details} onClick={()=>edit(!details)}>{item?'片段参数':'波纹修剪'}</button>
   <button onClick={()=>zoom(1)}>适配</button><label>缩放 <input aria-label="时间轴缩放" type="range" min={1} max={24} step={.5} value={scale} onChange={e=>zoom(+e.target.value)}/></label>
  </div>
  <div ref={viewport} className="ds-scroll"><div className="ds-timeline" onClick={e=>{
    if((e.target as HTMLElement).closest('button,b,.ds-ruler'))return
    const r=e.currentTarget.querySelector('.ds-play')!.getBoundingClientRect()
    seek((e.clientX-r.left)/r.width*total)
   }} style={{width:scale*100+'%'}}>
   <div className="ds-ruler" onClick={e=>{const r=e.currentTarget.getBoundingClientRect();seek(total*(e.clientX-r.left)/r.width)}}>
    {Array.from({length:8*scale},(_,i)=><span key={i}>{tc(Math.round(last*i/(8*scale))).slice(3)}</span>)}
   </div>
   {track('T','字幕','ds-text',s.shots.flatMap((x,i)=>{if(x.captionParts)return x.captionParts.map(p=>({start:starts[i]+p.start/30,duration:(p.end-p.start)/30,label:p.text}));const d=(x.captionDelayFrames||0)/30;return x.caption?[{start:starts[i]+d,duration:x.duration-d,label:x.caption}]:[]}))}
   {extra(true)}
   {track('V2','叠画','ds-overlay',s.overlay?[{...s.overlay,label:name(s.overlay.assetId)}]:[])}
   {track('V1','主画面','ds-v1',s.shots.map((x,i)=>({start:starts[i],duration:x.duration,label:(x.locked?'🔒 ':'')+x.id+'　'+name(x.assetId),img:'/dir/frame/'+c.key+'/'+x.assetId+'/'+f(x.start+x.duration/2)})))}
   {track('A1','旁白','ds-a1',audio(s.voiceId))}
   {track('A2','音效','ds-a2',s.sfx?[{...s.sfx,label:name(s.sfx.assetId)}]:[])}
   {track('A3','配乐','ds-a3',audio(s.musicId))}
   {extra(false)}
   {peaks.length>0&&<div className="ds-track ds-wave"><b>混音</b><canvas ref={wave} width="4000" height="40"/></div>}
   <div className="ds-play"><i style={{left:100*time/total+'%'}}/></div>
  </div></div>
  {details&&<EditFields key={c.rev+(item?.uid||current.id)} c={c} index={index} item={item} marks={marks} clear={()=>select('')}/>}
 </section>
}
function EditFields({c,index,item,clear}:{c:State,index:number,item?:Insert,marks:number[],clear:()=>void}){
 const shot=c.plan!.shots[index]
 const [length,set]=useState(f(item?.duration??shot.duration))
 return <form className="ds-row ds-fields" onSubmit={e=>{
   e.preventDefault()
   const data=new FormData(e.currentTarget)
   const sourceFrame=Number(data.get('sourceFrame'))
   if(item)c.send('moveLayer',{uid:item.uid,track:item.track,frame:Number(data.get('frame')),frames:length,gain:Number(data.get('gain')??1),sourceFrame})
   else c.send('ripple',{id:shot.id,frames:length,sourceFrame})
 }}>
  <b>{item?.track||shot.id}</b>
  {item&&<label>位置帧<input name="frame" type="number" min="0" required defaultValue={f(item.start)}/></label>}
  <label>源入点帧<input name="sourceFrame" type="number" required min="0" defaultValue={f(item?.inSec??shot.start)}/></label>
  <label>时长帧<input name="frames" required type="number" min="1" value={length} onChange={e=>set(+e.target.value)}/></label>
  <code>{tc(length)}</code>
  {item?.track.startsWith('A')&&<label>音量<input name="gain" type="number" step=".01" min="0" max="1.5" defaultValue={item.gain}/></label>}
  <button disabled={c.busy||(!item&&shot.locked)}>{item?'更新片段':'应用波纹修剪'}</button>
  {item&&<><button type="button" disabled={c.busy} onClick={()=>c.send('removeLayer',{uid:item.uid})}>移出时间轴</button><button type="button" onClick={clear}>返回主轨</button></>}
 </form>
}
export function SavedCut({c}:{c:State}){
 const saved=c.savedDraft
 const [id,set]=useState('')
 return <div className="ds-saved">
 <button disabled={(!c.sync&&!c.delivery)||c.busy} onClick={()=>c.send('inspectDraft')}>读取保存的完整时间线</button>
 {!c.sync&&<button disabled={!c.delivery||c.busy} onClick={()=>{set('');c.send('inspectDraft',{base:true})}}>读取最初交付版</button>}
 {saved&&<>
 <p>{saved.studio?saved.title+(saved.changed?' · 已检测到人工修改':' · 与同步版本一致'):saved.branch?'最近替换版':'最初交付版'} · {saved.name} · {saved.tracks.length} 轨</p>
 {saved.tracks.map((t,i)=><details key={i} open={t.name==='V1'}><summary>{t.name} · {t.segments.length} 段</summary>
 {t.segments.map(x=><div key={x.id}><button title={x.path} disabled={t.name!=='V1'} aria-pressed={x.id===id} onClick={()=>set(x.id)}>{tc(Math.round(x.target.start*.00003))}　{(x.path||x.text||x.id).split(/[\\/]/).pop()}</button><small>　{Math.round(x.target.duration*.00003)} 帧</small>
 <small>{x.source?'　源入 '+tc(Math.round(x.source.start*.00003)):''}
 {x.volume!=null?'　音量 '+Math.round(x.volume*100)+'%':''}
 {x.clip?.transform?'　坐标 '+[x.clip.transform.x,x.clip.transform.y].join(' / '):''}
 {x.keyframes?.length?'　关键帧组 '+x.keyframes.length:''}</small></div>)}</details>)}
 {saved.studio&&saved.changed&&<button disabled={c.busy||c.sync?.rev!==c.rev} onClick={()=>c.send('pullStudio',{token:saved.token})}>将可识别的人工修改合并至工作台</button>}
 {c.sync&&c.sync.rev!==c.rev&&<small>工作台已有改动，回读仅供比对。</small>}
 </>}
 </div>
}
