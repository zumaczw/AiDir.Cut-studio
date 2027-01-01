import {ArtDesk} from './ArtDesk'
import {useState} from 'react'
import type {State} from './director_workspace/LocalCut'
import {post} from './Direction'

const templates=['品牌标题','数字增长','人物名条','数据柱图','流程节点','产品卖点','章节开场','光环标志','节拍波形','划屏转场']
const samples=['输入片头标题','100+','人物姓名','华东 38\n华南 52\n华北 75','相遇\n交流\n合作','产品亮点','第一章','品牌标志','声音设计','']
type Row={template:number,text:string,sub:string,move:string,frames:number,accent:string,base:string,ink:string}
type Packet={layers:Record<string,string>,ratio:string,transparent:boolean,scenes:Row[],code:string,media:string[],sourceRev:string,files:string[],folder:string}
export function MotionDesk({c,ratio,index,initial=''}:{initial?:string,c:State,ratio:string,index:number}){
 const [advanced,enter]=useState(false)
 const [template,pick]=useState(0),[text,write]=useState(''),[sub,subtitle]=useState('')
 const [seconds,duration]=useState('3'),[aspect,format]=useState(ratio),[move,animate]=useState('自动')
 const [colors,palette]=useState(['#60dacf','#102338','#ffffff'])
 const [busy,setBusy]=useState(false),[message,show]=useState(''),[uid,ready]=useState('')
 const [alpha,setAlpha]=useState(false),[others,save]=useState<Row[]>([]),[pos,select]=useState(0)
 const [link,setLink]=useState(''),[rendered,record]=useState('')
 const [code,setCode]=useState(''),[brief,request]=useState(initial),[media,assign]=useState<string[]>([])
 const [layers,setLayers]=useState<Record<string,string>>({})
 const [sourceRev,version]=useState(''),[folder,locate]=useState(''),[files,list]=useState<string[]>([])
 const assets=[...new Map([...(c.plan?.assets||[]),...c.catalog.items].map(a=>[a.id,a])).values()].filter(a=>a.type!=='audio')
 const [accent,base,ink]=colors
 const current={template,text,sub,move,frames:Math.round(Number(seconds)*30),accent,base,ink}
 const scenes=[...others];scenes.splice(pos,0,current)
 const packet={key:c.key,transparent:alpha,ratio:aspect,scenes,code,sourceRev,media,layers}
 function approve(){return !(code||sourceRev)||confirm('即将运行本机 JSX 工程。请先审阅源码及引用的组件，仅运行可信代码。继续吗？')}
 const [prior,restoreCode]=useState('')
 async function generate(refine=false){
  if(refine&&!code.trim())return
  const consent=refine?'将当前 JSX 内容、导演方案、创意、画幅、时长与素材类型交给安装方 Agent 修改。请确认源码可以发送。不会附带外部组件文件或原片。可能使用额度，继续吗？':'将导演方案、创意、画幅、时长与所选素材类型交给安装方 Agent 编写 JSX。使用 Agent 额度，不发送原片。继续吗？'
  if(!confirm(consent))return
  setBusy(true);show('Agent 正在创作动画…')
  try{
   const r=await post<{code:string}>('motionCode',{key:c.key,brief,confirmed:true,...(refine?{currentCode:code,shareCode:true}:{}),frames:scenes.reduce((n,x)=>n+x.frames,0),ratio:aspect,transparent:alpha,kinds:media.map(id=>assets.find(a=>a.id===id)?.type)})
   if(!text.trim())write('导演创作')
   if(code&&!confirm('将当前编辑区替换为新代码？已保存的 Studio 文件仍保留到下次打开。')){show('保留已有源码，未执行或渲染。');return}
   restoreCode(code);setCode(r.code)
   show('创作完成，请审阅代码后再预览。')
  }catch(e){show(String(e))}finally{setBusy(false)}
 }
 const shot=c.plan?.shots[index]
 function load(rows:Row[],i:number){
  const x=rows[i];select(i);save(rows.filter((_,j)=>j!==i))
  pick(x.template);write(x.text);subtitle(x.sub);animate(x.move);duration(String(x.frames/30));palette([x.accent,x.base,x.ink])
 }
 function shift(by:number){
  const list=[...scenes];list.splice(pos,1);list.splice(pos+by,0,current);load(list,pos+by)
 }
 async function studio(read:boolean,restore=false){
  if(!read&&!approve())return
  if(read&&code&&!confirm('读取已有工程将替换当前编辑区，继续吗？'))return
  const win=read?null:window.open('about:blank','_blank')
  if(win)win.opener=null
  setBusy(true);show(read?'正在读取…':'正在启动独立 Studio…')
  try{
   if(read){
    const r=await post<Packet>(restore?'motionRestore':'motionRead',{key:c.key})
    version(r.sourceRev);setLayers(r.layers);setCode(r.code);assign(r.media);locate(r.folder);list(r.files)
    setAlpha(r.transparent);format(r.ratio);load(r.scenes,0);show('已读取工程、组件与关联素材，请渲染核对后插入。')
   }else{
    const filled=scenes.map(x=>({...x,text:x.text.trim()||samples[x.template]}))
    const {url,sourceRev:rev,folder:path}=await post<{url:string,sourceRev:string,folder:string}>('motionOpen',{...packet,approved:true,scenes:filled})
    version(rev);locate(path)
    setLink(url);if(win)win.location.replace(url)
    show('在 Studio 展开「场景参数」编辑后点击「回传至 Dir.studio」，再回到这里读取。空文案使用示例。')
   }
  }catch(e){win?.close();show(String(e))}finally{setBusy(false)}
 }
 async function render(){
  if(busy||!approve())return
  setBusy(true);show('正在本机渲染…')
  try{
   const result=await post<{uid:string,frames:number}>('remotion',{...packet,approved:true})
   record(JSON.stringify(packet));ready(result.uid);await c.refreshCatalog()
   show('已入库 · '+result.frames+' 帧。可在下方「已生成素材」插入时间轴。')
  }catch(e){show(String(e))}finally{setBusy(false)}
 }
 return <div style={{display:'grid',gap:12,minWidth:0}}>
  <div className="ds-kinds"><button aria-pressed={!advanced} onClick={()=>enter(false)}>场景与自定义代码</button><button aria-pressed={advanced} onClick={()=>enter(true)}>电影镜头、花字与商业片</button></div>
  {advanced?<ArtDesk c={c} index={index} ratio={ratio}/>:<>
  <div className="ds-row"><button className="ds-primary" disabled={busy} onClick={()=>studio(false)}>打开 Remotion 工作台 ↗</button>
   <button disabled={busy} onClick={()=>studio(true)}>读取 Studio 回传</button>
   {link&&<a href={link} target="_blank" rel="noreferrer">返回已打开的 Studio</a>}</div>
  <div className="ds-row"><button disabled={busy} onClick={()=>studio(true,true)}>恢复已有工程</button><small>Studio 修改后请先回传。原片仅按登记位置读取。</small></div>
  <details open={!!code||undefined} style={{padding:12,border:'1px solid #cfdef3',borderRadius:9}}>
   <summary style={{cursor:'pointer',fontWeight:650}}>Agent 自主创作 · React 代码与外部素材</summary>
   <div style={{display:'grid',gap:9,marginTop:10}}>
    <textarea aria-label="动画创意" rows={3} value={brief} onChange={e=>request(e.target.value)} placeholder="例如，朱红双门打开，露出展会实拍，金色线条引出主题。"/>
    <select aria-label="关联原片" value="" onChange={e=>{if(e.target.value)assign([...media,e.target.value])}} disabled={media.length>=12}>
     <option value="">＋ 从素材资产选择视频或图片</option>
     {assets.filter(a=>!media.includes(a.id)).map(a=><option key={a.id} value={a.id}>{a.name}</option>)}
    </select>
    {media.map((id,i)=><button key={id} onClick={()=>assign(media.filter(v=>v!==id))}>Media {i}　{assets.find(a=>a.id===id)?.name||'素材缺失'}　×</button>)}
    <div className="ds-flex">
     <button disabled={busy||!brief.trim()} onClick={()=>generate()}>依据导演方案编写 JSX</button>
     <button disabled={busy||!brief.trim()||!code.trim()} onClick={()=>generate(true)}>用 Agent 修改当前 JSX</button>
     {prior&&<button disabled={busy} onClick={()=>{setCode(prior);restoreCode('');show('已恢复修改前的源码，未写入 Studio。')}}>恢复修改前源码</button>}
     <button disabled={busy||!brief.trim()} onClick={async()=>{try{
       const spec='请按以下要求'+(code.trim()?'修改已提供的':'编写')+' Dir.studio 纯画面 Remotion Design 组件。'+aspect+'，30 fps，共 '+scenes.reduce((n,x)=>n+x.frames,0)+' 帧，'+(alpha?'透明背景。':'带底色。')+'保留未要求变动的外部素材顺序。只返回待审阅源码，先不要渲染或写轨。\n'+brief
       await navigator.clipboard.writeText(spec);show('指令已复制。未复制源码、素材路径或工程文件。')
     }catch{show('当前浏览器未允许复制，请手动选择上方创意。')}}}>复制修改指令</button>
    </div>
    <textarea aria-label="React 动画源码" rows={9} disabled={busy} style={{fontFamily:'monospace'}} placeholder="function Design({frame,frames,width,height,title,subtitle,transparent}) { return <AbsoluteFill/> }" value={code} onChange={e=>setCode(e.target.value)}/>
    <small>代码接管全部画面，使用总时长和首场文案。内置 React、AbsoluteFill、Sequence、interpolate、spring、Media。请审查所有代码后运行。</small>
    {Object.entries(layers).map(([name,src])=><details key={name}><summary>源码层 · {name}</summary>
      <textarea aria-label={name} rows={10} style={{width:'100%',fontFamily:'monospace'}} value={src} onChange={e=>setLayers({...layers,[name]:e.target.value})}/>
    </details>)}
    {folder&&<small style={{overflowWrap:'anywhere'}}>{folder}<br/>{files.join(' · ')}</small>}
   </div>
  </details>
  <div className="ds-row"><label>输出 <select value={alpha?'alpha':'base'} onChange={e=>setAlpha(e.target.value==='alpha')}>
   <option value="base">带背景 · MP4</option><option value="alpha">透明 · ProRes 4444 MOV</option></select></label>
   <small>30 fps · 静音 · 共 {(scenes.reduce((n,x)=>n+x.frames,0)/30).toFixed(2)} 秒</small></div>
  <div className="ds-tabs" style={{flexWrap:'wrap'}}>{scenes.map((x,i)=><button key={i} aria-pressed={pos===i} onClick={()=>load(scenes,i)}>{i+1} · {templates[x.template]}</button>)}</div>
  <div className="ds-row">
   <button disabled={scenes.length>=12} onClick={()=>load([...scenes,{...current,text:'',sub:''}],scenes.length)}>＋ 添加场景</button>
   <button disabled={!pos} onClick={()=>shift(-1)}>前移</button>
   <button disabled={pos===scenes.length-1} onClick={()=>shift(1)}>后移</button>
   <button disabled={scenes.length<=1} onClick={()=>load(others,Math.max(0,pos-1))}>移除本场</button>
  </div>
  <div className="ds-row">
   <label>模板 <select value={template} onChange={e=>pick(+e.target.value)}>{templates.map((x,i)=><option key={x} value={i}>{x}</option>)}</select></label>
   <label>入场 <select value={move} onChange={e=>animate(e.target.value)}>{['自动','上浮','滑入','弹入','淡入'].map(x=><option key={x}>{x}</option>)}</select></label>
   <button onClick={()=>write(samples[template])}>使用示例</button>
  </div>
  <textarea aria-label="主文案" rows={3} maxLength={160} placeholder={template===3?'每行一个名称和数值，填写 2 至 6 项':template===4?'每行一个节点，填写 2 至 6 项':'主文案 · '+samples[template]} value={text} onChange={e=>write(e.target.value)}/>
  <input aria-label="副标题" maxLength={48} placeholder="副标题（可选）" value={sub} onChange={e=>subtitle(e.target.value)}/>
  <div className="ds-row">
   <label>画幅 <select value={aspect} onChange={e=>format(e.target.value)}>{['16:9','9:16','1:1','2:1'].map(x=><option key={x}>{x}</option>)}</select></label>
   <label>时长 <input type="number" min={0.5} max={15} step={0.1} value={seconds} style={{width:80}} onChange={e=>duration(e.target.value)}/> 秒</label>
  </div>
  <div className="ds-row">{['强调色','背景色','文字色'].map((x,i)=><label key={x}>{x} <input style={{padding:2,width:42,height:30,verticalAlign:'middle'}} type="color" value={colors[i]} onChange={e=>palette(colors.map((v,j)=>i===j?e.target.value:v))}/></label>)}</div>
  <button className="ds-primary" disabled={busy||(!text.trim()&&template!==9)||+seconds<.5||+seconds>15} onClick={render}>{busy?'渲染中…':'渲染并加入素材资产'}</button>
  <output>{message}</output>
  {uid&&<><small>{rendered!==JSON.stringify(packet)?'参数已变动，下面是上次渲染。':alpha?'灰蓝底仅供预览，插入时使用透明 MOV。':'带背景成片'}</small><video style={{width:'100%',maxHeight:300,background:'#102338'}} controls muted playsInline src={'/dir/motion/'+c.key+'/'+uid}/>
  <button disabled={busy||c.busy||!shot||shot.locked||rendered!==JSON.stringify(packet)} onClick={()=>c.send('insert',{id:shot!.id,uid,full:true})}>{shot?'插入时间轴 · '+shot.id:'请先建立时间线'}</button></>}
  </>}
 </div>
}
