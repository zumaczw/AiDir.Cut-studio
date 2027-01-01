import {useEffect,useMemo,useRef,useState} from 'react'
import {Glyph,StudioSlot} from './StudioChrome'
import selections from './desk-presets.json'
import type {Page} from './StudioPages'

export type Entry=[string,string,string,string,Page|'link'|'chat'|'tasks'|'quota',number,number,string,string,string?]
const extra:Entry[]=[
 ['','创作画布','导演助手','节点与时间轴','canvas',0,0,'创作画布','镜头与工作台时间线共用剪点。'],
 ['','同步至剪映 · 新时间线','工作台','同步入口','edit',6,0,'剪辑与后期 / 剪映联动','仅定位，需在顶部手动确认同步。'],
 ['','Qwen3-TTS 1.7B Base','声音','本机快速克隆与高保真克隆','edit',1,0,'剪辑与后期 / 旁白制作 / 参考配音',''],
 ['','形态接力、局部聚焦演示、声音脉冲、墨线入画、标志呼吸','动效','预设','edit',2,1,'剪辑与后期 / 视觉包装 / 可编辑动效',''],
 ['','行间接力、逐词重音','花字','预设','edit',4,1,'剪辑与后期 / 字幕花字 / 动态花字',''],
 ['','连续揭晓发布片、操作实证短片、工艺品牌短片','片型','预设','edit',2,2,'剪辑与后期 / 视觉包装 / 商业片与模板',''],
 ['','人物对白定位、波形比对、口型核对','视频粗剪','音画铺排','edit',0,3,'剪辑与后期 / 视频粗剪 / 音画铺排','先在 A1 采用对白。'],
 ['','镜头语言与连续性','分镜','摄影建议','edit',0,4,'剪辑与后期 / 视频粗剪 / 分镜设计',''],
 ['','场地库、地点库','素材资产','参考','script',2,0,'素材资产 / 场地库',''],
 ['','AI 选片','视频粗剪','候选','edit',0,5,'剪辑与后期 / 视频粗剪 / AI 选片',''],
 ['','音色库','素材资产','共享','script',4,0,'素材资产 / 音色库',''],
 ['','Remotion','AI 生成','代码工程','assets',5,0,'AI 生成 / Remotion','']
]
const presets=Object.entries(selections).flatMap(([group,items])=>{
 const title=group==='花字',campaign=group==='商业片'
 return items.map(s=>['',s,group,'预设','edit',title?4:2,campaign?2:1,
 title?'剪辑与后期 / 字幕花字 / 动态花字':campaign?'剪辑与后期 / 视觉包装 / 商业片与模板':'剪辑与后期 / 视觉包装 / 可编辑动效 / '+group,''] as Entry)
})
const guidance:Entry[]=[
 ['','镜头语言与 IP 设计','AI 生成','极简轮廓、柔光立体','assets',0,0,'AI 生成 / 图片',''],
 ['','本机视觉建议与片型结构','Agent 导演','创意','plan',0,0,'导演方案与剧本 / 导演方案',''],
 ['','本机剪辑节奏库','视频粗剪','预览镜长分配','edit',0,8,'剪辑与后期 / 视频粗剪 / 动作与卡点',''],
 ['','角色风格、停顿与响度','旁白制作','语速音调','edit',1,0,'剪辑与后期 / 旁白制作 / 参考配音',''],
 ['','剪辑版本与人工精修','审片返修','记录','edit',5,3,'剪辑与后期 / 审片返修 / 版本与精修','']
]
let lastReveal=0
function reveal(row:Entry){
 const [,name,,,page,,,,,aliases]=row,request=++lastReveal
 const tool=page==='link'?'#agentStatus':page==='quota'?'.ds-meter':page==='chat'||page==='tasks'?'.d20 nav button[aria-pressed="true"]':''
 if(row[3]==='预设'&&!name.includes('、'))window.dispatchEvent(new CustomEvent('ds-preset',{detail:name}))
 const start=performance.now()
 document.querySelectorAll('.ds-reveal').forEach(e=>e.classList.remove('ds-reveal'))
 const keys=[...new Set([...(aliases?.split('|')||[]),name.replace(/（选填）$/,'')].filter(Boolean))]
 const norm=(s:string)=>s.replace(/\s+/g,'').trim()
 const label=(e:HTMLElement)=>norm(e.getAttribute('aria-label')||e.getAttribute('placeholder')||Array.from(e.childNodes).filter(c=>c.nodeType===3).map(c=>c.textContent).join('').trim())
 function locate(){
  if(request!==lastReveal||document.querySelector('.ds-find[open]'))return
  const root=document.querySelector('.ds-space.ds-'+page)
  let target=tool?document.querySelector<HTMLElement>(tool):undefined
  if(!target&&root){
   const id=Number(row[0].slice(1))
   if(id>=236&&id<=241){
    const summary=Array.from(root.querySelectorAll('summary')).find(el=>!el.closest('[hidden]')&&el.textContent?.includes('剪辑版本与人工精修'))
    const details=summary?.closest('details')
    if(details&&!details.open)details.open=true
   }
   const elements=Array.from(root.querySelectorAll<HTMLElement>('summary,label,button,b,h2,h3,h4,legend,[aria-label],[placeholder],.ds-kicker')).filter(e=>!e.closest('[hidden],dialog,.ds-found,.ds-rail,.post-tabs'))
   const labels=elements.map(el=>[el,label(el)] as const)
   for(const key of keys){
    const q=norm(key)
    if(!q)continue
    target=labels.find(([,s])=>s===q)?.[0]||labels.find(([,s])=>s.includes(q))?.[0]
    if(target)break
   }
  }
  if(!target){
   if(performance.now()-start<1000)window.setTimeout(locate,110)
   return
  }
  const found=target
  for(let p:HTMLElement|null=found;p;p=p.parentElement)if(p instanceof HTMLDetailsElement)p.open=true
  requestAnimationFrame(()=>{
   if(request!==lastReveal||!found.isConnected)return
   found.scrollIntoView({block:'nearest',inline:'nearest'})
   found.classList.add('ds-reveal')
   window.setTimeout(()=>{if(request===lastReveal)found.classList.remove('ds-reveal')},3900)
  })
 }
 locate()
}
export function find(rows:Entry[],text:string){
 const q=text.toLowerCase().trim()
 if(!q)return extra
 const tokens=q.split(/\s+/)
 const no=q.match(/^f?(\d{1,3})$/i)
 if(no)return rows.filter(r=>r[0]==='F'+no[1].padStart(3,'0'))
 return [...presets,...guidance,...extra.filter(v=>v[3]!=='预设'),...rows].filter(r=>tokens.every(word=>[...r.slice(0,4),r[7],r[9]].join(' ').toLowerCase().includes(word)))
 .sort((a,b)=>Number(b[1].toLowerCase().includes(q))-Number(a[1].toLowerCase().includes(q)))
}
export function DeskFinder({navigate}:{navigate:(row:Entry)=>string}){
 const [rows,set]=useState<Entry[]>([]),[query,write]=useState(''),[active,focus]=useState(0),[msg,report]=useState('')
 const dlg=useRef<HTMLDialogElement>(null),input=useRef<HTMLInputElement>(null)
 useEffect(()=>{if(msg){const timer=window.setTimeout(()=>report(''),6800);return ()=>window.clearTimeout(timer)}},[msg])
 const matches=useMemo(()=>find(rows,query),[rows,query])
 function open(){
  const el=dlg.current
  if(!el)return
  if(!el.open)el.showModal()
  input.current?.focus();input.current?.select()
  void import('./desk-index.json').then(module=>set(module.default as Entry[])).catch(()=>report('功能索引未能加载，请刷新重试'))
 }
 useEffect(()=>{
  function key(e:KeyboardEvent){
   if(!e.isComposing&&(e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){
    e.preventDefault();open()
   }
  }
  window.addEventListener('keydown',key)
  return ()=>window.removeEventListener('keydown',key)
 },[])
 function select(row?:Entry){
  if(!row)return
  dlg.current?.close()
  report(navigate(row))
  requestAnimationFrame(()=>requestAnimationFrame(()=>reveal(row)))
 }
 return <>
 <StudioSlot id="a-find"><button type="button" className="a-find-toggle" aria-label="找功能" title="查找工具或原型编号" aria-keyshortcuts="Control+K Meta+K" onClick={open}><Glyph name="find"/><span>找功能</span><kbd>Ctrl K</kbd></button></StudioSlot>
 <dialog ref={dlg} aria-label="找功能" className="ds-find" onClose={()=>focus(0)}>
  <div className="ds-row"><b>找功能</b><button onClick={()=>dlg.current?.close()}>关闭 Esc</button></div>
  <input ref={input} aria-label="功能名或编号" placeholder="试试 F204、声音脉冲、发音词典" value={query}
   onChange={e=>{write(e.target.value);focus(0);if(dlg.current)dlg.current.scrollTop=0}}
   onKeyDown={e=>{
    if(e.nativeEvent.isComposing)return
    if(e.key==='Enter'){e.preventDefault();select(matches[active])}
    if(e.key==='ArrowDown'||e.key==='ArrowUp'){
     e.preventDefault()
     const n=Math.max(0,Math.min(matches.length-1,active+(e.key==='ArrowDown'?1:-1)))
     focus(n)
     dlg.current?.querySelectorAll('.ds-hit')[n]?.scrollIntoView({block:'nearest'})
    }
   }}/>
  <p>{query?matches.length+' 项位置':'常用入口'} · 只跳转到对应分区，生成、应用和同步都需另行操作。</p>
  <div className="ds-hits">
   {matches.map((row,i)=><button key={row[0]+row[1]} className="ds-hit" aria-current={i===active} onClick={()=>select(row)}>
    <b>{row[0]} {row[1]}</b><span>{row[7]}</span>{row[8]&&<small>{row[8]}</small>}
   </button>)}
   {!matches.length&&<span>换一个功能名，或输入原编号 F001–F592。</span>}
  </div>
 </dialog>
 {msg&&<div className="ds-found" role="status">{msg} <button onClick={()=>report('')}>知道了</button></div>}
 </>
}
