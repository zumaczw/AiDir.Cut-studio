import {useEffect,useState} from 'react'
import {post} from './Direction'
import type {State} from './director_workspace/LocalCut'
import './desk-tools.css'

type Catalog={formats:Record<string,string[]>,motions:string[],cinema:string[],titles:string[],modes:string[],axes:string[]}
type Draft={id:string,kind:string,text:string,rev:string,frames:number,alpha:boolean,axes:Record<string,number>,folder:string,issues:string[],modified:boolean,sourceHash:string}
type Movie={pulse?:{uid:string,offset:number,frames:number},uid:string,id:string,frames:number,events:[number,string][],created:number,rev:string}
type Template={id:string,name:string,kind:string,archived:boolean}
type Props={c:State,index:number,frame?:number,ratio?:string,group?:string}
type Profile={name:string,colors:string[],guide:string,font:string,version?:string}
const blank:Profile={name:'',colors:['#3177ed','#102338','#ffffff'],font:'',guide:''}

export function mediaList(c:State){
 return [...new Map([...(c.plan?.assets||[]),...c.catalog.items].map(a=>[a.id,a])).values()]
}
export function Brand({c}:{c:State}){
 const [profile,set]=useState(blank),[list,fill]=useState<Profile[]>([]),[message,show]=useState(''),[logo,bind]=useState('')
 async function run(save=false){
  try{
   const r=await post<{current:Profile,profiles:Profile[],logo:string}>('artDesk',{key:c.key,action:save?'brandSave':'brands',...profile,logo})
   fill(r.profiles);set(r.profiles.find(x=>x.name===r.current.name)||blank);bind(r.logo)
   show(save?r.current.name?'已保存同名品牌规范，标志只在本项目使用。':'本项目已解除品牌绑定。':'')
  }catch(e){show(String(e))}
 }
 return <details className="ds-extra" onToggle={e=>{if(e.currentTarget.open)void run()}}>
  <summary>品牌视觉记忆</summary>
  <div className="ds-tools">
  <select aria-label="选择已有品牌" value={profile.version||''} onChange={e=>{set(list.find(x=>x.version===e.target.value)||blank);bind('')}}>
   <option value="">新品牌</option>{list.map(x=><option key={x.name} value={x.version}>{x.name}</option>)}
  </select>
  <label>品牌名称<input value={profile.name} onChange={e=>set({...profile,name:e.target.value})} placeholder="留空保存可解除绑定"/></label>
  <div className="ds-flex">{['强调色','背景色','文字色'].map((name,i)=><label key={name}>{name}<input type="color" value={profile.colors[i]} onChange={e=>set({...profile,colors:profile.colors.map((v,j)=>i===j?e.target.value:v)})}/></label>)}</div>
  <label>本机字体<input value={profile.font} placeholder="Microsoft YaHei" onChange={e=>set({...profile,font:e.target.value})}/></label>
  <label>标志原图<select value={logo} onChange={e=>bind(e.target.value)}><option value="">不指定</option>{mediaList(c).filter(a=>a.type==='image').map(a=><option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
  <label>构图、光影和禁用元素<textarea rows={2} value={profile.guide} onChange={e=>set({...profile,guide:e.target.value})}/></label>
  <button type="button" onClick={()=>{if(!profile.version||confirm('同名品牌规范由本机项目共享，确认保存？'))void run(true)}}>保存品牌规范</button>
  <output>{message}</output>
  </div>
 </details>
}

const groups=['动效','电影镜头','花字','商业片']
export function suggestions(text:string,title:boolean){
 const rules:[RegExp,string,string][] = title?[
  [/数字|数据|%|\d/,'数字冲击','关键词重构'],[/对话|搜索|界面/,'搜索框输入','逐字弹簧动画'],
  [/句|换行|\n/,'行间接力','遮罩文字揭示'],[/曲线|环形/,'曲线路径文字','情绪化文字演绎'],[/.*/,'逐词重音','高张力动态文字']
 ]:[
  [/声波|节拍|音乐|声音/,'声音脉冲','无缝循环动画'],[/水墨|刺绣|瓷|非遗/,'墨线入画','品牌揭晓'],
  [/标志|吉祥物|logo|\bIP\b/i,'标志呼吸','品牌揭晓'],[/鼠标|点击|界面|操作|软件/,'局部聚焦演示','软件操作演示'],
  [/数据|增长|年度/,'数据叙事动画','商业卡片展示'],[/原理|流程/,'SVG 原理演绎','三维产品分解'],[/.*/,'形态接力','电影化产品运镜']]
 return rules.find(([r])=>r.test(text))!.slice(1) as string[]
}
export function ArtDesk({c,index,ratio='16:9',frame,group='动效'}:Props){
 const key=c.key
 const [tab,choose]=useState(group),[catalog,set]=useState<Catalog>(),[selected,pick]=useState('')
 const [drafts,list]=useState<Draft[]>([]),[id,select]=useState(''),[busy,wait]=useState(''),[msg,report]=useState('')
 const [text,write]=useState(''),[sub,subtitle]=useState(''),[seconds,duration]=useState(group==='商业片'?20:3)
 const [aspect,format]=useState(ratio),[alpha,check]=useState(true),[reverse,flip]=useState(false),[speed,rate]=useState(1)
 const [x,left]=useState(34),[y,top]=useState(43),[audio,sound]=useState(''),[offset,start]=useState(0)
 const [parts,change]=useState<string[]>([]),[weights,weight]=useState<number[]>([]),[pictures,picture]=useState<string[]>([])
 const [table,input]=useState(''),[excel,file]=useState(''),[batch,many]=useState(false),[versions,history]=useState<Movie[]>([])
 const [mid,show]=useState(''),[url,link]=useState(''),[mode,polish]=useState('自动优化'),[note,brief]=useState('')
 const [name,title]=useState(''),[shelf,fill]=useState<Template[]>([]),[archived,filter]=useState(false)
 const [manual,tune]=useState(false),[axes,axis]=useState<Record<string,number>>({}),[foley,match]=useState(false)
 const [code,review]=useState(''),[trusted,trust]=useState(''),[brandLogo,logo]=useState('')
 const [preset,jump]=useState('')
 useEffect(()=>{
  function find(e:Event){jump((e as CustomEvent<string>).detail)}
  window.addEventListener('ds-preset',find)
  return ()=>window.removeEventListener('ds-preset',find)
 },[])
 useEffect(()=>{
  if(!preset||!catalog||busy)return
  const group=catalog.motions.includes(preset)?'动效':catalog.cinema.includes(preset)?'电影镜头':catalog.titles.includes(preset)?'花字':Object.hasOwn(catalog.formats,preset)?'商业片':''
  if(!group)return
  jump('')
  if((parts.some(Boolean)||pictures.some(Boolean)||weights.some(Boolean)||table||excel)&&!confirm('切换到「'+preset+'」会重置当前分幕配图与权重。继续吗？'))return
  if(group!==tab)duration(group==='商业片'?20:3)
  choose(group);many(false);chooseType(preset)
 },[preset,catalog,busy])
 const [params,parameters]=useState<Record<string,unknown>>()
 const call=<T,>(action:string,extra:object={})=>post<T>('artDesk',{key,action,...extra})
 async function refresh(next?:string){
  const r=await call<{items:Draft[]}>('list')
  list(r.items)
  if(next)select(next)
  else if(!id&&r.items.length)select(r.items[0].id)
 }
 async function templates(){fill((await call<{items:Template[]}>('templates')).items)}
 useEffect(()=>{
  void Promise.all([call<Catalog>('catalog').then(set),refresh(),templates(),call<{logo:string}>('brands').then(b=>logo(b.logo))]).catch(e=>report(String(e)))
 },[key])
 useEffect(()=>{
  let current=true
  history([]);show('');review('');trust('');parameters(undefined)
  if(id)call<{items:Movie[]}>('history',{id}).then(r=>{if(current){history(r.items);show(r.items[0]?.uid||'')}}).catch(e=>report(String(e)))
  return ()=>{current=false}
 },[id])
 const movie=versions.find(v=>v.uid===mid),draft=drafts.find(d=>d.id===id)
 const campaign=tab==='商业片',letter=tab==='花字'
 const types=catalog?(campaign?Object.keys(catalog.formats):letter?catalog.titles:tab==='电影镜头'?catalog.cinema:catalog.motions):[]
 const kind=selected||types[0]||''
 const stages=catalog?.formats[kind]||[]
 const images=mediaList(c).filter(a=>a.type==='image'),audios=mediaList(c).filter(a=>a.type==='audio')
 const at=frame??Math.round((c.plan?.shots.slice(0,index)||[]).reduce((n,s)=>n+s.duration,0)*30)
 const pulse=movie?.pulse
 const locations=pulse?[
  ...(c.plan?.voiceId===pulse.uid||c.plan?.musicId===pulse.uid?[{track:c.plan?.voiceId===pulse.uid?'A1':'A3',start:0,inSec:0,duration:audios.find(a=>a.id===pulse.uid)?.duration||0}]:[]),
  ...(c.plan?.layers||[]).filter(v=>v.assetId===pulse.uid&&v.track.startsWith('A'))
 ].filter(v=>pulse.offset>=v.inSec&&Math.round((v.inSec+v.duration-pulse.offset)*30)>=pulse.frames).map(v=>({track:v.track,at:Math.round((v.start+pulse.offset-v.inSec)*30)})):[]
 function media(j:number){
  return <select aria-label={'场景配图 '+(j+1)} value={pictures[j]||''} onChange={e=>{const a=pictures.slice();a[j]=e.target.value;picture(a)}}>
   <option value="">不配图</option>{images.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}
  </select>
 }
 function chooseType(value:string){pick(value);change([]);weight([]);picture([])}
 async function run(label:string,f:()=>Promise<string>){
  if(busy)return
  wait(label);report('')
  try{report(await f())}catch(e){report(String(e))}finally{wait('')}
 }
 function preview(create?:()=>Promise<{drafts:Draft[],errors:string[]}>){
  const page=window.open('about:blank','_blank')
  if(page)page.opener=null
  void run('准备可编辑工程与 Studio 预览',async()=>{
   let target=id,hint=''
   try{
    if(create){
     const r=await create()
     target=r.drafts[0].id
     hint='已创建 '+r.drafts.length+' 份。'+(r.errors||[]).join(' ')
     await refresh(target)
    }
    const r=await call<{url:string,draft:Draft}>('open',{id:target,approvedHash:trusted})
    link(r.url);if(page)page.location.replace(r.url)
    await refresh(target)
    return hint+' 在 Studio 点「编辑内容」和「保存参数」。确认渲染后再单独采用。'
   }catch(e){page?.close();throw Error(hint+String(e))}
  })
 }
 const bindings=Object.fromEntries(pictures.flatMap((p,i)=>p?[[String(i+1),p]]:[]))
 function create(){
  const multiple=campaign&&batch
  const images=multiple?{}:{...bindings}
  if(!multiple&&brandLogo&&!images['1']&&['标志呼吸','品牌揭晓'].includes(kind))images['1']=brandLogo
  preview(()=>post('artDraft',{key,kind,ratio:aspect,seconds,text,sub:letter?'':sub,speed,reverse,alpha,images,audio,offset,focus:[x,y],
   table:multiple?table:'',excel:multiple?excel:'',body:stages.map((_,i)=>parts[i]||'').join('|'),weights:stages.map((_,i)=>weights[i]??1).join(',')}))
 }
 const changed=draft?.modified&&draft.sourceHash!==trusted
 const trigger=(agent:boolean)=>{
  if(!draft||agent&&!confirm('将本稿文案、视觉参数、品牌规范和要求交给已绑定 Agent，可能使用额度。只修改副本。'))return
  preview(async()=>{
   const r=await post<{draft:Draft,note:string}>('artPolish',{key,id,approvedHash:trusted,mode,note:agent?note:'',agent,confirmed:agent,axes:manual?{...draft.axes,...axes}:{}})
   return {drafts:[r.draft],errors:[r.note]}
  })
 }
 return <div className="ds-tools">
 <div className="ds-kinds">{groups.map(g=><button key={g} aria-pressed={tab===g} disabled={!!busy} onClick={()=>{choose(g);chooseType('');many(false);duration(g==='商业片'?20:3)}}>{g}</button>)}</div>
 <fieldset disabled={!!busy||!catalog} className="ds-tools">
 <label>方案<select aria-label="动效或片型方案" value={kind} onChange={e=>chooseType(e.target.value)}>{types.map(k=><option key={k}>{k}</option>)}</select></label>
 {campaign&&<label><input type="checkbox" checked={batch} onChange={e=>many(e.target.checked)}/> 从 Excel 或粘贴表格批量创建</label>}
 {campaign&&batch?<><label>本地 .xlsx · 最大 1 MB<input type="file" accept=".xlsx" onChange={e=>{
   const f=e.target.files?.[0];file('');if(!f)return
   if(f.size>1048576){report('表格最大 1 MB');return}
   const reader=new FileReader();reader.onload=()=>{file(String(reader.result).split(',')[1]);input('')};reader.readAsDataURL(f)
 }}/></label><textarea rows={4} value={table} placeholder={'主文案\t内容\t时长秒\n展会现场\t开场|演示|签约\t12'} onChange={e=>{input(e.target.value);file('')}}/>
 <small>首行列名必含「主文案」。支持类型、副标题、内容、品牌、时长秒、分幕权重及各幕名称。最多 100 行。只打开首个有效工程。</small></>:<>
 <label>{letter?'花字文案':'主文案'}<textarea rows={2} maxLength={campaign?100:160} value={text} onChange={e=>write(e.target.value)} placeholder={letter?'新品｜首发｜即刻体验':'请输入实际展示文案'}/></label>
 {!letter&&<label>副标题<input value={sub} onChange={e=>subtitle(e.target.value)}/></label>}
 {(tab==='动效'||letter)&&<details><summary>按创意推荐风格 · 本机</summary><div className="ds-flex">{suggestions(text+' '+sub,letter).map(v=><button key={v} onClick={()=>chooseType(v)}>{v}</button>)}</div></details>}
 {campaign?stages.map((label,i)=><div className="ds-tools" key={kind+i}><label>{i+1} · {label}<input value={parts[i]||''} maxLength={120} onChange={e=>{const a=parts.slice();a[i]=e.target.value;change(a)}}/></label>
  <div className="ds-flex">{media(i)}<label>时长权重<input type="number" min=".01" max="3600" step=".1" value={weights[i]??1} onChange={e=>{const a=weights.slice();a[i]=Number(e.target.value);weight(a)}}/></label></div></div>):kind==='声音脉冲'?<>
   <label>项目声音<select value={audio} onChange={e=>sound(e.target.value)}><option value="">选择声音素材</option>{audios.map(a=><option key={a.id} value={a.id}>{a.name}</option>)}</select></label>
   <label>源起点 / 秒<input type="number" step=".1" min="0" value={offset} onChange={e=>start(+e.target.value)}/></label>
   <small>按 50 Hz 读取响度，生成静音图形。声源已铺轨时，可按对应的声音起点采用。</small></>:<label>设计素材{media(0)}</label>}
 {kind==='局部聚焦演示'&&<>
  <div className="ds-focus" role="application" tabIndex={0} aria-label="点击或用方向键定位焦点" onKeyDown={e=>{
   const d=e.shiftKey?5:1,cap=(v:number)=>Math.min(95,Math.max(5,v))
   if(!e.key.startsWith('Arrow'))return
   e.preventDefault();e.stopPropagation();left(cap(x+(e.key==='ArrowRight'?d:e.key==='ArrowLeft'?-d:0)));top(cap(y+(e.key==='ArrowDown'?d:e.key==='ArrowUp'?-d:0)))
  }} onClick={e=>{const r=e.currentTarget.getBoundingClientRect(),cap=(v:number)=>Math.min(95,Math.max(5,Math.round(v*100)));left(cap((e.clientX-r.left)/r.width));top(cap((e.clientY-r.top)/r.height))}}>
   {pictures[0]&&<img src={'/dir/frame/'+key+'/'+pictures[0]+'/0'} alt="配图"/>}<i style={{left:x+'%',top:y+'%'}}/>
  </div>
  <div className="ds-flex">{[x,y].map((v,i)=><label key={i}>{i?'Y':'X'} · {v}%<input type="range" min="5" max="95" value={v} onChange={e=>(i?top:left)(+e.target.value)}/></label>)}</div>
 </>}
 {!campaign&&<div className="ds-flex"><label>动画倍速<input type="number" step=".1" min=".6" max="2" value={speed} onChange={e=>rate(+e.target.value)}/></label><label><input type="checkbox" checked={reverse} onChange={e=>flip(e.target.checked)}/>反向</label>
 {!letter&&<label><input type="checkbox" checked={alpha} onChange={e=>check(e.target.checked)}/>透明背景</label>}</div>}
 {letter&&<small>最长 5 秒，逐词重音按时间均分。</small>}
 </>}
 <div className="ds-flex"><label>画幅<select value={aspect} onChange={e=>format(e.target.value)}>{['16:9','9:16','1:1','2:1'].map(a=><option key={a}>{a}</option>)}</select></label>
 <label>时长 / 秒<input type="number" step=".1" min={campaign?1:.1} max={campaign?3600:letter?5:15} value={seconds} onChange={e=>duration(+e.target.value)}/></label></div>
 <button className="ds-primary" disabled={!kind||campaign&&batch&&!excel&&!table.trim()} onClick={create}>{campaign&&batch?'批量创建并预览首稿':'创建源工程并预览 ↗'}</button>
 </fieldset>
 <output role="status">{busy||msg}</output>
 {url&&<a target="_blank" href={url} rel="noreferrer">返回 Studio 实时预览 ↗</a>}
 <div className="ds-row"><b>可编辑作品 · {drafts.length}</b><button disabled={!!busy} onClick={()=>run('读取中',async()=>{await refresh();return '已刷新'})}>刷新列表</button></div>
 {draft&&<fieldset disabled={!!busy} className="ds-tools">
 <select aria-label="选择源工程" value={id} onChange={e=>{select(e.target.value);axis({});link('')}}>{drafts.map(d=><option key={d.id} value={d.id}>{d.kind} · {d.text.slice(0,16)} · {d.frames} 帧 · {d.id.slice(0,6)}</option>)}</select>
 <small>{draft.folder}</small>
 {draft.issues.map(t=><small key={t}>{t}</small>)}
 <div className="ds-flex"><button disabled={changed} onClick={()=>preview()}>打开源工程 ↗</button>
 <button onClick={()=>run('读取参数',async()=>{const r=await call<{params:Record<string,unknown>}>('read',{id});parameters(r.params);await refresh();return '已同步 Studio 保存的参数'})}>读取已保存参数</button>
 <button onClick={()=>run('读取源码',async()=>{const r=await call<{source:string,entry:string,draft:Draft}>('source',{id});review(r.source+'\n'+r.entry);list(drafts.map(d=>d.id===id?r.draft:d));return '已读取本机源码'})}>审阅源码</button>
 <button onClick={()=>run('复制修改要求',async()=>{await navigator.clipboard.writeText('编辑 Dir.studio 的源工程 '+draft.folder+'。同步已保存参数，保留时长及未涉及内容。仅更新预览，不渲染、不写时间线。我的要求是 ' +note);return '已复制，可粘贴给项目 Agent'})}>复制 Agent 修改指令</button></div>
 {params&&<details><summary>已保存参数</summary><pre>{JSON.stringify(params,null,2)}</pre></details>}
 {code&&<><textarea readOnly value={code} rows={7}/>{changed&&<button onClick={()=>trust(draft.sourceHash)}>已审阅并信任此版本源码</button>}</>}
 <details><summary>视觉精修 · 保留原稿</summary><div className="ds-tools">
 <select aria-label="精修类型" value={mode} onChange={e=>polish(e.target.value)}>{catalog?.modes.map(m=><option key={m}>{m}</option>)}</select>
 <label><input type="checkbox" checked={manual} onChange={e=>tune(e.target.checked)}/>手动指定精修参数</label>
 {manual&&catalog?.axes.map(k=><label key={k}>{k} · {axes[k]??draft.axes[k]}<input type="range" min="1" max="10" value={axes[k]??draft.axes[k]} onChange={e=>axis({...axes,[k]:+e.target.value})}/></label>)}
 <textarea placeholder="补充 Agent 精修要求" value={note} onChange={e=>brief(e.target.value)}/>
 <div className="ds-flex"><button disabled={changed} onClick={()=>trigger(false)}>本地精修副本</button><button disabled={changed} onClick={()=>trigger(true)}>Agent 精修副本</button></div>
 </div></details>
 <label>模板名称<input placeholder="只存参数，配图按项目选择" value={name} onChange={e=>title(e.target.value)}/></label>
 <button disabled={!name.trim()} onClick={()=>run('保存模板',async()=>{await call('store',{id,name});await templates();return '已保存模板'})}>存为本机模板</button>
 <button disabled={changed} onClick={()=>{if(confirm('确认已预览此版，按已保存参数渲染并加入素材资产？不会自动上轨。'))void run('本机渲染中',async()=>{
  const row=await post<Movie>('artRender',{key,id,rev:draft.rev,approvedHash:trusted,confirmed:true})
  history([row,...versions]);show(row.uid);await c.refreshCatalog();return '已入库 · '+row.frames+' 帧'
 })}}>确认渲染并入库</button>
 {movie&&<><label>成品版本<select value={mid} onChange={e=>show(e.target.value)}>{versions.map(v=><option key={v.uid} value={v.uid}>{new Date(v.created*1000).toLocaleString()} · {v.frames} 帧</option>)}</select></label>
  <video controls muted src={'/dir/motion/'+key+'/'+mid}/>
  {!!movie.events.length&&<label><input type="checkbox" checked={foley} onChange={e=>match(e.target.checked)}/>采用后匹配本地音效 · {movie.events.map(e=>e[1]).join('、')}</label>}
  {locations.map(x=><button key={x.track+':'+x.at} disabled={c.busy||!c.plan} onClick={()=>c.send('artPlace',{uid:mid,frame:x.at,foley})}>对齐 {x.track} 声源 · 第 {x.at} 帧采用</button>)}
  <button disabled={c.busy||!c.plan} onClick={()=>c.send('artPlace',{uid:mid,frame:at,foley})}>采用到空轨 · 第 {at} 帧</button>
  {c.plan?.layers?.filter(l=>l.sourceId===id&&l.assetId!==mid).map(l=><button disabled={c.busy} key={l.uid} onClick={()=>{if(confirm('保留原音轨和剪点，只替换对应的完整画面片段？'))c.send('artPlace',{uid:mid,target:l.uid})}}>原位更新 {l.track} · {l.start.toFixed(2)}s</button>)}
 </>}
 </fieldset>}
 <details><summary>本机模板库 · {shelf.length}</summary><div className="ds-tools"><label><input type="checkbox" checked={archived} onChange={e=>filter(e.target.checked)}/>查看归档</label>
 {shelf.filter(t=>t.archived===archived).map(t=><div key={t.id} className="ds-flex"><b>{t.name} · {t.kind}</b>
 {!archived&&<button disabled={!!busy} onClick={()=>preview(()=>call('reuse',{template:t.id,text,ratio:aspect,images:bindings,audio,offset}))}>套用到新稿</button>}
 <button disabled={!!busy} onClick={()=>run('更新模板',async()=>{await call(archived?'restore':'archive',{template:t.id});await templates();return '已更新'})}>{archived?'恢复':'归档'}</button></div>)}</div></details>
 </div>
}
