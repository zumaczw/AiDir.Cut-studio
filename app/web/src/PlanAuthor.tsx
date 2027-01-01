import { useEffect, useRef, useState } from 'react'

import {effort} from './Effort'
import {control} from './TaskProgress'
type Result = {text:string, title?:string}
type ResponseData = Partial<Result> & {phase?:string, elapsed?:number, error?:string}
type Inputs = {
  idea:string, describe:(idea:string)=>void, title:string, plan:string, ratio:string,
  languages:string[], onApply:(result:Result)=>void, onUndo?:()=>void
}
const receipt='dir.home.planTask'
function readTicket(){
  try {
    const token=sessionStorage.getItem(receipt)
    return token && /^[0-9a-f]{32}$/.test(token)?token:''
  } catch {return ''}
}
export function forgetPlan(){
  try {sessionStorage.removeItem(receipt)} catch { /* private session */ }
}
const stages:Record<string,string>={
  paused:'已暂停，30 分钟内可续作',pausing:'等待当前请求完成，再暂停',stopping:'正在中止后续步骤',
  submitting:'正在提交创意', starting:'工作台已接收', queued:'正在等待其他 Agent 任务完成',
  connecting:'正在等待 Agent 响应', generating:'Agent 正在生成完整导演方案',
  recovering:'正在查找上次的生成结果', checking:'正在重新查询原任务',
}
async function send(requestId:string, text?:string):Promise<ResponseData>{
  const abort=new AbortController()
  const timeout=window.setTimeout(()=>abort.abort(),8000)
  try{
    const res=await fetch('/dir/flow',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify(text?{op:'author',requestId,text,confirmed:true,...(effort()==='low'?{}:{effort:effort()})}:{op:'authorStatus',requestId}),
      signal:abort.signal})
    const data=await res.json()
    if(!res.ok){
      if(res.status===409)return {phase:'failed',error:data.error}
      throw Error()
    }
    if(!data.phase && !data.text)throw Error()
    return data
  } finally {window.clearTimeout(timeout)}
}

// Only a random receipt goes into the tab. Local results can be recovered with that receipt.
export function PlanAuthor(props:Inputs){
  const {idea,describe,plan,title,ratio,languages,onApply,onUndo}=props
  const context=JSON.stringify({片名:title,方向:idea,画幅:ratio,旁白语言:languages,创作方式:'导演方案'})
  const [token,track]=useState(readTicket)
  const [phase,setPhase]=useState(token?'recovering':'')
  const [elapsed,tick]=useState(0)
  const [error,fail]=useState('')
  const [ready,offer]=useState<Result>()
  const [recovery,canRecover]=useState(true)
  const [attempt,recheck]=useState(0)
  const initial=useRef<{context:string,plan:string}|undefined>(undefined)
  const current=useRef({context,plan,onApply})
  const start=useRef<Promise<ResponseData>|undefined>(undefined)
  const active=Boolean(token && !ready && !error && phase!=='applied')
  useEffect(()=>{current.current={context,plan,onApply}})
  useEffect(()=>{
    if(!active)return
    const timer=window.setInterval(()=>tick(n=>n+1),1000)
    return ()=>window.clearInterval(timer)
  },[active])
  useEffect(()=>{
    if(!token)return
    let stopped=false, failures=0, timer=0
    let deadline=Date.now()+420000
    const pause=()=>fail('暂时查不到进度，任务可能仍在运行。查询原任务不会重新生成。')
    function poll(){
      if(Date.now()>=deadline){pause();return}
      timer=window.setTimeout(()=>void check(send(token)),1500)
    }
    async function check(request:Promise<ResponseData>){
      let data:ResponseData
      try{data=await request}
      catch{
        if(stopped)return
        if(++failures>=3){pause();return}
        setPhase('checking');poll();return
      }
      if(stopped)return
      if(data.phase==='missing'&&failures===1&&initial.current){failures++;poll();return}
      if(data.phase==='paused')deadline=Date.now()+420000
      failures=0
      if(typeof data.elapsed==='number')tick(data.elapsed)
      if(data.phase==='missing'||data.phase==='failed'){
        fail(data.error||'未找到原任务，工作台可能已重启或结果已过期。')
        forgetPlan();track('');return
      }
      if(data.phase==='ready'||(!data.phase&&data.text)){
        if(!data.text?.trim()||data.text.length>50000){
          fail('生成内容为空或超过 5 万字，原文已保留。');forgetPlan();track('');return
        }
        const result={text:data.text,title:data.title}
        const latest=current.current
        if(initial.current?.context===latest.context && initial.current.plan===latest.plan){
          latest.onApply(result);setPhase('applied')
        }else{
          offer(result);setPhase('ready')
        }
        return
      }
      setPhase(data.phase||'checking')
      poll()
    }
    void check(start.current || send(token))
    start.current=undefined
    return ()=>{stopped=true;window.clearTimeout(timer)}
  },[token,attempt])

  function submit(){
    if(active||ready||start.current||!idea.trim())return
    if(!confirm('将创作想法、片名、画幅和旁白语言交给 Agent 生成方案，会使用 Agent 账户额度。继续吗？'))return
    const id=crypto.randomUUID().replaceAll('-','')
    try {sessionStorage.setItem(receipt,id);canRecover(true)}catch{canRecover(false)}
    initial.current={context,plan}
    start.current=send(id,context)
    fail('');tick(0);setPhase('submitting');track(id)
  }
  function dismiss(){
    forgetPlan();track('');offer(undefined);setPhase('');fail('')
  }
  return <div className="dc-field">
    <label htmlFor="dc-idea">创作想法</label>
    <div className="dc-row">
      <input id="dc-idea" placeholder="想拍一条怎样的视频？例如，做一支 60 秒的展会纪实短片"
        value={idea} onChange={e=>describe(e.target.value)}/>
      <button type="button" className="dc-ai" disabled={!idea.trim()||active||!!ready||!!(token&&error)}
        onClick={submit}>{active?'正在生成…':'✧ Agent 自动填充'}</button>
      {onUndo&&<button type="button" onClick={()=>{if(phase==='applied')dismiss();onUndo()}}>撤销</button>}
    </div>
    {active&&<div className="dc-author busy">
      <strong role="status">{stages[phase]||'正在查询任务进度'}</strong>
      <time>已等 {elapsed} 秒</time>
      {!['submitting','stopping'].includes(phase)&&<div>
       {['paused','pausing'].includes(phase)?<button type="button" onClick={()=>void control(token,'resume','',true)}>继续原任务</button>:<button type="button" onClick={()=>void control(token,'pause','',true)}>暂停到下一断点</button>}
       <button type="button" onClick={()=>void control(token,'stop','',true)}>中止后续步骤</button>
      </div>}
      <small>{elapsed>=60?'长方案需要更多时间。':''}可以继续编辑，手动修改会保留。{recovery?'同一标签页刷新后可找回任务。':'请保留此页，浏览器禁用了恢复功能。'}</small>
    </div>}
    {error&&<div className="dc-author dc-row failed" role="alert">
      <span>{error} 未自动重试生成。</span>
      {token&&<><button type="button" onClick={()=>{fail('');setPhase('checking');recheck(n=>n+1)}}>查询原任务</button>
        <button type="button" onClick={()=>{if(confirm('仅移除本页的任务记录，后台可能仍在处理。继续吗？'))dismiss()}}>移除记录</button></>}
    </div>}
    {ready&&<div className="dc-author dc-row" role="status">
      <span>已取回方案《{ready.title||'未命名'}》 · {ready.text.length} 字，当前内容已保留。</span>
      <button type="button" onClick={()=>{onApply(ready);offer(undefined);setPhase('applied')}}>填入方案</button>
      <button type="button" onClick={dismiss}>忽略</button>
    </div>}
    {phase==='applied'&&!error&&<div className="dc-author" role="status">
      方案已填入，可继续编辑。{!languages.length?'请选择旁白语言后创建项目。':'核对后可创建项目。'}
    </div>}
  </div>
}
