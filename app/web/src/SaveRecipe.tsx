import {useState} from 'react'
import {post} from './Direction'
import type {State} from './director_workspace/LocalCut'

export function SaveRecipe({c}:{c:State}){
 const [name,title]=useState(''),[principle,write]=useState(''),[busy,wait]=useState(false),[message,report]=useState('')
 if(!c.plan?.shots.length)return null
 async function store(){
  wait(true);report('')
  try{
   await post('rhythms',{action:'learn',name,principle,key:c.key,rev:c.rev,confirmed:true})
   report('已保存。新项目从参考视频套用，也可以在动作与卡点预览同一节奏。')
  }catch(e){report(String(e))}finally{wait(false)}
 }
 return <details className="ds-extra">
  <summary>将当前序列沉淀为剪辑经验</summary>
  <fieldset className="ds-tools" disabled={busy||c.busy}>
   <label>经验名称<input maxLength={60} placeholder="如 展会现场与采访" value={name} onChange={e=>title(e.target.value)}/></label>
   <label>可复用的剪辑原则<textarea rows={3} maxLength={700} value={principle} onChange={e=>write(e.target.value)} placeholder="保留完整问答，在停顿处切到交流特写。"/></label>
   <small>仅在本机跨项目保存以上文字和 {c.plan.shots.length} 个镜头的时长。请省略人名、私密资料和原片路径。</small>
   <button type="button" disabled={!name.trim()} onClick={()=>void store()}>保存到 Skill 经验库</button>
   {message&&<output>{message}</output>}
  </fieldset>
 </details>
}
