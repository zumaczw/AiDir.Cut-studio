import {useEffect,useState} from 'react'
import {effort} from './Effort'
const controlled=new Set(['splitScript','planCut','produceCut','director','analyzeSources'])
const stages:Record<string,string>={splitting:'拆解画面',sources:'核对直连素材',ranking:'检索候选并铺轨',beforeAgent:'准备看图选片',selected:'已保存选片断点',beforeCommit:'正在创建工作台项目',pausing:'正在等待安全断点',paused:'已暂停',stopping:'正在中止后续步骤'}
export async function control(requestId:string,action:string,key='',plan=false){
 if(action==='stop'&&!confirm('中止后续步骤？已保存的项目和剪辑断点保留，已发出的请求仍可能计费，未采用的返回内容可能被放弃。'))return
 try{
  const res=await fetch('/dir/flow',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({op:plan?'authorControl':'taskControl',action,key,requestId,confirmed:true}),signal:AbortSignal.timeout(10000)})
  if(!res.ok)throw Error((await res.json()).error||'操作失败')
 }catch(e){alert(String(e))}
}
export const labels:Record<string,string>={splitScript:'脚本分批细拆',voiceMap:'读取本机配音剪辑点',variant:'生成独立剪辑版本',energyCurve:'本机分析配乐能量',promptAssist:'优化创作提示词',precision:'本机动作与剪点分析',graphic:'包装与花字预览',arrangeDesk:'编排补镜与声音',captionRead:'读取原声与已采用配音',captionProof:'校对字幕',artRender:'确认渲染可编辑作品',artDraft:'创建可编辑工程',artPolish:'精修副本',recommendVoice:'音色推荐',voiceDirection:'Agent 配音指导',voiceBatch:'分镜配音',cloneVoice:'本机生成克隆音',speakClone:'按台词生成配音',soundVoices:'读取已有音色',review21:'审片与返修',chat20:'导演对话',tool20:'生成参考片段',motionCode:'Agent 编写动画',remotion:'Remotion 本机渲染',director:'编排分镜',repair:'返修建议',learn:'复盘',translate:'字幕翻译',vision:'看图选镜',image:'生成图片',analyzeSources:'分析画面',linkMedia:'分析入库',buildCut:'匹配分镜',previewMovie:'合成预览',planCut:'方案自动粗剪',deepCut:'深度审片',produceCut:'制作粗剪',asr:'识别语音',reference:'分析参考片',mediaJob:'提交生成任务'}
export function tracked(op:string){return location.hostname === "127.0.0.1"&&Object.hasOwn(labels,op)}
type Ticket={requestId:string,op:string,key:string,start:number,rev?:string}
type Reply={interrupted?:boolean,phase?:string,error?:string,result?:unknown}
const slot='dir.task.v1'
function read():Ticket|undefined{
 try{
  const k=new URLSearchParams(location.search).get('project')
  const cached=k?localStorage.getItem(slot+'.'+k):null
  return JSON.parse(sessionStorage.getItem(slot)||cached||'null')||undefined
 }catch{return}
}
function clearTicket(t:Ticket){
 sessionStorage.removeItem(slot)
 try{const k=slot+'.'+t.key;if(JSON.parse(localStorage.getItem(k)||'null')?.requestId===t.requestId)localStorage.removeItem(k)}catch{}
}
let live=false
function notify(ticket?:Ticket,message='',result?:unknown){
 window.dispatchEvent(new CustomEvent('dir-task',{detail:{ticket,message,result}}))
}
async function watch(t:Ticket,body?:object):Promise<unknown>{
 let first=body,misses=0
 live=true
 const label=labels[t.op]
 notify(t,'正在连接')
 try{
  for(;;){
   const data=first?{...first,op:t.op,requestId:t.requestId}:{op:'taskStatus',requestId:t.requestId}
   first=undefined
   let r:Reply
   try{
    const res=await fetch('/dir/flow',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),signal:AbortSignal.timeout(10000)})
    r=await res.json()
    if(!res.ok&&res.status!==409)throw Error()
    if(!res.ok)r.phase='failed'
    misses=0
   }catch{
    if(++misses>=4){notify(t,'连接中断');throw Error('请查询原任务，不要重复提交')}
    notify(t,'断线，正在查询原任务');await new Promise(resolve=>setTimeout(resolve,1800));continue
   }
   if(!r.phase||['ready','missing','failed'].includes(r.phase)){
    const recovered=!body
    const localVoice=t.op==='voiceBatch'||t.op==='cloneVoice'||t.op==='speakClone'
    if((localVoice||!recovered||r.phase!=='ready')&&read()?.requestId===t.requestId)clearTicket(t)
    if(r.interrupted&&t.op==='previewMovie'&&t.rev&&t.key===new URLSearchParams(location.search).get('project')){
     notify(t,'正在重建中断的本机预览')
     live=false
     return submitTask('previewMovie',{key:t.key,rev:t.rev})
    }
    if(r.phase==='missing'||r.phase==='failed'){
     const message=r.error||'原任务不存在或已过期，未重新提交'
     notify(t,message,null);throw Error(message)
    }
    const result=r.phase?r.result:r
    if(recovered&&localVoice&&r.phase==='ready'){
     const voice=(result as {voice?:{id:string,referenceId:string,role:string,engine?:string}})?.voice
     if(voice){
      const prefix='dir-cast-'+t.key+'-'+voice.role
      localStorage.setItem(prefix,voice.referenceId)
      localStorage.setItem(prefix+'-clone',voice.id)
      localStorage.setItem(prefix+'-engine',voice.engine||'gpt')
     }
     notify(t,'已恢复结果',result)
     notify()
    }else if(recovered)notify(t,'已恢复结果',result)
    else notify()
    return result
   }
   notify(t,/^(拆镜|选片|配音) /.test(r.phase)?r.phase:(stages[r.phase]||label+'中'))
   if(r.phase!=='paused'&&Date.now()-t.start>1800000&&body){notify(t,'连接中断');throw Error('等待超时，请查询原任务')}
   await new Promise(resolve=>setTimeout(resolve,1500))
  }
 }finally{live=false}
}
export async function submitTask<T>(op:string,body:object):Promise<T>{
 if(live||read())throw Error('请先查看工作台当前任务，未重复提交')
 const t={requestId:crypto.randomUUID().replaceAll('-',''),op,key:(body as {key?:string}).key||'',rev:(body as {rev?:string}).rev,start:Date.now()}
 sessionStorage.setItem(slot,JSON.stringify(t))
 if(t.key)try{localStorage.setItem(slot+'.'+t.key,JSON.stringify(t))}catch{}
 return await watch(t,effort()==='low'?body:{...body,effort:effort()}) as T
}
export function TaskProgress(){
 const [status,show]=useState<{ticket:Ticket,message:string,result?:{code?:string,text?:string,project?:string,srt?:string}|null}>()
 const [now,tick]=useState(Date.now)
 useEffect(()=>{
  function update(e:Event){show((e as CustomEvent).detail)}
  window.addEventListener('dir-task',update)
  const t=read()
  if(t&&!live)void watch(t).catch(()=>{})
  return ()=>window.removeEventListener('dir-task',update)
 },[])
 useEffect(()=>{
  if(!status?.ticket||status.result!==undefined)return
  const timer=setInterval(()=>tick(Date.now()),1000)
  return ()=>clearInterval(timer)
 },[status])
 if(!status?.ticket)return null
 const {ticket:t,message,result}=status
 const href=result?.project||t.key
 return <aside role="status" style={{position:'fixed',right:16,bottom:18,zIndex:1200,padding:14,background:'#eef6ff',color:'#134688',boxShadow:'0 2px 18px #1234',borderRadius:10,maxWidth:'min(420px,90vw)',maxHeight:'42vh',overflow:'auto'}}>
 <b>{labels[t.op]}</b> · {message} {result===undefined&&Math.max(0,Math.floor((now-t.start)/1000))+' 秒'}
 {controlled.has(t.op)&&result===undefined&&!['连接中断','正在创建工作台项目','正在中止后续步骤','正在连接'].includes(message)&&<div>
  {['已暂停','正在等待安全断点'].includes(message)?<button onClick={()=>void control(t.requestId,'resume',t.key)}>继续原任务</button>:<button onClick={()=>void control(t.requestId,'pause',t.key)}>暂停到下一断点</button>}
  <button onClick={()=>void control(t.requestId,'stop',t.key)}>中止后续步骤</button>
  {message==='已暂停'&&<small>暂停最长 30 分钟。已提交的请求不会重复发送。</small>}
 </div>}
 {message==='连接中断'&&<button onClick={()=>{if(!live)void watch(t).catch(()=>{})}}>查询原任务</button>}
 {result&&<><pre style={{whiteSpace:'pre-wrap'}}>{result.code||result.text||result.srt||JSON.stringify(result,null,2).slice(0,1200)}</pre>
 <button onClick={()=>void navigator.clipboard.writeText(result.code||result.text||result.srt||JSON.stringify(result))}>复制结果</button>
 {/^[a-f0-9]{32}$/.test(href)&&<a href={'/?project='+href+'&workspace=edit'}>打开对应工程</a>}</>}
 {result!==undefined&&<button onClick={()=>{if(read()?.requestId===t.requestId)clearTicket(t);show(undefined)}}>关闭</button>}
 </aside>
}
