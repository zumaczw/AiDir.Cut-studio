import {useEffect,useState} from 'react'
type Task={rev:string,title:string,name:string,revision:number,shots:{id:string,caption:string,locked:boolean,scene:string}[],job?:{phase:string,brief:string,token:string,choices:{id:string,file:string,start:number,score:number,scene:string,asset:string}[],result?:{name:string,tracks:number,segments:number}}}
export function Tasks({projectId,refresh}:{projectId?:string,refresh?:()=>void}={}){
 const [data,D]=useState<Task>(),[brief,Q]=useState(''),[error,E]=useState(''),[busy,B]=useState(false)
 async function send(op:string){
 B(true);E('')
 try{
 let next=op,token=data?.job?.token,rev=data?.rev
 do{
 const r=await fetch('/dir/task',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({op:next,brief,rev,token,key:projectId})})
 const v=await r.json()
 if(!r.ok)throw Error(v.error)
 D(v);if(op==="publish"&&projectId)refresh?.()
 if(op==='read')Q(v.job?.brief||'')
 if(!['plan','continue'].includes(op)||v.job?.phase!=='分析中')break
 next='continue';token=v.job.token;rev=v.rev
 }while(true)
 }catch(e){E(String(e))}finally{B(false)}
 }
 useEffect(()=>{void send('read')},[])
 const job=data?.job
 return <div className="dirgrid" style={{gridTemplateColumns:'25% 47% 28%'}}>
 <aside><small>Dir.studio　 /　修订 {data?.revision}</small><h2>{data?.title}</h2><p>{data?.name}</p>
 {data?.shots.map(v=><button key={v.id} disabled={busy||v.locked} style={{opacity:v.locked?.55:1}} onClick={()=>Q((brief?brief+'\n':'')+v.id+' '+v.caption)}>{v.id}　{v.caption}<small>{v.locked?'已锁定':'＋'}</small></button>)}</aside>
 <section><small>LOCAL DIRECTOR　 /　原片直连</small><h2>导演任务</h2>
 <p>每行填写镜号和画面要求。只处理指定镜头，保留已锁定片段。</p>
 <textarea id="brief" value={brief} onChange={e=>Q(e.target.value)} placeholder="S03 发布会舞台全景" style={{width:'100%',height:110,background:'#20262a',color:'white',padding:16,border:'1px solid #405552',borderRadius:10}}/>
 <div className="dirbar"><button id="planTask" className="sel" disabled={!brief||busy} onClick={()=>send('plan')}>本地智能选片</button><span>{busy?'处理中…':job?.phase}</span><button disabled={busy} onClick={()=>send('read')}>恢复进度</button></div>
 {error&&<p style={{color:'#ffab82'}}>{error}</p>}
 {job?.choices.map(v=><article key={v.id}><strong>{v.id}　{v.scene}　 /　{v.file}</strong><p>源入 {v.start.toFixed(2)} 秒　·　三帧综合分 {v.score}</p>
 <div className="film">{[.2,1.2,2.1].map(t=><img key={t} style={{width:'32%',opacity:1}} src={projectId?'/dir/frame/'+projectId+'/'+v.asset+'/'+Math.round((v.start+t)*30):'/still/'+v.asset+'?f='+Math.round((v.start+t)*30)}/>)}</div></article>)}</section>
 <aside><small>JIAN YING　 /　任务记录</small><h2>{job?.phase||'等待创建'}</h2><p style={{whiteSpace:'pre-line'}}>{job?.brief}</p>
 {job?.phase==='分析中'&&<button id="resumeTask" className="sel" disabled={busy} onClick={()=>send('continue')}>继续未完成镜头 →</button>}
 {job&&projectId&&['待审核','发布中'].includes(job.phase)&&<button id="publishTask" className="sel" disabled={busy||brief.trim()!==job.brief} onClick={()=>send('publish')}>采纳至当前精剪</button>}
 {job?.result&&<><p>{job.result.name}</p><h3>{job.result.tracks} 轨 · {job.result.segments} 段</h3></>}
 <p>使用本机 CLIP，不发送模型请求。重连不会重复发布。</p></aside></div>
}


