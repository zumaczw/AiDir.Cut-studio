import {useState} from 'react'
import type {State} from './director_workspace/LocalCut'
import {post} from './Direction'
import {mediaList} from './ArtDesk'

type Guide={recipe:string,guide:string,boards:{design:Record<string,string>,route:string}[]}
const cameras=[
 ['连贯运镜','沿主体运动方向跟随，前镜动作未结束时切入后镜，保持视线轴和光向一致。'],
 ['微距产品','低机位贴近材质边缘，以侧逆光勾勒轮廓。焦点移到真实字标后减速停稳。'],
 ['访谈纪实','固定采访视线与机位，保留回答前后的呼吸和反应。证据镜头覆盖剪点，原声连续。'],
 ['中国工艺','用工具或手部动作衔接原材、加工与成品，保留纹理和真实工序。'],
 ['IP 标志 · 极简轮廓','提取原创形象的单一辨识点，几何轮廓和负形清楚，两种主色，小尺寸测试。'],
 ['IP 标志 · 柔光立体','保留原创形象比例。用柔和侧光突出轮廓，材质与品牌一致，标志边缘清楚。']]
export function Language({c,index,apply,ip=false,action}:{action?:string,c:State,index:number,apply:(v:string)=>void,ip?:boolean}){
 const [choice,pick]=useState(0),[board,set]=useState<Guide>(),[status,report]=useState('')
 const v=c.plan?.shots[index]
 return <details className="ds-extra">
 <summary>{ip?'镜头语言与 IP 设计':'镜头语言与连续性'}</summary>
 <div className="ds-tools">
 <select aria-label="摄影建议" value={choice} onChange={e=>pick(+e.target.value)}>
 {cameras.slice(0,ip?6:4).map(([k],i)=><option value={i} key={k}>{k}</option>)}</select>
 <small>{cameras[choice][1]}</small>
 <button type="button" onClick={()=>apply(cameras[choice][1])}>{action||(ip?'追加到创作要求':'追加到运镜与转场')}</button>
 {v&&<button type="button" onClick={async()=>{try{set(await post<Guide>('artDesk',{action:'direction',key:c.key,text:v.visualBrief||v.text}));report('')}catch(e){report(String(e))}}}>按本镜及邻镜分析</button>}
 {board?.boards[index]&&<>{Object.entries(board.boards[index].design).map(([k,t])=><small key={k}>{k} · {t}</small>)}
 <button type="button" onClick={()=>apply(Object.values(board.boards[index].design).join('。'))}>填入本镜建议</button></>}
 {status&&<output>{status}</output>}
 </div>
 </details>
}
export function DirectionAdvice({c,text}:{c:State,text:string}){
 const [g,set]=useState<Guide>(),[error,show]=useState('')
 return <details className="ds-extra" onToggle={async e=>{
  if(e.currentTarget.open)try{set(await post<Guide>('artDesk',{action:'direction',key:c.key,text:text+' '+c.baseline.slice(0,1200)}));show('')}catch(e){show(String(e))}
 }}>
 <summary>本机视觉建议与片型结构</summary><div className="ds-tools">
 {error&&<output>{error}</output>}{g&&<><b>{g.recipe||'按原脚本与已有对白组织'}</b><small>{g.guide}</small>
 {g.boards.map((b,i)=><small key={i}>{c.plan?.shots[i]?.id} · {b.route} · {b.design['衔接']}</small>)}</>}
 </div></details>
}

type Row={goal?:number,strength?:number,uid:string,frame:number,frames:number,source:number,role:string,error?:string}
export function Supplement({c,frame,foley=false,music=false}:{c:State,frame:number,foley?:boolean,music?:boolean}){
 const [msg,show]=useState(''),[rows,set]=useState<Row[]>([]),[busy,wait]=useState(false)
 const [selected,select]=useState<string[]>([]),[amount,duration]=useState(30),[note,write]=useState('')
 const [choices,assign]=useState<Record<string,string>>({}),[version,rev]=useState('')
 const [levels,curve]=useState('50')
 const [mode,change]=useState(music?'music':'visual')
 const [query,search]=useState(''),[preview,inspect]=useState('')
 const all=mediaList(c),pending=c.plan?.pendingAdditions||[]
 const audio=all.filter(a=>a.type==='audio')
 const events=c.plan?.layers?.flatMap(l=>(l.events||[]).flatMap(([at,name],i)=>l.handled?.includes(i)||at>=Math.round(l.duration*30)?[]:[{id:l.uid+':'+i,at:Math.round(l.start*30)+at,name}]))||[]
 const name=(id:string)=>all.find(a=>a.id===id)?.name
 const filtered=all.filter(a=>(a.type==='audio')===(mode!=='visual')&&a.name.toLowerCase().includes(query.trim().toLowerCase()))
 const current=all.find(a=>a.id===preview)
 async function scan(){
  wait(true);show('')
  try{
   const {path}=await post<{path:string}>('pick',{folder:true})
   if(!path)return
   show('正在读取文件夹…')
   const r=await post<{found:number,skipped:number,warning?:string}>('linkMedia',{key:c.key,paths:path})
   await c.refreshCatalog()
   show('已登记 '+r.found+' 个文件，跳过 '+r.skipped+' 个。未改变时间线。'+(r.warning||''))
  }catch(e){show(String(e))}finally{wait(false)}
 }
 async function score(){
  wait(true);show('正在分析所选音乐的实际响度…');set([])
  try{
   if(!levels.trim())throw Error('请填写强度')
   const goals=levels.trim().split(/[,，、\s]+/).map(Number)
   const r=await post<{rows:Row[]}>('energyCurve',{key:c.key,rev:c.rev,selected,levels:goals})
   set(r.rows);rev(c.rev);show('已按实际声音能量选择源区间。确认后写入空轨，已有声音会保留并同时播放。')
  }catch(e){show(String(e))}finally{wait(false)}
 }
 async function decide(){
  if(!confirm(foley?'发送动作名称和候选声音文件名、时长，请 Agent 配对？':'只发送所选素材名称、标签、时长和分镜说明，请 Agent 建议铺排？不会上传原片。'))return
  wait(true);show('正在请求建议…')
  try{
   const r=await post<{rows:Row[],choices:Record<string,string>}>('arrangeDesk',{key:c.key,rev:c.rev,confirmed:true,selected,foley,mode,note})
   set(r.rows);assign(r.choices);rev(c.rev);show('请核对下方建议，未写入时间轴。')
  }catch(e){show(String(e))}finally{wait(false)}
 }
 if(foley)return <div className="ds-tools">
 <b>动画落点 · 待补 {events.length}</b>
 <small>只处理采用动画时开启的音效匹配。已完成的落点和人工修改会保留。</small>
 {events.map(e=><label key={e.id}>{e.name} · 第 {e.at} 帧<select value={choices[e.id]||''} onChange={ev=>{rev(c.rev);assign({...choices,[e.id]:ev.target.value})}}><option value="">暂不指定</option>{audio.map(a=><option key={a.id} value={a.id}>{a.name}</option>)}</select></label>)}
 <button disabled={c.busy||!events.length} onClick={()=>c.send('foley')}>本地仅补配待处理音效</button>
 <button disabled={busy||!events.length||!audio.length} onClick={decide}>Agent 补配建议</button>
 <button disabled={c.busy||version!==c.rev||!Object.values(choices).some(Boolean)} onClick={()=>c.send('foley',{choices})}>采用指定音效</button><output>{msg}</output>
 </div>
 return <div className="ds-tools">
 <div className="ds-flex">
   <button disabled={busy||c.busy} onClick={scan}>新素材文件夹</button>
   <button disabled={busy||c.busy} onClick={async()=>{try{await c.refreshCatalog();c.send('read');set([]);show('已请求刷新时间线与素材。')}catch(e){show(String(e))}}}>刷新序列</button>
 </div>
 <small>使用原位置文件，勾选后再编排。保留主画面及原音轨。</small>
 <input aria-label="搜索补充素材" placeholder="按文件名筛选，不改变勾选" value={query} onChange={e=>search(e.target.value)}/>
 <select aria-label="补充类型" value={mode} onChange={e=>{change(e.target.value);select([]);set([]);inspect('');search('')}}><option value="visual">覆盖镜头 / 设计图</option><option value="music">配乐</option><option value="sfx">音效</option></select>
 <label>播放头插入帧数<input type="number" min="1" value={amount} onChange={e=>duration(+e.target.value)}/></label>
 {current&&<div className="ds-extra">
  <b>{current.name}</b>
  {current.type==='audio'?<audio style={{width:'100%'}} controls preload="none" src={'/dir/listen/'+c.key+'/'+current.id}/>:<>
   <img style={{width:'100%',maxHeight:180,objectFit:'contain'}} alt="补充素材预览" src={'/dir/frame/'+c.key+'/'+current.id+'/0'}/>
   {current.type==='video'&&<small>首帧 · {current.duration.toFixed(2)} 秒</small>}
  </>}
  <button onClick={()=>inspect('')}>关闭预览</button>
 </div>}
 <small>补充素材列表 · {filtered.length} 项　已选 {selected.length} 项</small>
 <div style={{maxHeight:260,overflow:'auto'}}>{filtered.map(a=><div className="ds-flex" key={a.id}>
 <label><input type="checkbox" checked={selected.includes(a.id)} onChange={e=>{set([]);select(e.target.checked?[...selected,a.id]:selected.filter(v=>v!==a.id))}}/>{a.name}</label>
 <button aria-pressed={a.id===preview} onClick={()=>inspect(a.id===preview?'':a.id)}>{a.type==='audio'?'试听':'预览'}</button>
 <button disabled={c.busy} onClick={()=>c.send('supplement',{rows:[{uid:a.id,frame,frames:amount,role:mode}]})}>放至播放头</button></div>)}</div>
 {mode==='music'&&<details><summary>情绪曲线配乐 · 本机</summary>
 <label>相对强度<input value={levels} onChange={e=>{curve(e.target.value);set([])}} placeholder="25，75，45"/></label>
 <small>每段 0–100，逗号分隔，按镜头数分段。只使用已选声音，不生成音乐。</small>
 <button disabled={busy||!selected.length} onClick={score}>预览配乐与入点</button></details>}
 <textarea value={note} onChange={e=>write(e.target.value)} placeholder="补镜要求、情绪曲线、音乐段落或音效落点"/>
 <button disabled={busy||!selected.length} onClick={decide}>Agent 编排所选素材</button>
 {rows.map((r,i)=><small key={i}>{name(r.uid)} · 第 {r.frame} 帧 · 源入 {r.source} · 长 {r.frames} 帧{r.strength!=null&&r.goal!=null?" · 实际 "+Math.round(r.strength*100)+" / 目标 "+Math.round(r.goal*100):""}</small>)}
 {!!rows.length&&<button disabled={c.busy||version!==c.rev} onClick={()=>c.send('supplement',{rows})}>确认铺到空轨</button>}
 {!!pending.length&&<>{pending.map((r,i)=><small key={i}>{name(r.uid)} · {r.error}</small>)}<button disabled={c.busy} onClick={()=>c.send('supplement',{rows:pending})}>仅重试失败项</button></>}
 <output>{msg}</output></div>
}
