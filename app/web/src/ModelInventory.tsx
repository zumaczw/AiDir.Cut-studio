import {useEffect,useState} from 'react'
import {post} from './Direction'

type Entry={id:string,name:string,purpose:string,size:number,ready:boolean}
export function sizeLabel(bytes:number){
 if(bytes<1024*1024)return (bytes/1024).toFixed(1)+' KiB'
 if(bytes<1024*1024*1024)return (bytes/1024**2).toFixed(1)+' MiB'
 return (bytes/1024**3).toFixed(2)+' GiB'
}

export function ModelInventory(){
 const [models,set]=useState<Entry[]>()
 const [error,fail]=useState('')
 const [request,again]=useState(0)
 useEffect(()=>{
  if(!request)return
  let alive=true
  fail('')
  set(undefined)
  post<{models:Entry[]}>('modelInventory').then(data=>{
   if(!Array.isArray(data.models))throw Error('请刷新工作台后再试')
   if(alive)set(data.models)
  }).catch(e=>{if(alive)fail(String(e))})
  return ()=>{alive=false}
 },[request])
 return <details className="a-models" onToggle={e=>{if(e.currentTarget.open)again(n=>n+1)}}>
  <summary>本机模型{models&&<span>{models.filter(m=>m.ready).length} / {models.length} 组已检测到</span>}</summary>
  {models?<><ul>{models.map(m=><li key={m.id}>
   <div><b>{m.name}</b>{m.ready?<span>{sizeLabel(m.size)}</span>:<em>文件待检查</em>}</div>
   <p>{m.purpose}</p></li>)}</ul>
   <footer>模型文件共 {sizeLabel(models.reduce((n,m)=>n+m.size,0))} <button type="button" onClick={()=>again(n=>n+1)}>重新检测</button></footer>
   <small>只检查本机文件，不加载权重。旁白只用 Qwen，完成后释放显存。旧模型与运行环境不计入总量。</small></>:
   error?<div role="alert">{error} <button type="button" onClick={()=>again(n=>n+1)}>重试</button></div>:<p role="status">正在检查模型文件…</p>}
 </details>
}
