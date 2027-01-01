export type Cue=[number,number,string]
const pad=(n:number,len=2)=>String(n).padStart(len,'0')
function timestamp(seconds:number){
 const ms=Math.round(seconds*1000)
 if(!Number.isFinite(ms)||ms<0)throw Error('字幕时间无效')
 return pad(Math.floor(ms/3600000))+':'+pad(Math.floor(ms/60000)%60)+':'+pad(Math.floor(ms/1000)%60)+','+pad(ms%1000,3)
}
export function toSrt(lines:Cue[]){
 return lines.map(([a,z,t],i)=>[i+1,timestamp(a)+' --> '+timestamp(z),t].join('\n')).join('\n\n')+'\n'
}
export function readSrt(body:string,totalFrames:number):Cue[]{
 const parts=body.replace(/^\uFEFF/,'').replace(/\r\n?/g,'\n').trim().split(/\n[ \t]*\n+/)
 if(!body.trim()||parts.length>5000)throw Error('请检查字幕内容，单次最多 5000 条')
 function seconds(text:string){
  const m=text.trim().match(/^(\d{1,3}):([0-5]\d):([0-5]\d)[,.](\d{1,3})$/)
  if(!m)return NaN
  return Number((+m[1]*3600+ +m[2]*60+ +m[3]+Number('0.'+m[4])).toFixed(3))
 }
 let end=0
 return parts.map((part,i)=>{
  const lines=part.split('\n')
  if(/^\d+$/.test(lines[0].trim()))lines.shift()
  const range=lines.shift()!.split('-->')
  const [a,b]=range.map(seconds)
  const start=Math.round(a*30),stop=Math.round(b*30)
  const value=lines.join('\n').trim()
  if(range.length!==2||!(end<=start&&start<stop&&stop<=totalFrames)||!value||value.length>500)
   throw Error('第 '+(i+1)+' 条字幕的文字或时间无效，请检查重叠、片长和帧精度')
  end=stop
  return [a,b,value]
 })
}
export function fixText(lines:Cue[],from:string,to:string):Cue[]{
 return lines.map(([a,z,t])=>[a,z,from?t.split(from).join(to):t])
}
export type Member={role:string,cloneId:string}
export const speakers=(role:string)=>Array.from(new Set(role.split(/[、+＋]/).map(v=>v.trim()).filter(Boolean)))
export function groupBindings(key:string,role:string,bank?:{role:string,id:string}[]):Member[]|undefined{
 const names=speakers(role)
 if(names.length<2)return
 return names.map(name=>{
  const saved=localStorage.getItem('dir-cast-'+key+'-'+name+'-clone')
  if(saved&&(!bank||bank.some(v=>v.id===saved)))return {role:name,cloneId:saved}
  return {role:name,cloneId:''}
 })
}
export const groupKey=(cast:Member[])=>cast.every(x=>x.cloneId)?cast.map(x=>x.cloneId).join('+'):''
type VoiceJob={castKey?:string,kind:string,status:string,shot:string,text:string,cloneId?:string,role?:string,style?:string,voiceId?:string}
export function lineStatus(jobs:VoiceJob[],shot:string,text:string,role:string,voice?:string,style?:string):keyof typeof lineLabels{
 const history=jobs.filter(j=>j.kind==='voice'&&j.shot===shot&&j.status==='ready')
 if(!history.length)return 'missing'
 const match=history.some(j=>j.text.trim()===text.trim()&&(!j.role||j.role===role)&&(!voice||j.cloneId===voice||j.voiceId===voice||j.castKey===voice)&&(style===undefined||(j.style||'')===style))
 return match?'ready':'modified'
}
export const lineLabels={ready:'已有候选',missing:'未生成',modified:'已修改'}
