import {type ReactNode,useEffect,useId,useRef,useState} from 'react'
import {createPortal} from 'react-dom'
import {ModelInventory} from './ModelInventory'

const paths = {
 scissors:'M8 8 21 21M8 16 21 3M12 12l-1 1M9 6a3 3 0 1 1-6 0 3 3 0 1 1 6 0ZM9 18a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z',
 mic:'M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0V5ZM5 10v2a7 7 0 0 0 14 0v-2M12 19v3M9 22h6',
 layers:'M2 7 12 2l10 5-10 5L2 7ZM2 12l10 5 10-5M2 17l10 5 10-5',
 equalizer:'M3 10v4M7 6v12M12 2v20M17 8v8M21 10v4',
 type:'M4 8V4h16v4M12 4v16M8 20h8',
 review:'M3 4h18v13H9l-6 4V4ZM7 9h10M7 13h5',
 sync:'M4 7h15l-4-4M4 17h15m-11 4-4-4 4-4M20 7l-4 4',
 gear:'M3 6h4m4 0h10M3 12h11m4 0h3M3 18h5m4 0h9M7 4h4v4H7zM14 10h4v4h-4zM8 16h4v4H8z',
 find:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM15 15l6 6',
 down:'m6 9 6 6 6-6',up:'m6 15 6-6 6 6',
 close:'M5 5l14 14M5 19 19 5',prev:'m17 5-9 7 9 7zM6 5v14',next:'m7 5 9 7-9 7zM18 5v14',
 play:'M7 4v16l13-8z',pause:'M8 5v14m8-14v14',check:'m4 13 5 5L20 6',
 expand:'M3 9V3h6M3 15v6h6M21 9V3h-6M21 15v6h-6',
 sparkle:'M10 3c.8 6 2.7 8.3 8 9-5.3 1-7.2 3.3-8 9-.9-5.7-2.6-8-8-9 5.4-.7 7.1-3 8-9ZM19 2v6m-3-3h6',
 plus:'M4 12h16M12 4v16',more:'M5 7h14M5 12h14M5 17h14',info:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 11v5m0-9v.5',
 folder:'M3 5h7l2 2h9v12H3z',volume:'M4 9h4l5-4v14l-5-4H4ZM16.5 8.5a5 5 0 0 1 0 7M19 5a9 9 0 0 1 0 14',
 mute:'M3 9h4l5-4v14l-5-4H3Zm13 0 6 6m0-6-6 6',
}
type IconName=keyof typeof paths
export function Glyph({name,size=16}:{name:IconName,size?:number}){
 return <svg width={size} height={size} viewBox="0 0 24 24" fill={name==='play'?'currentColor':'none'} stroke="currentColor" strokeWidth={name==='pause'?3:1.7} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false"><path d={paths[name]}/></svg>
}

export function StudioSlot({id,children}:{id:string,children:ReactNode}){
 const target=typeof document!=='undefined'?document.getElementById(id):null
 return target?createPortal(children,target):<>{children}</>
}

export function usePopup(){
 const [open,set]=useState(false)
 const ref=useRef<HTMLDivElement>(null),trigger=useRef<HTMLButtonElement>(null)
 useEffect(()=>{
  if(!open)return
  function away(e:Event){
   const node=e.target
   if(node instanceof Node&&ref.current?.contains(node))return
   if(node instanceof Element&&node.closest('dialog,[role="dialog"],.a-settings-link'))return
   set(false)
  }
  function key(e:KeyboardEvent){
   if(e.key==='Escape'&&!document.querySelector('dialog[open],[role="dialog"]:not([hidden])')){
    e.preventDefault();set(false);trigger.current?.focus()
   }
  }
  document.addEventListener('pointerdown',away)
  document.addEventListener('focusin',away)
  document.addEventListener('keydown',key)
  return ()=>{document.removeEventListener('pointerdown',away);document.removeEventListener('focusin',away);document.removeEventListener('keydown',key)}
 },[open])
 return {open,set,ref,trigger}
}
export function showSettings(focus='#agentStatus'){
 window.dispatchEvent(new CustomEvent('dir-settings',{detail:focus}))
}

export function StudioSettings({children}:{children:ReactNode}){
 const {open,set,ref,trigger}=usePopup()
 const id=useId()
 useEffect(()=>{
  if(open)return
  ref.current?.querySelectorAll<HTMLDetailsElement>('details.provider-settings[open]').forEach(el=>{el.open=false})
 },[open])
 useEffect(()=>{
  function focus(e:Event){
   set(true)
   const sel=(e as CustomEvent).detail==='.ds-meter'?'.ds-meter':'#agentStatus'
   window.requestAnimationFrame(()=>ref.current?.querySelector<HTMLElement>(sel)?.focus())
  }
  window.addEventListener('dir-settings',focus)
  return ()=>window.removeEventListener('dir-settings',focus)
 },[])
 return <div ref={ref} className="a-settings">
  <button ref={trigger} type="button" aria-expanded={open} aria-controls={id} aria-label="设置与连接" title="设置与连接 · 服务、字幕与 Agent 用量" className="a-icon a-gear" onClick={()=>set(!open)}><Glyph name="gear" size={19}/></button>
  <div className="a-tray" id={id} hidden={!open} role="region" aria-label="设置与连接">
   <div className="a-tray-head"><b>设置与连接</b><button type="button" className="a-icon" onClick={()=>{set(false);trigger.current?.focus()}} aria-label="收起设置"><Glyph name="close"/></button></div>
   {children}
   {open&&<ModelInventory/>}
  </div>
 </div>
}

const icons:IconName[]=['scissors','mic','layers','equalizer','type','review','sync']
const quick=[[0,1,8],[0,1,4],[0,1,2],[0,3,4],[0,1,3],[0,1,3],[0,1]]

export type RailProps={groups:string[][],tools:string[],tool:number,setTool:(n:number)=>void,part:number,partTo:(n:number)=>void,toMedia:()=>void,hasCut?:boolean,synced?:boolean}
export function EditRail({groups,tools,tool,setTool,part,partTo,toMedia,hasCut,synced}:RailProps){
 const [fold,foldTo]=useState(false),[mobile,open]=useState(false)
 const ref=useRef<HTMLElement>(null)
 const current=groups[tool]
 const id=useId()
 useEffect(()=>{foldTo(false)},[tool,part])
 const first=quick[tool].includes(part)?quick[tool]:[quick[tool][0],quick[tool][1],part]
 const rest=current.map((_,i)=>i).filter(i=>!first.includes(i))
 function sub(i:number){
  return <button type="button" key={i} aria-pressed={part===i} onClick={()=>{partTo(i);open(false)}}>{current[i]}</button>
 }
 useEffect(()=>{
  if(!mobile)return
  function close(e:KeyboardEvent){if(e.key==='Escape')open(false)}
  function elsewhere(e:PointerEvent){if(!ref.current?.contains(e.target as Node))open(false)}
  document.addEventListener('keydown',close);document.addEventListener('pointerdown',elsewhere)
  return ()=>{document.removeEventListener('keydown',close);document.removeEventListener('pointerdown',elsewhere)}
 },[mobile])
 return <aside ref={ref} className={'ds-rail a-rail'+(mobile?' a-expanded':'')} aria-label="剪辑工具">
  <button className="a-mobile-tools" aria-controls={id} aria-expanded={mobile} onClick={()=>open(!mobile)}><Glyph name="more"/>{tools[tool]}　/　{current[part]} <Glyph name={mobile?'up':'down'}/></button>
  <div className="a-rail-body" id={id}>
   <div className="a-rail-caption">剪辑与后期</div>
   <div className="ds-tabs a-groups">{tools.map((label,i)=><div key={label} className="a-tool-group">
    <button className="a-category" type="button" aria-pressed={tool===i} aria-expanded={tool===i}
     onClick={()=>{if(i!==tool){setTool(i);partTo(0)}else if(!mobile)partTo(0)}}>
     <Glyph name={icons[i]} size={17}/>{label}
    </button>
    {tool===i&&<div className="post-tabs a-subtools"><div className="ds-tabs">
     {first.map(sub)}
     {fold&&rest.map(sub)}
     {!!rest.length&&<button type="button" className="a-more" aria-expanded={fold} onClick={()=>foldTo(!fold)}>{fold?'收起工具':'更多工具'}<Glyph size={13} name={fold?'up':'down'}/></button>}
    </div></div>}
   </div>)}</div>
   <button className="a-attach" onClick={toMedia}><Glyph name="plus"/>关联原片</button>
   <div className="a-rail-end">
    <div className="a-step"><b>工作区 <span>5 / 6</span></b>{!hasCut?'等待建立时间线':synced?'当前版本已同步':'下一步 · 最终交付'}</div>
    <button type="button" className="a-settings-link" onClick={()=>showSettings()}><Glyph name="gear"/>设置与连接</button>
   </div>
  </div>
 </aside>
}
