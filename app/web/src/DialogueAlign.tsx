import {useState} from 'react'
import {post} from './Direction'
import {tc} from './Lanes'
import type {State} from './director_workspace/LocalCut'
type Match={shot:string,before:[string,number],after:[string,number],method:string,score?:number,reason?:string}
type Result={summary:string,entries:Match[],token?:string,rev?:string,applied?:number}
export function DialogueAlign({c,index}:{c:State,index:number}){
 const [one,scope]=useState(true),[alternate,select]=useState(''),[error,tell]=useState(''),[busy,wait]=useState(false)
 const [chosen,choose]=useState<string[]>([]),[data,report]=useState<Result>()
 const s=c.plan!,v=s.shots[index],a=s.assets.filter(a=>a.type==='video'&&a.id!==v.assetId)
 const first=(s as {dialogueReport?:Result}).dialogueReport
 async function match(){
  report(undefined);wait(true);tell('')
  try{
   const r=await post<Result>('precision',{key:c.key,rev:c.rev,mode:'dialogue',id:one?v.id:'',alternate:one?alternate:''})
   report(r);choose(r.entries.filter(x=>['波形','同源','备选波形'].includes(x.method)&&String(x.before)!==String(x.after)).map(x=>x.shot))
  }catch(e){tell(String(e))}finally{wait(false)}
 }
 return <details className="ds-extra">
  <summary>人物对白定位 · V1 对齐 A1</summary>
  <fieldset className="ds-tools" disabled={busy||c.busy}>
   <small>用原声和已采用对白的波形及本机已有转写核对入点，保留 A1、时长和锁定镜头。波形相符不能证明口型一致。</small>
   {first&&<small>首版记录　{first.summary} · 采用 {first.applied} 处</small>}
   <label><input type="checkbox" checked={one} onChange={e=>{report(undefined);scope(e.target.checked)}}/>只检查当前讲话镜头 {v.id}</label>
   {one&&<label>同一句的备选画面<select value={alternate} onChange={e=>{report(undefined);select(e.target.value)}}><option value="">只核对当前原片</option>{a.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></label>}
   <button disabled={one&&v.locked} onClick={match}>{busy?'比对中…':'预览对白定位'}</button>
   {error&&<output>{error}</output>}
   {data&&<>
    <b>{data.summary}</b>
    {data.entries.map(x=><label key={x.shot}>
     <input type="checkbox" checked={chosen.includes(x.shot)} disabled={String(x.before)===String(x.after)} onChange={e=>choose(e.target.checked?[...chosen,x.shot]:chosen.filter(id=>id!==x.shot))}/>
     {x.shot} · {x.method} {x.score??''} {x.reason} · {tc(x.before[1])} → {tc(x.after[1])} {s.assets.find(a=>a.id===x.after[0])?.name}
    </label>)}
    <button disabled={!chosen.length||data.rev!==c.rev} onClick={()=>{if(confirm('保留一份精剪前版本，并修改选中画面的源入点？'))c.send('applyPrecision',{token:data.token,chosen,confirmed:true})}}>仅采用勾选项</button>
   </>}
  </fieldset>
 </details>
}
