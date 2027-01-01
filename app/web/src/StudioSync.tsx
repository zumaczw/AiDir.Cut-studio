import {useEffect,useRef,useState} from 'react'
import {usePopup,Glyph} from './StudioChrome'
import type {State} from './director_workspace/LocalCut'

export function StudioSync({c}:{c:State}){
 const [prompt,show]=useState(''), once=useRef(false)
 const last=c.sync
 const {open,set,ref,trigger}=usePopup()
 useEffect(()=>set(false),[c.rev,c.key])
 useEffect(()=>{
  if(!c.plan||c.busy||once.current)return
  once.current=true
  const q=new URL(location.href), intent=q.searchParams.get('intent')
  if(!['append','sync'].includes(intent||''))return
  const valid=q.searchParams.get('revision')===c.rev&&q.searchParams.get('project')===c.key
  const ticket=new URLSearchParams(q.hash.slice(1)).get('studio-ticket')
  if(ticket)q.hash=''
  if(valid&&ticket)c.send('syncTicket',{intent,ticket})
  else show(valid?intent!:'expired')
  q.searchParams.delete('revision');q.searchParams.delete('intent')
  history.replaceState(history.state,'',q)
 },[c.rev,c.key,c.plan,c.busy])
 function run(intent:string){
  set(false);show('')
  c.send('syncStudio',{intent,explicit:true,generation:last?.generation||''})
 }
 return <div ref={ref} className="sync-line a-sync">
  <button ref={trigger} type="button" className="ds-primary" aria-expanded={open} aria-haspopup="true" disabled={!c.plan||c.busy} onClick={()=>set(!open)}>同步至剪映 <Glyph name={open?'up':'down'} size={14}/></button>
  {open&&<div className="a-sync-menu" role="group" aria-label="选择同步方式">
    <strong>确认同步范围</strong>
    <small title={last?.path}>{last?last.title+' · '+last.count+' 条时间线':'首次同步会创建剪映草稿并请求打开。'}</small>
    <button type="button" disabled={!c.plan||c.busy} onClick={()=>run('sync')}>{last?'更新已绑定时间线':'创建草稿并打开剪映'}</button>
    <button type="button" title={last?'保留原有时间线，在同一草稿追加一个版本':'首次同步后可在同一草稿中追加'} disabled={!last||c.busy||!c.plan} onClick={()=>run('append')}>同步至剪映新时间线</button>
    {!last&&c.delivery&&<button type="button" disabled={c.busy} onClick={()=>{set(false);c.send('linkDelivery')}}>关联本版旧草稿</button>}
    <small>{last?'追加时间线会保留之前的版本。':'首次同步后可在同一工程追加时间线。'}</small>
  </div>}
  {prompt&&<div className="sync-intent" role="alert">
   {prompt==='expired'?'Agent 链接已过期，请核对当前剪辑。':<>Agent 已完成本版剪辑。<button disabled={c.busy||(!last&&prompt==='append')} onClick={()=>run(prompt)}>确认{prompt==='append'?'追加时间线':'同步并打开剪映'}</button></>}
   <button onClick={()=>show('')}>留在工作台</button>
  </div>}
 </div>
}
