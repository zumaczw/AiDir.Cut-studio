import {Rhythm} from './Rhythm'
import {useState} from 'react'
import {post,pick} from './Direction'
import {tc} from './Lanes'
import {mediaList} from './ArtDesk'
import type {State} from './director_workspace/LocalCut'
type Draft={token:string,rev:string,label?:string,uid?:string,at?:number,end?:number,notes?:string[],updates?:{id:string,start:number,duration:number,at:number}[],spans?:[number,number,string][]}
type Props={c:State,index:number,section:string,listen:(first:number,last:number)=>Promise<void>}
export function PrecisionTools({c,index,section,listen}:Props){
 const mode=section==='口播精剪'?'speech':section==='方向转场'?'transition':'timing'
 const [rhythm,pacing]=useState('')
 const [pose,set]=useState(true),[beat,choose]=useState(''),[tol,tolerance]=useState(4),[way,orient]=useState('自动')
 const [pause,limit]=useState(.65),[repeats,dupes]=useState(false),[d,report]=useState<Draft>(),[chosen,select]=useState<number[]>([])
 const [busy,wait]=useState(false),[error,fail]=useState('')
 const v=c.plan!.shots[index],tail=c.plan!.shots[index+1]
 const list=mediaList(c).filter(a=>a.type==='audio')
 async function load(saved=false){
  const agent=mode==='speech'&&repeats
  if(agent&&!confirm('先在本机转写，再把台词文本交给安装方 Agent 识别重复和重录，可能使用其额度。不会发送录音。继续吗？'))return
  wait(true);fail('');report(undefined);select([])
  try{
   const row=await post<Draft>('precision',{key:c.key,rev:c.rev,mode:saved?'rhythm':mode,rhythm,id:v.id,way,beat,pose,tolerance:tol,pause,repeats:agent,confirmed:agent})
   report(row)
   if(row.uid)await c.refreshCatalog()
  }catch(e){fail(String(e))}finally{wait(false)}
 }
 async function link(){
  try{
   const path=await pick()
   if(!path)return
   wait(true)
   const r=await post<{items:{name:string,id:string,type:string,path:string}[]}>('linkMedia',{key:c.key,paths:path})
   await c.refreshCatalog()
   const a=r.items.find(a=>a.path.toLowerCase()===path.toLowerCase()&&a.type==='audio')
   if(!a)throw Error('请选择本机音频')
   choose(a.id);report(undefined)
  }catch(e){fail(String(e))}finally{wait(false)}
 }
 const apply=()=>{if(d&&confirm('仅应用当前预览的'+section+'，并保存精剪前版本？不写剪映。'))c.send('applyPrecision',{token:d.token,confirmed:true,chosen})}
 return <fieldset className="ds-tools" disabled={busy||c.busy}>
 {mode==='timing'&&<>
  <b>动作匹配与音乐卡点</b>
  <label><input type="checkbox" checked={pose} onChange={e=>{set(e.target.checked);report(undefined)}}/>比较相邻姿态、动作方向与光流</label>
  <label>节奏参考音乐<select value={beat} onChange={e=>{choose(e.target.value);report(undefined)}}><option value="">不使用</option>{list.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label>
  <div className="ds-flex"><button onClick={link}>关联参考音乐</button>
  <label>卡点容差<select value={tol} onChange={e=>{tolerance(+e.target.value);report(undefined)}}>{[1,2,4,6,8,10,12].map(n=><option key={n} value={n}>±{n} 帧</option>)}</select></label></div>
  <small>总时长不变，只调整未锁定的画面。音乐仅用于分析，不自动添加音轨。</small>
  <button disabled={!pose&&!beat} onClick={()=>load()}>预览智能剪辑方案</button>
  <Rhythm choose={id=>{pacing(id);report(undefined)}}/>
  <button disabled={!rhythm} onClick={()=>load(true)}>按节奏库预览镜长分配</button>
 </>}
 {mode==='transition'&&<>
  <b>{v.id} → {tail?.id||'请选择前一镜'}</b>
  <label>运动方向<select value={way} onChange={e=>{orient(e.target.value);report(undefined)}}>{['自动','左','右','上','下'].map(a=><option value={a} key={a}>{a==='自动'?'根据光流自动识别':'向'+a}</option>)}</select></label>
  <small>用两个镜头交界处的原画制作短转场。不烘焙后期调色。运动不明确时保留硬切。</small>
  <button disabled={!tail||v.locked||tail.locked} onClick={()=>load()}>分析并预览转场</button>
 </>}
 {mode==='speech'&&<>
  <b>口播删减审核</b>
  <small>适用于一段未包装的主画面，可附等长 A1。每侧保留约 0.12 秒呼吸，勾选后按同一帧位剪画面和声音。</small>
  <label>停顿阈值（秒）<input type="number" min=".35" step=".05" max="4" value={pause} onChange={e=>{limit(+e.target.value);report(undefined)}}/></label>
  <label><input type="checkbox" checked={repeats} onChange={e=>{dupes(e.target.checked);report(undefined)}}/>Agent 辅助识别重复与重录</label>
  <button onClick={()=>load()}>分析当前时间线口播</button>
 </>}
 {busy&&<p>正在分析，请保留当前工程。完成后会列出可选的改动。</p>}{error&&<output>{error}</output>}
 {d&&d.rev===c.rev&&<>
  {d.notes?.map((t,i)=><small key={i}>{t}</small>)}{d.label&&<small>{d.label.replace(/ · V\d+。/,' · 采用时确定空轨。')}</small>}
  {d.uid&&<><video aria-label="方向转场预览" muted loop controls preload="metadata" src={'/dir/motion/'+c.key+'/'+d.uid}/><button onClick={apply}>应用至空闲上层轨道</button></>}
  {d.updates?.map(u=><div className="ds-flex" key={u.id}><b>{u.id}</b><small>源 {tc(Math.round(u.start*30))} · 时间线 {tc(u.at)} · {Math.round(u.duration*30)} 帧</small></div>)}
  {d.updates&&(!d.updates.length?<small>本次无须改变剪点，保留当前时间线。</small>:<button onClick={apply}>按预览调整 V1</button>)}
  {d.spans?.map(([a,z,t],i)=><div className="ds-flex" key={i}>
    <label><input type="checkbox" checked={chosen.includes(i)} onChange={e=>select(e.target.checked?[...chosen,i]:chosen.filter(x=>x!==i))}/>{tc(a)} – {tc(z)} · {t}</label>
    <button onClick={()=>listen(a,z).catch(e=>fail(String(e)))}>试听</button>
  </div>)}
  {d.spans&&(!d.spans.length?<small>未检测到符合条件的停顿。</small>:<button disabled={!chosen.length} onClick={apply}>按勾选区间精剪 V1 和 A1</button>)}
 </>}
 </fieldset>
}
