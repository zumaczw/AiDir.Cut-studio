import {useState} from 'react'
import {post} from './Direction'
import {tc} from './Lanes'
import type {State} from './director_workspace/LocalCut'
type Timing={frame:number,frames:number}
type MapData={token:string,rows:(Timing&{source:number,name:string})[],shots:(Timing&{id:string})[],total:number,length:number,replace:boolean}

export function SoundMap({c}:{c:State}){
 const [path,setPath]=useState(''),[base,folder]=useState(''),[follow,adapt]=useState(false),[replace,allow]=useState(false)
 const [busy,wait]=useState(false),[message,report]=useState(''),[data,show]=useState<{query:string,map:MapData}>()
 const request={path,base,follow,replace,key:c.key,rev:c.rev}
 const query=JSON.stringify(request)
 const result=data?.query===query?data.map:undefined
 async function run(cmd:string){
  wait(true);report('')
  try{
   if(cmd==='preview'){
    show(undefined)
    show({query,map:await post<MapData>('voiceMap',request)})
   }else{
    const r=await post<{path:string}>('pick',{soundMap:true,folder:cmd==='dir'})
    if(r.path)(cmd==='dir'?folder:setPath)(r.path)
   }
  }catch(e){report(String(e))}finally{wait(false)}
 }
 return <details className="ds-extra">
  <summary>本地配音路径或剪辑点表</summary>
  <fieldset className="ds-tools" disabled={c.busy||busy}>
   <label>本机音频或 CSV<input value={path} onChange={e=>setPath(e.target.value)} placeholder="粘贴完整路径"/></label>
   <button onClick={()=>void run('file')}>选择本地配音或剪辑点表</button>
   {/\.csv"?$/i.test(path.trim())&&<>
    <small>UTF-8 表头为 来源、源入秒、源出秒、试听入秒、试听出秒。来源填相对路径，试听区间从 0 秒连续排列。</small>
    <label>来源目录<input value={base} placeholder="默认 CSV 所在文件夹" onChange={e=>folder(e.target.value)}/></label>
    <button onClick={()=>void run('dir')}>选择来源目录</button>
   </>}
   <label><input type="checkbox" checked={follow} onChange={e=>adapt(e.target.checked)}/>按配音总长调整画面</label>
   <label><input type="checkbox" checked={replace} onChange={e=>allow(e.target.checked)}/>允许替换已有 A1 片段</label>
   <button disabled={!path.trim()} onClick={()=>void run('preview')}>预览音画铺排</button>
   {result&&<>
    <small>画面 {tc(result.total)} · 配音 {tc(result.length)} · {result.replace?'替换 A1':'采用到 A1'}</small>
    <details><summary>查看 {result.rows.length} 段声音和 {result.shots.length} 个画面剪点</summary>
    {result.rows.map(x=><p key={x.frame}>{tc(x.frame)} – {tc(x.frame+x.frames)}　{x.name} · 源 {tc(x.source)}</p>)}
    {result.shots.map(x=><p key={x.id}>{x.id}　{tc(x.frame)} – {tc(x.frame+x.frames)}</p>)}</details>
    <button onClick={()=>{if(confirm('确认按所选区间铺排到工作台 A1？'+(result.replace?'这将替换原 A1，保留剪辑历史。':'')))c.send('voiceMapApply',{...request,confirmed:true,token:result.token})}}>确认按预览铺排</button>
   </>}
   {message&&<output>{message}</output>}
  </fieldset>
 </details>
}
