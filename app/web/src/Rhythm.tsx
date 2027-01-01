import {useEffect,useState} from 'react'
import {post,type Reference} from './Direction'
type Item={principle?:string,id:string,name:string,count:number,seconds:number,median:number,archived?:boolean}
type List={items:Item[],saved?:string,skipped?:number}
type ReferenceItem=Reference&Item
type Props={current?:Reference,take?:(r:ReferenceItem)=>void,choose?:(uid:string)=>void,disabled?:boolean}
export function Rhythm({current,take,choose,disabled}:Props){
 const [items,rows]=useState<Item[]>([]),[name,write]=useState(''),[active,set]=useState(''),[err,tell]=useState(''),[busy,wait]=useState(false)
 const [archived,show]=useState(false)
 const selected=items.find(x=>x.id===active)
 function select(id:string){set(id);choose?.(id)}
 async function request(action:string){
  wait(true);tell('')
  try{
   if(action==='use'){
    const result=await post<ReferenceItem>('rhythms',{action,id:active})
    take?.(result);tell('已套用「'+result.name+'」的节奏，不载入参考片画面。')
   }else{
    const data=current?{seconds:current.seconds,cuts:current.cuts,beats:current.beats}:undefined
    const result=await post<List>('rhythms',{action,id:active,name,data:action==='save'?data:undefined})
    rows(result.items)
    if(action==='save'){select(result.saved||'');tell('节奏已保存，仅包含镜长、剪点和节拍。')}
    else if(action!=='list')select('')
    if(result.skipped)tell('已跳过 '+result.skipped+' 条无法读取的节奏。')
   }
  }catch(e){tell(String(e))}finally{wait(false)}
 }
 useEffect(()=>{if(choose)void request('list')},[])
 const menu=<label>本机剪辑节奏库<select disabled={disabled||busy} value={active} onChange={e=>select(e.target.value)}><option value="">选择已保存节奏</option>
 {items.filter(a=>!a.archived||archived).map(a=><option key={a.id} value={a.id}>{a.archived?'已归档 · ':''}{a.name} · {a.count} 镜 · 中位 {a.median} 秒</option>)}</select></label>
 if(choose)return <>{menu}{selected?.principle&&<small>{selected.principle}</small>}{err&&<small role="status">{err}</small>}</>
 return <details onToggle={e=>{if(e.currentTarget.open)void request('list')}}>
 <summary>本机剪辑节奏库 · 保存与套用</summary>
 <fieldset className="ds-tools" disabled={busy||disabled}>
 {current&&<div className="ds-flex"><input aria-label="节奏名称" placeholder="节奏名称" maxLength={60} value={name} onChange={e=>write(e.target.value)}/>
 <button type="button" disabled={!name.trim()} onClick={()=>request('save')}>保存当前节奏</button></div>}
 {menu}
 {selected?.principle&&<small>剪辑原则 · {selected.principle}</small>}
 <div className="ds-flex">
 <button type="button" disabled={!selected||selected.archived} onClick={()=>request('use')}>套用节奏</button>
 <button type="button" disabled={!selected} onClick={()=>request(selected?.archived?'restore':'archive')}>{selected?.archived?'恢复':'归档'}</button>
 <label><input type="checkbox" checked={archived} onChange={e=>{show(e.target.checked);select('')}}/>含已归档</label>
 </div>
 <small>其他项目可复用剪点、节拍和已填写的原则。不会保存参考片、抽帧或文件路径。</small>
 {err&&<span role="status">{err}</span>}</fieldset></details>
}
