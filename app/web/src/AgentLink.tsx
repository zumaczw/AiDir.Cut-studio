import {useEffect,useState,useRef} from "react"
type Usage={scope?:string,spent?:number|null,metered?:boolean,minutes?:number,day?:string,revision?:number,paused:boolean,total?:number|null,notice?:string,reason?:string,account?:number}
type State={online:boolean,status:string,agent:string,epoch?:number,scope?:string}
export function AgentLink(){
 const [key,setKey]=useState(""),[state,set]=useState<State>(),[retry,bump]=useState(0)
 const last=useRef(0)
 const [usage,setUsage]=useState<Usage>(),[working,submit]=useState(false),[message,explain]=useState('')
 const meter=useRef<HTMLDialogElement>(null),scope=useRef(key),tick=useRef(0)
 scope.current=key
 useEffect(()=>{
  let stopped=false
  const reload=async()=>{
   const serial=++tick.current
   const r=await fetch('/dir/usage',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key})})
   if(!r.ok)return
   const data=await r.json()
   if(!stopped&&tick.current===serial&&scope.current===key)setUsage(data)
  }
  setUsage(undefined);explain('');meter.current?.close?.()
  void reload().catch(()=>{})
  const timer=setInterval(()=>void reload().catch(()=>{}),12000)
  return ()=>{stopped=true;clearInterval(timer)}
 },[key])
 async function toggle(){
  if(!usage?.day||working||usage.scope&&usage.scope!==(key||'home'))return
  const action={op:usage.paused?'resume':'pause',day:usage.day,revision:usage.revision}
  submit(true);explain('')
  ++tick.current
  try{
   const r=await fetch('/dir/usage',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key,action})})
   const data=await r.json()
   if(scope.current!==key)return
   if(!r.ok)throw Error(data.error||'用量已更新，请核对后重试')
   ++tick.current
   setUsage(data);explain(data.paused?'后续导演请求已暂停。':'已允许后续导演请求，未重发历史任务。')
  }catch(e){if(scope.current===key)explain(String(e))}finally{submit(false)}
 }
 useEffect(()=>{
  if(!usage?.notice)return
  const id='ds-warn-'+key+usage.day+usage.notice
  if(sessionStorage.getItem(id))return
  sessionStorage.setItem(id,'1')
  alert(usage.paused?'本轮导演调用已暂停。'+(usage.reason||'请检查用量'):'本轮导演用量估算已超过 8%，请留意账户额度。')
 },[key,usage])
 useEffect(()=>{
  function project(e:Event){setKey((e as CustomEvent<string>).detail||"")}
  window.addEventListener("aicut-project",project)
  return ()=>window.removeEventListener("aicut-project",project)
 },[])
 useEffect(()=>{
  let stop=false,timer=0,delay=2000,pending=false
  async function poll(){
   if(stop||pending)return
   pending=true;clearTimeout(timer)
   let result:State
   try{
    const force=retry!==last.current
    last.current=retry
    const r=await fetch('/dir/agent',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key,force}),signal:AbortSignal.timeout(35000)})
    if(!r.ok)throw Error()
    result=await r.json()
   }catch{result={agent:'Agent',online:false,status:'本机服务不可用'}}
   if(stop)return
   set(result);pending=false
   delay=result.online?12000:Math.min(60000,delay*2)
   timer=window.setTimeout(poll,delay)
  }
  set(undefined);void poll()
  window.addEventListener('focus',poll);window.addEventListener('online',poll)
  return ()=>{stop=true;clearTimeout(timer);window.removeEventListener('focus',poll);window.removeEventListener('online',poll)}
 },[key,retry])
 return <div className="ds-link"><button id="agentStatus" data-online={state?.online||false} style={{color:state?.online?'#78e1ba':'#ecb568',fontSize:12}} title={'点击重新检测 · '+(state?.scope||'工作台')+' · 本机连接不自动发送项目'} onClick={()=>bump(n=>n+1)}>
 {state?.online?'●':'○'} Agent · {state?.online?'已连接':state?.status||'检测中'}
 </button>
 <button type="button" className="ds-meter" title="查看导演请求用量、阈值与暂停状态" aria-haspopup="dialog" onClick={()=>{explain('');meter.current?.showModal()}}>{usage?.paused?'已暂停':usage?.total==null?'用量待测':('约 '+usage.total.toFixed(1)+'%')}</button>
 <dialog ref={meter} className="ds-quota" aria-label="Agent 用量管理">
  <h2>Agent 用量管理</h2>
  <p>{key?'当前项目':'新建与首页'}　{usage?.day||'暂无今日记录'}</p>
  <p><strong>{usage?.paused?'已暂停':usage?.day?'允许提交':'正在检查用量'}</strong>　{usage?.reason}</p>
  <p>今日估计用量　<b>{usage?.total==null?'尚无数据':usage.total.toFixed(2)+'%'}</b></p>
  {usage?.metered===false?<p>当前适配器没有提供用量数据。可手动暂停，外部服务费用请查看相应账户。</p>:<>
   {usage?.spent!=null&&<p>本轮估计用量　{usage.spent.toFixed(2)}%</p>}
   {usage?.account!=null&&<p>账户窗口已用　{usage.account}%{usage.minutes?' · '+usage.minutes+' 分钟':''}</p>}
   <p>本轮超过 8% 提醒，超过 15% 暂停。恢复会开启新一轮，当日累计保留。</p>
   <p>按本机导演请求前后的账户变化估算，可能包含同账户并发用量。没有采样时显示尚无数据。</p>
  </>}
  <p>仅控制本范围后续的导演调用。已发出的请求可能继续执行，不含外部媒体服务。本机剪辑仍可用。</p>
  {message&&<p role="status">{message}</p>}
  <footer><button type="button" onClick={()=>meter.current?.close()}>{usage?.paused?'保持暂停并关闭':'关闭'}</button>
   <button disabled={!usage?.day||working} type="button" onClick={()=>void toggle()}>{working?'正在更新':usage?.paused?'重新开启 Agent':'暂停 Agent 消耗'}</button></footer>
 </dialog></div>
}
