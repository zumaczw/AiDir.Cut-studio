import {useState,useEffect} from 'react'
type Entry={id:string,name:string,key?:string,count:number,rev:string}
export function LegacyLibrary(){
 const [items,set]=useState<Entry[]>([]),[message,M]=useState(''),[busy,B]=useState(false)
 async function request(item?:Entry){
  B(true);M('')
  try{
   const r=await fetch('/dir/cut',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({op:'library',uid:item?.id,rev:item?.rev})})
   const d=await r.json()
   if(!r.ok)throw Error(d.error)
   if(d.key)location.assign('/?project='+d.key)
   else set(d.items)
  }catch(e){M(String(e))}finally{B(false)}
 }
 useEffect(()=>{void request()},[])
 return <><h2>旧版剪辑计划 · {items.length}</h2><p>迁入时保留旧计划与原片路径。已关联的项目可直接打开，独立副本单独保存。</p>
 <output>{message}</output>
 {items.map(x=><div className="cutbox" key={x.id}><strong>{x.name}</strong>　{x.count} 镜　
 {x.key&&<a href={'/?project='+x.key}>打开关联作品</a>}　<button disabled={busy} onClick={()=>request(x)}>迁入独立副本</button></div>)}</>
}
