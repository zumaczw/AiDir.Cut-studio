import {useState} from 'react'
const options={low:'低',medium:'中',high:'高',xhigh:'很高',max:'最高'}
const pref='ds-effort-v1'
export function effort(){
 try{const v=localStorage.getItem(pref); if(v&&Object.hasOwn(options,v))return v}catch{}
 return 'low'
}
export function Effort(){
 const [value,set]=useState(effort)
 return <details>
  <summary>Agent 推理强度 · {options[value as keyof typeof options]}</summary>
  <label>推理强度
  <select value={value} onChange={e=>{const v=e.target.value;set(v);localStorage.setItem(pref,v)}}>
    {Object.entries(options).map(([k,v])=><option key={k} value={k}>{v}</option>)}
  </select></label>
  <small>用于本机导演、提示词和选镜。较高强度可能增加等待和用量。图片生成及不支持此参数的适配器沿用自身设置。</small>
 </details>
}
