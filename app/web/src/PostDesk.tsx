import {Glyph} from './StudioChrome'
import {SoundMap} from './SoundMap'
import {SaveRecipe} from './SaveRecipe'
import {lineStatus,lineLabels,groupBindings,groupKey} from './editHelpers'
import type {Common} from './GenerateDesk'
import {Effort} from './Effort'
import {useEffect,useRef,useState} from 'react'
import {DecisionTools} from './DecisionTools'
import type {State,Shot,Linked} from './director_workspace/LocalCut'
import {pick,post} from './Direction'
import {tc} from './Lanes'
type Props={c:State,index:number,time:number,seek:(n:number)=>void}
const f=(t:number)=>Math.round(30*t)
function assets(c:State){
 return [...new Map([...(c.plan?.assets||[]),...c.catalog.items].map(a=>[a.id,a as Linked])).values()]
}
function clock(text:string){
 const t=text.trim().replace(/：/g,':')
 if(/^\d{8}$/.test(t))return clock(t.match(/../g)!.join(':'))
 if(!/^\d+:[0-5]\d:[0-5]\d:[0-2]\d$/.test(t))throw Error('请输入 时:分:秒:帧，帧位 00–29')
 const [h,m,s,n]=t.split(':').map(Number)
 return ((60*h+m)*60+s)*30+n
}
export function CutStation({c,index,time,seek}:Props){
 const s=c.plan!,v=s.shots[index],span=f(v.duration)
 const cache='ds-cut-draft:'+c.key+':'+v.slateId
 const [old]=useState(()=>{
  try{
   const item=JSON.parse(sessionStorage.getItem(cache)||'null')
   if(item?.rev===c.rev&&item?.id===v.id&&typeof item?.uid==='string'&&
      typeof item.start==='string'&&typeof item.end==='string'&&typeof item.query==='string'&&
      assets(c).some(x=>x.id===item.uid&&x.type!=='audio'))return item as {uid:string,start:string,end:string,query:string}
  }catch{/* ignore invalid temporary inputs */}
 })
 const [uid,choose]=useState(old?.uid??v.assetId),[start,mark]=useState(old?.start??tc(f(v.start))),[end,out]=useState(old?.end??tc(f(v.start)+span))
 const [query,write]=useState(old?.query??''),[msg,report]=useState(''),[busy,wait]=useState(false)
 const [replacing,showPicker]=useState(false),[aiReason,explain]=useState('')
 const [adjust,expand]=useState(!!old?.query)
 useEffect(()=>{
  if(uid===v.assetId&&start===tc(f(v.start))&&end===tc(f(v.start)+span)&&!query){
   sessionStorage.removeItem(cache)
  }else{sessionStorage.setItem(cache,JSON.stringify({rev:c.rev,id:v.id,uid,start,end,query}))}
 },[uid,start,end,query,c.rev,cache])
 const choices=assets(c).filter(a=>a.type!=='audio'),a=choices.find(x=>x.id===uid)
 const at=s.shots.slice(0,index).reduce((n,x)=>n+x.duration,0)
 function select(id:string,from?:number){
  const offset=from??(id===v.assetId?v.start:v.ranking.find(x=>x.id===id)?.start||0)
  choose(id);mark(tc(f(offset)));out(tc(f(offset)+span));explain('');report('');showPicker(false)
 }
 async function task(act:()=>Promise<void>){
  wait(true);report('')
  try{await act()}catch(e){report(String(e))}finally{wait(false)}
 }
 let offset=0
 try{offset=clock(start)}catch{}
 const alternate=uid!==v.assetId
 const candidate=v.ranking?.find(r=>r.id===uid)
 const suggestion=aiReason||(alternate?candidate?.warning||'核对源入点和出点，确认前后镜头的动作连贯。':
   v.visionReason||v.motionNote||v.visualBrief||
   (index===0?'开场先交代场景和主体，检查入点是否已稳定。':
   index===s.shots.length-1?'给结束动作留出停顿，确认尾帧没有截断台词。':'对照前后镜头，检查运动方向和动作是否连贯。'))
 return <div className="post-group a-cut-editor">
 <div className="a-source-card">
  {a&&<img alt="源入点预览" src={'/dir/frame/'+c.key+'/'+a.id+'/'+offset}/>}
  <div><b title={a?.path}>{a?.name||'原片待关联'}</b>
   <small>{a?.origin==='generated'?'本机生成':a?.type==='image'?'静帧':'原片直连'}　·　{alternate?'待替换':v.locked?'已锁定':'当前采用'}</small>
  </div>
  <button type="button" onClick={()=>showPicker(!replacing)} aria-expanded={replacing}>更换</button>
 </div>
 <details className="a-file-picker" open={replacing} onToggle={e=>showPicker(e.currentTarget.open)}>
  <summary>替换素材</summary>
  <label>替换素材<select aria-label="替换素材" value={uid} onChange={e=>select(e.target.value)}>
   {choices.map(x=><option key={x.id} value={x.id}>{x.id===v.assetId?'当前':v.ranking?.some(y=>y.id===x.id)?'候选':'素材库'} · {x.name}</option>)}</select></label>
  <small>素材时长　{a?.type==='image'?'静帧':tc(f(a?.duration||0))}</small>
  <div className="post-actions">
 <button disabled={busy} onClick={()=>task(async()=>{
  const path=await pick()
  if(!path)return
  const r=await post<{items:Linked[]}>('linkMedia',{key:c.key,paths:path})
  await c.refreshCatalog()
  const x=r.items.find(i=>i.path.toLowerCase()===path.toLowerCase()&&i.type!=='audio')
  if(!x)throw Error('请选择视频或图片')
  select(x.id,0)
 })}>选择本地文件</button>
  <button disabled={v.locked||busy||c.busy} onClick={()=>task(async()=>c.send('insert',{uid,id:v.id,frame:f(time),sourceFrame:clock(start),frames:span}))}>叠加到播放头</button>
  <button onClick={()=>{seek(at);select(v.assetId);c.send('read')}}>刷新当前镜头</button>
  </div>
 </details>
 <div className="post-grid a-source-range">
  <label>源入点<input aria-label="源入点时码" value={start} onChange={e=>{mark(e.target.value);try{out(tc(clock(e.target.value)+span))}catch{}}}/></label>
  <label>源出点<input aria-label="源出点时码" value={end} onChange={e=>{out(e.target.value);try{mark(tc(clock(e.target.value)-span))}catch{}}}/></label>
 </div>
 <div className="a-advice"><b><Glyph name="sparkle"/>导演建议</b><span>{suggestion}</span></div>
 <details className="a-cut-extras" open={adjust} onToggle={e=>expand(e.currentTarget.open)}>
  <summary>画面取舍与备选片段</summary>
  <div className="post-actions">
   <button type="button" onClick={()=>showPicker(true)}>查看替换素材</button>
   <button type="button" onClick={()=>seek(at)}>定位入点</button>
   <button type="button" onClick={()=>seek(at+v.duration-1/30)}>定位尾帧</button>
  </div>
 <Effort/>
 <label>AI 调整当前镜头<textarea rows={3} placeholder="例如动作开始太晚，换用另一段现场画面" value={query} onChange={e=>write(e.target.value)}/></label>
 <div className="post-actions"><button disabled={busy||v.locked} onClick={()=>task(async()=>{
  if(!confirm('发送本镜要求和候选缩略图供 Agent 选片，可能使用账户额度。只填入建议，确认后才修改。'))return
  const r=await post<{shots:{assetId:string,start:number,reason:string}[],notes:string[]}>('vision',{key:c.key,rev:c.rev,id:v.id,note:query,confirmed:true})
  if(!r.shots.length)throw Error(r.notes.join(' · ')||'没有可替换的候选，请先补充素材')
  select(r.shots[0].assetId,r.shots[0].start);explain(r.shots[0].reason)
 })}>{busy?'处理中…':'分析并填入剪点'}</button></div>
 </details>
 <Language action="追加到剪辑要求" c={c} index={index} apply={v=>{write(old=>old.includes(v)?old:[old,v].filter(Boolean).join('\n'));expand(true)}}/>
 {a?.type==='video'&&<DecisionTools c={c} clip={{uid,get:()=>[clock(start),clock(end)],select}}/>}
 <footer className="a-cut-confirm">
  {msg&&<output>{msg}</output>}
  <div><span>{v.locked?'本镜已锁定':alternate?'待确认替换':'镜长 '+tc(span)}</span>
   <button disabled={c.busy||v.locked||busy} className="ds-primary" onClick={()=>task(async()=>{
    c.send('adjustShot',{id:v.id,assetId:uid,sourceFrame:clock(start),outFrame:clock(end)})
   })}><Glyph name="check"/>{alternate?'替换当前镜头':'应用剪点'}</button>
  </div>
 </footer>
 </div>
}
export function Composition({c,index,seek}:Props){
 const s=c.plan!,length=s.shots.reduce((a,x)=>a+f(x.duration),0)
 const [paths,write]=useState(''),[msg,report]=useState(''),[busy,wait]=useState(false)
 const [total,adjust]=useState(tc(length))
 const v=s.shots[index]
 const suggested=s.shots.reduce((n,x)=>n+Math.max(30,Math.ceil((x.speech||x.caption).length/4*30)),0)
 async function link(){
  wait(true)
  try{
   const result=await post<{items:Linked[],found:number}>('linkMedia',{key:c.key,paths})
   await c.refreshCatalog()
   const ids=result.items.filter(a=>!s.assets.some(x=>x.id===a.id)).map(x=>x.id)
   if(ids.length)c.send('importLinks',{ids})
   report('已识别 '+result.found+' 份素材。可在下方重新检索未锁定镜头。')
  }catch(e){report(String(e))}finally{wait(false)}
 }
 let start=0
 return <div className="post-group">
 <b>音画铺排预览　{tc(length)}</b>
 <SoundMap c={c}/>
 <SaveRecipe c={c}/>
 <div className="post-actions">
 <button onClick={()=>c.send('soundMode',{live:false})}>仅画面 · 保留独立音轨</button>
 <button onClick={()=>c.send('soundMode',{live:true})}>画面 + 视频同期声</button></div>
 <label>本地配音<select value={s.voiceId||''} onChange={e=>c.send('timeline',{voiceId:e.target.value})}><option value="">不使用整轨配音</option>{s.assets.filter(x=>x.type==='audio').map(x=><option value={x.id} key={x.id}>{x.name}</option>)}</select></label>
 <label>全片时长 · 时分秒帧<input value={total} onChange={e=>adjust(e.target.value)}/></label>
 <div className="post-actions">
 <button onClick={()=>adjust(tc(suggested))}>建议 {tc(suggested)} · 每秒约 4 字</button>
 <button onClick={()=>{try{c.send('retime',{frames:clock(total)})}catch(e){report(String(e))}}}>按时长调整</button></div>
 <label>补充素材<textarea rows={2} value={paths} placeholder="粘贴文件夹路径，每行一个，包含子文件夹" onChange={e=>write(e.target.value)}/></label>
 <div className="post-actions"><button onClick={async()=>{const r=await post<{path:string}>('pick',{folder:true});if(r.path)write((paths+'\n'+r.path).trim())}}>＋ 文件夹</button>
 <button disabled={busy||!paths.trim()} onClick={link}>{busy?'分析中…':'检索并加入选片范围'}</button><button disabled={busy||c.busy} onClick={()=>c.send('plan')}>重新铺排未锁镜头</button></div>
 {msg&&<output>{msg}</output>}
 {s.shots.map(x=>{const pos=start;start+=x.duration;return <button key={x.id} aria-pressed={v===x} onClick={()=>seek(pos)}>{x.id}　{tc(f(pos))}　{x.locked?'锁定 · ':''}{x.caption||x.visualBrief||x.text}</button>})}
 </div>
}
export function Effects({c,index}:Props){
 const v=c.plan!.shots[index],n=f(v.duration)
 const [x,setX]=useState(v.x||0),[end,setEnd]=useState(v.endX??v.x??0)
 const [gain,sound]=useState(v.gain??1),[y,setY]=useState(v.y||0)
 const [z,from]=useState(v.startZoom||1),[z2,to]=useState(v.zoom||1)
 const [roll,rotate]=useState(v.rotation||0),[sat,color]=useState(v.saturation||0),[fade,transition]=useState(v.fade||0)
 function number(title:string,value:number,fn:(x:number)=>void,min=-1,max=1,step=.01){
  return <label>{title}<input type="number" min={min} max={max} step={step} value={value} onChange={e=>fn(+e.target.value)}/></label>
 }
 return <form className="post-group" onSubmit={e=>{e.preventDefault();c.send('effects',{id:v.id,x,y,endX:end,startZoom:z,zoom:z2,gain,rotation:roll,saturation:sat,fade})}}>
 <b>运镜 · 起止关键帧</b><div className="post-actions">
 <button type="button" onClick={()=>{from(1);to(1.12)}}>推近</button>
 <button type="button" onClick={()=>{from(1.12);to(1)}}>拉远</button>
 <button type="button" onClick={()=>{setX(-.08);setEnd(.08)}}>水平摇移</button>
 <button type="button" onClick={()=>{setX(0);setEnd(0);setY(0);from(1);to(1);rotate(0);color(0);transition(0)}}>重置画面</button></div>
 <div className="post-grid">{number('起始缩放',z,from,1,1.5)}{number('结束缩放',z2,to,1,1.5)}{number('起始 X',x,setX)}{number('结束 X',end,setEnd)}{number('画面 Y',y,setY)}{number('同期声音量',gain,sound,0,1.5)}</div>
 <b>转场与画面效果</b><div className="post-actions">
 <button type="button" onClick={()=>transition(0)}>硬切</button><button type="button" onClick={()=>transition(Math.min(12,n-1))}>淡入</button>
 <button type="button" onClick={()=>rotate(8)}>旋转</button><button type="button" onClick={()=>color(-1)}>黑白</button></div>
 <div className="post-grid">{number('淡入帧数',fade,transition,0,n-1,1)}{number('旋转角度',roll,rotate,-180,180,1)}{number('饱和度',sat,color)}</div>
 <button className="ds-primary" disabled={v.locked||c.busy}>应用镜头效果</button></form>
}
import {Language} from './EditorialTools'
export function ScriptCard({c,index}:Props){
 const v=c.plan!.shots[index]
 const form=useRef<HTMLFormElement>(null)
 const input=(key:keyof Shot,label:string,init='')=><label>{label}<textarea name={key} rows={2} defaultValue={String(v[key]??init)}/></label>
 return <form ref={form} className="post-group" onSubmit={e=>{e.preventDefault();const values=new FormData(e.currentTarget);c.send('directorFields',{id:v.id,...Object.fromEntries(values),linkCaption:values.has('linkCaption')})}}>
 <Language c={c} index={index} apply={s=>{const el=form.current?.querySelector<HTMLTextAreaElement>('textarea[name=motionNote]');if(el&&!el.value.includes(s))el.value=[el.value,s].filter(Boolean).join('\n')}}/>
 <small>文案原句　{v.caption||v.text}</small>
 {input('visualBrief','画面描述',v.text)}
 <div className="post-grid">{input('framing','景别')}{input('motionNote','运镜与转场')}{input('titleNote','花字')}{input('fxNote','音效')}</div>
 <label>台词角色（合读用顿号分隔）<input name="voiceRole" placeholder="例如 小林、阿峰" defaultValue={v.voiceRole||v.caption.match(/^([^：:]{1,15})[：:]/)?.[1]||'旁白'}/></label>
 {input('speech','台词',v.caption.replace(/^[^：:]{1,15}[：:]/,''))}{input('pronunciation','读音与语气')}
 <label><input type="checkbox" name="linkCaption"/> 联动更新本镜字幕草稿</label>
 <button disabled={v.locked||c.busy}>保存分镜编辑</button>
 </form>
}


export function LineDesk({c,index,seek,jobs=[]}:Props&{jobs?:Common['jobs']}){
 const [query,find]=useState(''),[actor,only]=useState('')
 const s=c.plan!
 const [method,pickSeat]=useState('local')
 const [chosen,choose]=useState<string[]>([]),[msg,report]=useState(''),[busy,wait]=useState(false)
 let pos=0
 const rows=s.shots.map(v=>{
  const start=pos;pos+=f(v.duration)
  const role=v.voiceRole||v.caption.match(/^([^：:]{1,15})[：:]/)?.[1]||'旁白'
  const speech=v.speech??v.caption.replace(/^[^：:]{1,15}[：:]/,'')
  const cast=method==='local'?groupBindings(c.key,role):undefined
  const bound=cast?groupKey(cast):localStorage.getItem('dir-cast-'+c.key+'-'+role+(method==='local'?'-clone':'-sound'))||''
  return {v,role,speech,start,cast,state:lineStatus(jobs,v.slateId,speech,role,bound)}
 })
 const free=rows.filter(x=>!x.v.locked&&x.speech.trim())
 async function submit(){
  const selected=free.filter(x=>chosen.includes(x.v.id))
  if(method==='local'){
   if(!selected.length)return
   const rows=selected.map(({v,role,speech,cast})=>({shot:v.slateId,text:speech,role,cast,cloneId:cast?undefined:localStorage.getItem('dir-cast-'+c.key+'-'+role+'-clone')||''}))
   const absent=rows.filter(r=>r.cast?!groupKey(r.cast):!r.cloneId)
   if(absent.length){report('请在参考配音中先为角色选用音色并记住设置 · '+Array.from(new Set(absent.map(r=>r.role))).join('、'));return}
   wait(true)
   try{
    const r=await post<{results:{shot:string,error?:string}[],stopped?:boolean}>('voiceBatch',{key:c.key,rev:c.rev,confirmed:true,rows})
    const done=r.results.filter(x=>!x.error)
    choose(selected.filter(x=>!done.find(j=>j.shot===x.v.slateId)).map(x=>x.v.id))
    report('已生成 '+done.length+' 条候选。'+(r.stopped?'批次已中止。':'')+r.results.map(u=>u.error).filter(Boolean).join(' / '))
    window.dispatchEvent(new Event('dir-job'))
   }catch(e){report(String(e))}finally{wait(false)}
   return
  }
  if(selected.some(r=>groupBindings(c.key,r.role))){report('多人合读请使用本机角色音色，不会将合读台词交给外部服务。');return}
  if(!selected.length||!confirm('仅向声音服务提交所选 '+selected.length+' 句及对应已授权的角色参考。可能使用服务额度，逐条返回候选。继续吗？'))return
  wait(true);let sent=0,queued=0
  const failed:string[]=[]
  for(const {v,role,speech} of selected){
   try{
    const k='dir-cast-'+c.key+'-'+role
    const r=await post<{submitted:boolean}>('mediaJob',{kind:'voice',text:speech,key:c.key,role,voiceId:localStorage.getItem(k+'-sound')||'',direction:v.pronunciation||localStorage.getItem(k+'-note')||'',reference:localStorage.getItem(k)||'',shot:v.slateId,confirmed:true,requestSound:true})
    if(r.submitted)sent++;else queued++
   }catch{failed.push(v.id)}
  }
  window.dispatchEvent(new Event('dir-job'))
  choose(failed);wait(false);report('已提交 '+sent+' 句，待外部回传 '+queued+' 句。'+(failed.length?'失败项保留勾选 '+failed.join('、'):''))
 }
 return <div className="post-group"><b>检查粗剪时间轴　{tc(pos)} · {free.length} 句可配音</b>
 <div className="post-actions">
 <input aria-label="搜索台词" value={query} placeholder="搜索镜号、角色、台词" onChange={e=>find(e.target.value)}/>
 <select aria-label="台词筛选" value={actor} onChange={e=>only(e.target.value)}><option value="">全部角色</option>{Array.from(new Set(rows.map(r=>r.role))).map(v=><option key={v}>{v}</option>)}</select>
 <button onClick={()=>choose(free.map(x=>x.v.id))}>全部选择</button>
 <button onClick={()=>choose(free.filter(x=>x.role===rows[index].role).map(x=>x.v.id))}>当前角色全选</button>
 <button onClick={()=>choose(free.filter(x=>x.state==='modified').map(x=>x.v.id))}>仅选修改项</button>
 <button onClick={()=>choose(free.filter(x=>x.state==='missing').map(x=>x.v.id))}>仅选未生成</button>
 <button onClick={()=>choose([])}>清空选择</button></div>
 <small>筛选只影响显示，已勾选项保留。修改项按已有候选和当前台词、角色、音色比较。</small>
 {rows.filter(r=>(!actor||actor===r.role)&&(r.v.id+r.role+r.speech).toLowerCase().includes(query.toLowerCase())).map(({v,role,speech,start,state})=><div className="post-actions" key={v.id}><input type="checkbox" aria-label={'选择 '+v.id} disabled={busy||!speech.trim()||v.locked} checked={chosen.includes(v.id)} onChange={e=>choose(e.target.checked?[...chosen,v.id]:chosen.filter(i=>i!==v.id))}/>
 <button onClick={()=>seek(start/30)}>{v.id} · {role}　{tc(start)} – {tc(start+f(v.duration))}</button><small>{lineLabels[state]} · {speech||'无台词'} {speech.length/v.duration>6?' · 语速偏快':''}</small></div>)}
 <label>台词生成方式<select value={method} disabled={busy} onChange={e=>pickSeat(e.target.value)}><option value="local">本机已绑定的角色音色</option><option value="remote">已配置的外部声音服务</option></select></label>
 {busy&&method==='local'&&<button onClick={()=>post('voiceDesk',{key:c.key,action:'stop'}).then(()=>report('正在等待当前句完成')).catch(e=>report(String(e)))}>当前句后中止</button>}
 <button disabled={busy||!chosen.length} className="ds-primary" onClick={submit}>生成所选 {chosen.length} 句旁白</button>
 <output>{msg}</output></div>
}
export function CueDesk({c,index,time,seek}:Props){
 const [q,query]=useState(''),[role,select]=useState('sfx')
 const v=c.plan?.shots[index]
 const [message,report]=useState(''),[busy,wait]=useState(false),[target,choose]=useState(''),[offset,source]=useState(0)
 const audio=assets(c).filter(x=>x.type==='audio')
 const items=audio.filter(x=>x.name.toLowerCase().includes(q.toLowerCase()))
 const layers=(c.plan?.layers||[]).filter(l=>l.track.startsWith('A'))
 const selected=layers.find(l=>l.uid===target&&['sfx','music'].includes(l.role))
 async function link(){
  if(busy)return
  wait(true);report('')
  try{
   const path=await pick()
   if(!path)return
   if(!/\.(wav|mp3|m4a|aac|flac)$/i.test(path))throw Error('请选本机音频文件')
   await post('linkMedia',{key:c.key,paths:path})
   await c.refreshCatalog()
   query('');report('原路径已登记到素材资产。')
  }catch(e){report(String(e))}finally{wait(false)}
 }
 return <div className="post-group">
 <b>本地音频库 · {tc(f(time))}</b>
 <button disabled={busy||c.busy} onClick={()=>void link()}>上传本地音频 · 直连</button>
 {message&&<output>{message}</output>}
 {layers.some(l=>['music','sfx'].includes(l.role))&&<label>替换当前落点<select value={selected?.uid||''} onChange={e=>{choose(e.target.value);source(0);const l=layers.find(v=>v.uid===e.target.value);if(l)seek(l.start)}}>
 <option value="">仅新增片段</option>
 {layers.filter(l=>['music','sfx'].includes(l.role)).map(l=><option key={l.uid} value={l.uid}>{l.track} · {tc(f(l.start))} · {audio.find(a=>a.id===l.assetId)?.name}</option>)}
 </select></label>}
 {selected&&<label>替换源入点（帧）<input type="number" min="0" value={offset} onChange={e=>source(+e.target.value)}/><small>保留原轨道、时长 {f(selected.duration)} 帧和音量。</small></label>}
 <div className="post-actions">{['sfx','music','voice'].map((k,i)=><button aria-pressed={role===k} key={k} onClick={()=>select(k)}>{['音效','音乐','旁白'][i]}</button>)}</div>
 <input placeholder="搜索文件名" value={q} onChange={e=>query(e.target.value)}/>
 {items.map(x=><div key={x.id} className="post-group"><b>{x.name}</b>
 <audio preload="none" controls src={'/dir/listen/'+c.key+'/'+x.id}/>
 {selected?<button disabled={c.busy||!Number.isInteger(offset)||offset<0||Math.floor(30*x.duration+.03)<offset+f(selected.duration)} onClick={()=>{
  if(confirm('使用「'+x.name+'」等长替换 '+selected.track+' '+tc(f(selected.start))+' 的独立片段？'))c.send('replaceAudio',{target:selected.uid,uid:x.id,sourceFrame:offset,confirmed:true})
 }}>替换所选落点</button>:v&&<button disabled={v.locked||c.busy} onClick={()=>c.send('insert',{role,id:v.id,uid:x.id,...role==='voice'?{}:{frame:f(time)}})}>{role==='voice'?'采用到本镜起点':'采用到播放头空轨'}</button>}</div>)}
 <b>已铺排的独立声音片段</b>
 {c.plan?.layers?.filter(l=>l.track.startsWith('A')).map(l=><button key={l.uid} onClick={()=>seek(l.start)}>{l.track}　{tc(f(l.start))}　{audio.find(a=>a.id===l.assetId)?.name||l.role}</button>)}
 </div>
}
