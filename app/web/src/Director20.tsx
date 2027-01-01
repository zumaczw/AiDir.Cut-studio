import {Glyph} from './StudioChrome'
import {useEffect,useLayoutEffect,useState} from 'react'
import type {State} from './director_workspace/LocalCut'
import {createPortal} from 'react-dom'
import {labels as taskNames} from './TaskProgress'
import {Board21} from './Board21'
import {post} from './Direction'
import './director20.css'

type Desk={messages:{id?:string,text:string,reply:string,rev?:string}[],rows:{id:string,brief:string,missing:string[],source:string}[],jobs:{op:string,token:string,phase:string,start:number,error?:string}[],routes:{decisions:string,kinds:Record<string,string>}}
const labels=['导演对话','镜头画布','生成通道','任务记录']
const kinds:Record<string,string>={image:'图片',video:'视频',voice:'配音',music:'音乐',sfx:'音效'}
export function Director20({c,index,choose,generate,page}:{page?:string,c:State,index:number,choose:(i:number)=>void,generate:(n:number,t:string,ref?:string)=>void}){
 const [graph,openGraph]=useState(false)
 useEffect(()=>{
  const move=(e:Event)=>set((e as CustomEvent<number>).detail)
  window.addEventListener('ds-assistant',move)
  return ()=>window.removeEventListener('ds-assistant',move)
 },[])
 const [tab,set]=useState(-1),[data,load]=useState<Desk>(),[text,write]=useState(''),[busy,wait]=useState(false),[error,report]=useState(''),[uid,select]=useState(''),[tick,refresh]=useState(0)
 const [receipt,showReceipt]=useState<{id:string,text:string,project?:string}>()
 async function recover(id:string){
  try{
   const status=await post<{phase:string,error?:string,result?:{text?:string,reply?:string,project?:string,srt?:string,code?:string}}>('taskStatus',{requestId:id})
   const r=status.result
   showReceipt({id,text:status.error||r?.reply||r?.text||r?.srt||r?.code||JSON.stringify(r??status.phase,null,2),project:r?.project})
  }catch(e){report(String(e))}
 }
 const v=c.plan?.shots[index],row=data?.rows.find(r=>r.id===v?.id)
 const ctx={key:c.key,rev:c.rev,id:v?.id}
 useEffect(()=>{
  if(tab<0)return
  let active=true
  post<Desk>('desk20',{key:c.key}).then(d=>{if(active)load(d)}).catch(e=>{if(active)report(String(e))})
  return ()=>{active=false}
 },[c.key,c.rev,tick,tab])
 useEffect(()=>{select('')},[index,c.key])
 const candidates=c.catalog.items.filter(a=>a.origin==='generated'&&a.type!=='audio').reverse()
 const candidate=candidates.find(a=>a.id===uid)||candidates[0]
 async function run(effect?:string){
  if(!effect&&!confirm('向安装方 Agent 发送方案前一万字、最近三轮对话和当前镜头摘要？可能使用服务额度。'))return
  report('');wait(true)
  try{
   if(effect){
    const result=await post<{uid:string}>('tool20',{...ctx,effect})
    await c.refreshCatalog();select(result.uid)
   }else{await post('chat20',{...ctx,text,confirmed:true});write('')}
   refresh(n=>n+1)
  }catch(e){report(String(e))}finally{wait(false)}
 }
 async function review(){
  if(!confirm('发送当前合成镜头的三帧、最多八张候选及返修说明给安装方 Agent？允许它替换本镜并重新合成本机预览，可能使用服务额度。'))return
  wait(true);report('')
  try{
   await post('review21',{...ctx,text,confirmed:true})
   write('');refresh(n=>n+1)
  }catch(e){report(String(e))}finally{wait(false);window.dispatchEvent(new CustomEvent('dir-refresh'))}
 }
 function make(n:number,t:string,ref?:string){openGraph(false);generate(n,t,ref);set(-1)}
 const [parent,mount]=useState<Element|null>(null)
 useLayoutEffect(()=>{
  if(tab<0){mount(null);return}
  const slot=window.matchMedia('(min-width:761px)')
  const update=()=>mount((slot.matches&&document.querySelector('.ds-edit .ds-inspect'))||document.querySelector('.ds-space'))
  update()
  slot.addEventListener('change',update)
  return ()=>slot.removeEventListener('change',update)
 },[tab,page,!!c.plan])
 const panel=<aside className="d20" aria-label="导演助手">
 <header><b>✦　Agent 导演</b><button onClick={()=>set(-1)}>收起 ×</button></header>
 <nav>{labels.map((s,i)=><button key={s} aria-pressed={tab===i} onClick={()=>set(i)}>{s}</button>)}</nav>
 {v&&tab<2&&<><select aria-label="对话引用镜头" value={index} onChange={e=>{choose(+e.target.value);if(parent)window.dispatchEvent(new CustomEvent('ds-director-jump',{detail:+e.target.value}))}}>{c.plan?.shots.map((s,i)=><option key={s.id} value={i}>{s.id}　{s.scene} · {s.duration.toFixed(1)} 秒</option>)}</select>
 <p>{row?.brief}</p>{!!row?.missing.length&&<p className="gap">原片标签未确认　{row.missing.join('、')}　·　请看图复核</p>}</>}
 {tab===0&&<>
 {data?.messages.slice().reverse().map((m,i)=><article key={i}><b>{m.id||'方案'}　{m.text}</b><p>{m.reply}</p>{m.rev&&m.rev!==c.rev&&<small>历史版本建议</small>}
 <button onClick={()=>make(0,m.reply)}>带入图片创作</button> <button onClick={()=>make(1,m.reply)}>带入视频创作</button></article>)}
 <footer><textarea rows={3} value={text} disabled={busy} placeholder="告诉 Agent 想改什么，或询问当前镜头缺少哪些画面…" onChange={e=>write(e.target.value)}/>
 <button disabled={!text.trim()||busy} className="ds-primary" onClick={()=>run()}>发送给 Agent</button>　<button onClick={()=>set(1)}>查看画面 →</button>{v&&<button disabled={busy||c.busy||v.locked} onClick={review}>审片并自动返修本镜</button>}</footer></>}
 {tab===1&&(v?<><button className="ds-primary" onClick={()=>openGraph(true)}>打开自由画布 ↗</button>{graph&&<Board21 key={v.id} c={c} v={v} make={make} close={()=>openGraph(false)}/>}<article><b>01　当前素材　 /　{row?.source}</b>
 <img src={'/dir/frame/'+c.key+'/'+v.assetId+'/'+Math.round(v.start*30)} alt="当前原片"/>
 {['轮廓参考','中心遮挡','尾帧延长 1 秒'].map((x,i)=><button key={x} disabled={busy} onClick={()=>run(['edge','mask','hold'][i])}>{x}</button>)}<p>处理原片前 30 秒以内的选段，生成 960 宽无声候选。</p></article>
 <strong>↓　02　补镜与包装</strong>
 <div>{['图片补镜','视频补镜','Remotion'].map((x,i)=><button key={x} onClick={()=>make([0,1,5][i],row?.brief||v.text)}>{x}</button>)}</div>
 {candidate&&<article><select aria-label="项目候选" value={candidate.id} onChange={e=>select(e.target.value)}>{candidates.map(a=><option key={a.id} value={a.id}>{a.name} · {a.id.slice(0,6)}</option>)}</select>
 <img src={'/dir/frame/'+c.key+'/'+candidate.id+'/'+Math.min(20,Math.floor(candidate.duration*15))} alt="生成候选"/>
 <button className="ds-primary" disabled={v.locked||c.busy} onClick={()=>c.send('insert',{uid:candidate.id,id:v.id,full:true,frames:Math.round(v.duration*30)})}>{v.locked?'本镜已锁定':'叠加至 '+v.id+' 空轨'}</button></article>}
 <strong>↓　03　时间线 · 已铺轨</strong>{c.plan?.layers?.map(l=><p key={l.uid}>{l.track}　{l.start.toFixed(2)} s　/　{l.duration.toFixed(2)} s　{l.assetId.slice(0,6)}</p>)}</>:<p>请先在素材资产中建立粗剪。</p>)}
 {tab===2&&data&&<><p>决策　{data.routes.decisions}</p>{Object.entries(data.routes.kinds).map(([k,x])=><article key={k}><b>{kinds[k]}</b>　{x}</article>)}<p>按本机配置显示。实时可用性、单价与额度需向服务方核实。</p></>}
 {tab===3&&<><button onClick={()=>refresh(n=>n+1)}>刷新任务</button>{!data?.jobs.length&&<p>当前项目暂无任务</p>}{data?.jobs.map(j=><article key={j.token}><b>{taskNames[j.op]||j.op}　·　{({ready:'已完成',starting:'启动中',running:'执行中',interrupted:'中断待核实',failed:'未完成'} as Record<string,string>)[j.phase]||j.phase}</b><p>{new Date(j.start*1000).toLocaleString()}　{j.error}</p><button onClick={()=>recover(j.token)}>查询原结果</button>{receipt?.id===j.token&&<><pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere',maxHeight:220,overflow:'auto'}}>{receipt.text.slice(0,3000)}</pre>
 <button onClick={()=>navigator.clipboard.writeText(receipt.text)}>复制完整结果</button>
 {receipt.project&&/^[a-f0-9]{32}$/.test(receipt.project)&&<a href={'/?project='+receipt.project+'&workspace=edit'}>打开粗剪</a>}</>}</article>)}</>}
 {busy&&<p>处理中…</p>}{error&&<p role="alert">{error}</p>}</aside>
 return <><button type="button" className="a-assistant" onClick={()=>set(tab<0?0:-1)} aria-expanded={tab>=0}><Glyph name="sparkle"/>导演助手</button>
 {tab>=0&&parent&&createPortal(panel,parent)}</>
}
