import {StudioVoice,type VoiceEntry} from './StudioVoice'
import {StudioSlot,EditRail,Glyph,showSettings} from './StudioChrome'
import {DialogueAlign} from './DialogueAlign'
import {PrecisionTools} from './PrecisionTools'
import {DeskFinder,type Entry} from './DeskFinder'
import './desk-finder.css'
import {DecisionTools} from './DecisionTools'
import {ArtDesk,Brand} from './ArtDesk'
import {Supplement} from './EditorialTools'
import {VoiceLibrary} from './VoiceLibrary'
import {Board21} from './Board21'
import {Director20} from './Director20'
import {CutStation,Composition,Effects,ScriptCard,LineDesk,CueDesk} from './PostDesk'
import {MotionDesk} from './MotionDesk'
import {StudioSync} from './StudioSync'
import {Maker,Returns,useReturns} from './GenerateDesk'
import {Lanes,SavedCut,tc} from './Lanes'
import {useEffect,useRef,useState,type ReactNode} from 'react'
import {Guide,post,pick} from './Direction'
import {LocalShot,Timeline,ReviewDesk,useCut,type Linked,type Catalog,type State} from './director_workspace/LocalCut'
import type {WorkspaceFlatProps} from './director_workspace/contracts'
import {MarkdownText} from './MarkdownText'

export const workspaces=[['plan','导演方案与剧本'],['script','素材资产'],['canvas','创作画布'],['assets','AI 生成'],['edit','剪辑与后期'],['final','最终交付']] as const
export type Page=typeof workspaces[number][0]
type Props={page:Page,go:(p:Page)=>void,flat:WorkspaceFlatProps,editPlan:()=>void,experience? :()=>void,assetView:(embedded:boolean,audio?:boolean)=>ReactNode,native:ReactNode,references:ReactNode,locations:ReactNode}
function Tabs({labels,active,choose}:{labels:string[],active:number,choose:(i:number)=>void}){
 return <div className="ds-tabs">{labels.map((label,i)=><button key={label} aria-pressed={i===active} onClick={()=>choose(i)}>{label}</button>)}</div>
}
function art(c:State,id:string,t=0){return '/dir/frame/'+c.key+'/'+id+'/'+Math.round(t*30)}
function combined(c:State){
 return [...new Map([...(c.plan?.assets||[]),...c.catalog.items].map(x=>[x.id,x as Linked])).values()]
}
function stamp(t:number){
 const f=Math.max(0,Math.round(t*30))
 return [Math.floor(f/108000),Math.floor(f/1800)%60,Math.floor(f/30)%60,f%30].map(n=>String(n).padStart(2,'0')).join(':')
}
function useJob(){
 const [running,set]=useState(false),[message,show]=useState('')
 async function run(text:string,job:()=>Promise<string>){
  if(running)return
  set(true);show(text)
  try{show(await job())}catch(e){show(e instanceof Error?e.message:String(e))}finally{set(false)}
 }
 return {running,message,run}
}

export function StudioPages(props:Props){
 const {page,go,flat,locations,references,native,assetView,experience,editPlan}=props
 const c=useCut()
 const {project,snapshot}=flat
 const memory='ds-navigation:'+project.id
 const toolHint=new URLSearchParams(location.search).get('tool')
 useEffect(()=>{
  if(!toolHint||!['remotion','voice','voices'].includes(toolHint))return
  const url=new URL(location.href)
  url.searchParams.delete('tool')
  history.replaceState(history.state,'',url)
 },[project.id])
 const [pref]=useState(()=>{
  const values=(sessionStorage.getItem(memory)||'').split(',').map(Number)
  const safe=(i:number,length:number)=>Number.isInteger(values[i])&&values[i]>=0&&values[i]<length?values[i]:0
  const tool=safe(3,editGroups.length)
  return {tab:safe(0,5),asset:safe(1,6),script:safe(2,3),tool,part:safe(4,editGroups[tool].length)}
 })
 const [tab,show]=useState(toolHint==='voices'?4:pref.tab)
 const [shot,choose]=useState(()=>Math.max(0,Number(sessionStorage.getItem('ds-shot-'+project.id))||0))
 const [assetTab,library]=useState(toolHint==='remotion'?5:toolHint==='voice'?2:pref.asset)
 const [detail,open]=useState(false)
 const [part,partTo]=useState(toolHint==='voice'?0:pref.part)
 const [editTool,setTool]=useState(toolHint==='voice'?1:pref.tool)
 const [target,setTarget]=useState<{sceneId:string,id:string}>()
 const [scriptTab,script]=useState(pref.script)
 useEffect(()=>{sessionStorage.setItem('ds-shot-'+project.id,String(shot))},[project.id,shot])
 useEffect(()=>{
  sessionStorage.setItem(memory,[tab,assetTab,scriptTab,editTool,part].join(','))
 },[memory,tab,assetTab,scriptTab,editTool,part])
 const [handoff,setVoice]=useState<{index:number,entry:VoiceEntry}>()
 const [seed,promptFor]=useState(''),[refId,setRef]=useState('')
 useEffect(()=>{if(page!=='assets'||assetTab!==2||handoff?.index!==shot)setVoice(undefined)},[page,assetTab,shot])
 const jobs=useReturns(c)
 function tool(i:number){setTool(i);partTo(0)}
 function navigate([code,title,,,target,t,p,path,note]:Entry){
  if(target==='quota'||target==='link'){
   showSettings(target==='quota'?'.ds-meter':'#agentStatus')
  }else if(target==='chat'||target==='tasks'){
   window.dispatchEvent(new CustomEvent('ds-assistant',{detail:target==='tasks'?3:0}))
  }else{
   window.dispatchEvent(new CustomEvent('ds-assistant',{detail:-1}))
   if(target==='edit'){setTool(t);partTo(p)}
   if(target==='script')show(t)
   if(target==='plan')script(t)
   if(target==='assets'){library(t);promptFor('');setRef('')}
   go(target)
  }
  return [code,title,'→',path,note].filter(Boolean).join(' ')
 }

 useEffect(()=>{
  if(flat.storyNavigationRequest){go('plan');script(2);open(true)}
 },[flat.storyNavigationRequest])
 useEffect(()=>{if(page==='plan'&&scriptTab===2)open(true)},[scriptTab,page])
 if(!c)return null
 const s=c.plan
 const scenes=snapshot.director_script?.scenes||[]
 const rows=scenes.flatMap(scene=>scene.shots.map(v=>({scene,shot:v})))
 const index=Math.min(shot,Math.max(0,(s?.shots.length||rows.length)-1))
 const focus=s?.shots[index]
 const fromScript=assetTab===2&&handoff?.index===index?handoff.entry:undefined
 const name=workspaces.find(t=>t[0]===page)![1]
 function story(sceneId?:string,id?:string){
  if(sceneId&&id){
   sessionStorage.setItem('story-reader:'+project.id,JSON.stringify({level:'shot',sceneId,id}))
   setTarget({sceneId,id})
  }
  open(true);script(2);go('plan')
 }
 function next(){
  if(page==='plan'){show(0);go('script')}
  if(page==='script'||page==='canvas')go('assets')
  if(page==='assets')go('edit')
  if(page==='edit')go('final')
 }
 const tabs=['原片库','资产中心','场地库','角色与声音引用','音色库']
 const [label,description]=[
  ['导演方案与剧本','在方案原文上讨论创意、分析参考片和编排分镜。'],
  ['素材资产','直连本机原片，统一管理生成结果、场地、角色和声音参考。'],
  ['创作画布','画面、剪点与字幕共用工作台时间线。布局和生成提示词独立保存。'],
  ['AI 生成','为选中镜头生成画面或声音，结果同步到素材资产。'],
  ['剪辑与后期',''],
  ['最终交付','核对当前版本，保留审片记录与本次项目经验。']
 ][workspaces.findIndex(x=>x[0]===page)]
 function toVoice(entry:VoiceEntry){
  window.dispatchEvent(new CustomEvent('ds-assistant',{detail:-1}))
  setRef('');promptFor('')
  if(entry.batch&&s?.shots.length){
   setVoice(undefined);setTool(1);partTo(1);go('edit')
   return
  }
  const match=s?.shots.findIndex(t=>!!t.slateId&&entry.shots?.includes(t.slateId))??-1
  const selected=match>=0?match:index
  choose(selected)
  setVoice({index:selected,entry})
  library(2)
  go('assets')
 }
 return <StudioVoice.Provider value={toVoice}><section className={'ds-space ds-'+page} aria-label={name}>
  <div className="ds-page-head">
   <div><h1>{label}</h1>{description&&<p>{description}</p>}</div>
   <DeskFinder navigate={navigate}/>
   <StudioSlot id="a-project-meta"><span className="a-rev" title={'剧本修订 '+snapshot.revision+' · 时间线 '+(c.rev||'尚未建立')}>工作台 R{String(snapshot.revision).padStart(2,'0')}</span>
    <span className={'a-save-state'+(c.sync?.rev===c.rev&&c.sync?' synced':'')} title={c.sync?.path}>{c.busy?'正在处理':!s?'方案阶段':!c.sync?'仅本机预览':c.sync.rev===c.rev?'已同步':'有未同步修改'}</span>
   </StudioSlot>
   <StudioSlot id="a-project-tools"><div className="a-action-row">
    {page==='edit'&&<span className="a-facts">{s?.shots.length||0} 镜　·　{Number((s?.shots.reduce((n,v)=>n+v.duration,0)||0).toFixed(2))} 秒　·　30 fps</span>}
    <Director20 page={page} key={project.id} c={c} index={index} choose={choose} generate={(i,t,r)=>{setRef(r||'');promptFor(t);library(i);go('assets')}}/>
    {page==='plan'&&snapshot.allowed_actions.includes('edit_director_plan')&&<button onClick={editPlan}>编辑方案</button>}
    {page==='script'&&<button onClick={()=>show(0)}>＋ 关联原片</button>}
    {page==='final'&&experience&&<button onClick={experience}>项目经验</button>}
    {page==='edit'?<StudioSync c={c}/>:page!=='final'&&<button className="ds-primary" onClick={next}>{page==='plan'?'进入素材资产':page==='script'||page==='canvas'?'前往 AI 生成':'开始剪辑'}　→</button>}
   </div></StudioSlot>
  </div>
  {page==='edit'&&new URLSearchParams(location.search).get('entry')==='sync'&&<div className="ds-message" role="status">{s?'核对当前版本后，点击右上方「同步至剪映」。':'当前没有可同步的时间线，请先到「素材资产」关联原片并建立粗剪。'}</div>}
  {page==='canvas'&&(focus?<Board21 key={c.key+focus.slateId} c={c} v={focus} inline choose={choose} close={()=>go('edit')} make={(i,t,r)=>{setRef(r||'');promptFor(t);library(i);go('assets')}}/>:<div className="ds-card">关联原片并建立粗剪后，即可使用镜头画布。 <button onClick={()=>go('script')}>进入素材资产</button></div>)}
  {c.msg&&<StudioNote key={c.msg} text={c.msg}/>}
  {page==='plan'&&<Tabs labels={['导演方案','分镜剧本','场景与片段编辑']} active={scriptTab} choose={script}/>}
  <div hidden={page!=='plan'||scriptTab!==0} className="ds-plan-grid">
   <article className="ds-card ds-original">
    <div className="ds-kicker">方案原文　/　{project.aspect_ratio}　·　修订 {snapshot.revision}</div>
    <MarkdownText markdown={snapshot.director_plan_markdown}/>
   </article>
   <aside className="ds-card ds-advisor"><h2>Agent 导演</h2><p>选择参考片或写下要求。生成建议后，可以把确认的分镜追加到原文。</p>
     <Guide c={c} initial={0}/><Brand c={c}/>
     <div className="ds-stats"><div>场景<b>{scenes.length}</b></div><div>镜头<b>{rows.length}</b></div><div>本机素材<b>{combined(c).length}</b></div></div>
   </aside>
  </div>
  {page==='plan'&&scriptTab===1&&<Storyboard flat={flat} c={c} active={index} choose={choose} story={story} go={p=>{if(p==='plan')script(0);go(p)}} empty={()=>{show(0);go('script')}}/>}
  {page==='script'&&<>
   <Tabs labels={tabs} active={tab} choose={show}/>
   {tab===0&&<SourceGrid revision={snapshot.revision} hasShots={!!rows.length} c={c} index={index} choose={choose} back={()=>{script(1);go('plan')}}/>}
   {tab===1&&<div className="ds-card ds-library">{assetView(true)}</div>}
   {tab===2&&<article className="ds-card ds-reference">{locations}</article>}
   {tab===4&&<><VoiceLibrary c={c} index={index} jobs={jobs} open={()=>{setRef('');promptFor('');library(2);go('assets')}}/><Returns only="voice" c={c} index={index} jobs={jobs}/></>}
   {tab===3&&<article className="ds-card ds-reference"><h2>角色与声音引用</h2><p>统一同一人物的造型、声音与旁白身份。出场安排和动作仍在分镜中编辑。</p>{references}</article>}
  </>}
  {detail&&<div hidden={page!=='plan'||scriptTab!==2} className="ds-native">
    <NativeTarget target={target}/>{native}
  </div>}
  {page==='assets'&&<>
   <div className="ds-gen-grid">
    <div className="ds-card">
     <Tabs labels={['图片','视频','配音','音乐','音效','Remotion']} active={assetTab} choose={i=>{promptFor('');setRef('');library(i)}}/>
     <ShotSelect c={c} index={index} choose={choose}/>
     {assetTab===5?<MotionDesk initial={seed} key={project.id+seed} index={index} c={c} ratio={project.aspect_ratio}/>:<>
       {fromScript&&<p className="a-voice-handoff">
        已进入本机 Qwen 配音。{fromScript.text?'已带入剧本文字，请核对台词、角色与目标镜头。':'请选用已有音色或授权样声。'}未提交生成。
       </p>}
       <Maker projectAssets={snapshot.assets} initial={fromScript?.text??seed} initialRole={fromScript?.role}
        reference={refId} key={assetTab+seed+refId} c={c} index={index} jobs={jobs}
        kind={(['image','video','voice','music','sfx'] as const)[assetTab]}/>
     </>}
    </div>
    <div className="ds-card ds-ref-frame">
     {focus?<><img src={art(c,focus.assetId,focus.start+focus.duration/2)} alt="镜头参考"/><b>{focus.id}　{focus.visualBrief||focus.text}</b></>:<MarkdownText markdown={snapshot.director_plan_markdown}/>}
     <p>角色与场地参考在素材资产中维护。片段的首尾关键帧与候选在剧本中审核。</p>
     {assetTab===1&&<button onClick={()=>{const row=rows.find(r=>r.shot.id===focus?.slateId);const seg=row?.scene.segments.find(x=>x.shot_ids.includes(row.shot.id));if(row&&seg){sessionStorage.setItem('story-reader:'+project.id,JSON.stringify({level:'segment',sceneId:row.scene.id,id:seg.id}));setTarget({sceneId:row.scene.id,id:seg.id})}story()}}>打开片段与关键帧</button>}
    </div>
   </div>
   <section className="ds-card"><Returns c={c} index={index} jobs={jobs} assets={snapshot.assets.filter(a=>snapshot.generations.some(g=>g.output_asset_id===a.id))}/></section>
  </>}
  {page==='edit'&&s&&focus&&<Editor part={part} partTo={partTo} projectAssets={snapshot.assets} jobs={jobs} c={c} index={index} setIndex={choose} tool={editTool} setTool={tool} toMedia={()=>{show(0);go('script')}}/>}
  {page==='final'&&<div className="ds-final-grid">
    <div className="ds-card"><h2>交付检查</h2>
     {s&&<><div className="ds-stats"><div>时长<b>{stamp(s.shots.reduce((n,x)=>n+x.duration,0))}</b></div><div>镜头<b>{s.shots.length}</b></div><div>已锁定<b>{s.shots.filter(v=>v.locked).length}</b></div></div>
     <div className="ds-reel" aria-label="逐镜复核">{s.shots.map((x,i)=><button key={x.id} title={x.caption||x.visualBrief||x.text} onClick={()=>{choose(i);tool(5);go('edit')}}><img loading="lazy" src={art(c,x.assetId,x.start+x.duration/2)}/><span>{x.id} · {x.duration.toFixed(1)} s</span></button>)}</div>
     <p>{c.sync?.rev===c.rev?'已同步至剪映 · '+c.sync.title:c.delivery?'历史交付记录':'仅保存于工作台，请在剪辑与后期同步'}</p><button onClick={()=>go('edit')}>返回剪辑与后期</button>
     {c.delivery&&<p>{c.delivery.tracks} 轨　·　{c.rev}</p>}
     {(c.preview||s.nativeReview?.mode==='native')&&<a className="ds-download" href={'/dir/screen/'+c.key+(s.nativeReview?.mode==='native'?'':'-'+c.rev+'.mp4')} download={project.title+'.mp4'}>{s.nativeReview?.mode==='native'?'下载剪映核验版':'下载本机合成预览'}　↓</a>}
     <DecisionTools c={c} key={c.rev}/><SavedCut c={c}/><div className="cutbox"><Timeline c={c} tab={3}/></div>
     <button onClick={()=>{tool(5);go('edit')}}>查看审片批注与返修</button></>}
     <button onClick={()=>story()}>视频装配与审批 →</button>
    </div>
    <aside className="ds-card"><h2>剪映交付与复盘</h2><Guide c={c} initial={8}/>
    </aside>
  </div>}
  {!s&&page==='edit'&&<Standalone c={c} tool={editTool} setTool={tool} part={part} partTo={partTo} ratio={project.aspect_ratio} jobs={jobs} projectAssets={snapshot.assets} toMedia={()=>{show(0);go('script')}} openScript={()=>story()}/>}
  {!s&&page==='final'&&<div className="ds-card">
   <h2>当前项目还没有实拍时间线</h2><p>生成项目可通过场景与片段进行制作和装配。实拍项目在原片库关联素材后，可根据分镜建立本地时间线。</p>
   <button onClick={()=>{show(0);go('script')}}>前往原片库</button> <button onClick={()=>story()}>进入场景与片段编辑</button>
  </div>}
 </section></StudioVoice.Provider>
}

function NativeTarget({target}:{target?:{sceneId:string,id:string}}){
 useEffect(()=>{if(target)window.dispatchEvent(new CustomEvent('dir-story-target',{detail:target}))},[target])
 return null
}
function ShotSelect({c,index,choose}:{c:State,index:number,choose:(i:number)=>void}){
 if(!c.plan)return null
 return <select aria-label="选择镜头" value={index} onChange={e=>choose(Number(e.target.value))}>{c.plan.shots.map((v,i)=>
   <option key={v.id} value={i}>{v.id} · {(v.caption||v.visualBrief||v.text).slice(0,22)}</option>)}</select>
}

type BoardProps={c:State,flat:WorkspaceFlatProps,active:number,choose:(i:number)=>void,story:(scene?:string,id?:string)=>void,go:(page:Page)=>void,empty:()=>void}
function Storyboard({c,flat,active,choose,story,go,empty}:BoardProps){
 const {run,running,message}=useJob()
 const rows=(flat.snapshot.director_script?.scenes||[]).flatMap(scene=>scene.shots.map(shot=>({scene,shot})))
 async function board(id:string,remove=false){
  const path=remove?'':await pick()
  if(!path&&!remove)return '已取消'
  await post(remove?'boardClear':'linkMedia',{key:c.key,paths:path,shot:id})
  await c.refreshCatalog()
  return remove?'已移除分镜图关联，原图保留':'分镜图已关联，原文件位置不变'
 }
 return <div className="ds-card ds-board">
  <div className="ds-row"><h2>{flat.project.title}</h2><span>{rows.length} 镜　·　{combined(c).length} 份本机素材</span>
   {flat.snapshot.allowed_actions.includes('confirm_script')&&<button disabled={flat.busy} onClick={flat.onConfirmScript}>确认脚本</button>}
   {c.plan&&<button onClick={()=>c.send('read')}>同步脚本</button>}
  </div>
  {message&&<p role="status">{message}</p>}
  {!rows.length?<div className="ds-empty"><h2>当前只有导演方案</h2><p>在导演方案与剧本中整理分镜，或在原片库开始无脚本分析。</p><button onClick={()=>go('plan')}>编排分镜</button><button onClick={empty}>关联素材</button><button onClick={()=>story()}>查看脚本状态</button></div>:
  <div className="ds-scroll"><table><thead><tr>{['镜号','分镜图','场景与画面','字幕 / 台词','原片与入点','时长','操作'].map(t=><th key={t}>{t}</th>)}</tr></thead>
  <tbody>{rows.map(({scene,shot},i)=>{
   const v=c.plan?.shots.find(x=>x.slateId===shot.id)
   const cutIndex=v?c.plan!.shots.indexOf(v):i
   const file=c.plan?.assets.find(x=>x.id===v?.assetId)
   const graphic=c.catalog.boards[shot.id]
   const src=graphic?art(c,graphic):v?art(c,v.assetId,v.start+v.duration/2):undefined
   return <tr key={shot.id} aria-selected={active===cutIndex} onClick={()=>choose(cutIndex)}>
    <td><strong>{v?.id||String(i+1).padStart(2,'0')}</strong>{v?.locked&&<small>已锁定</small>}</td>
    <td><button className="ds-board-art" title="关联本机分镜图" disabled={running} onClick={()=>run('请选择图片…',()=>board(shot.id))}>{src?<img src={src}/>:<span>＋ 添加分镜图</span>}</button>
    <div className="ds-art-tools"><button onClick={()=>run('请选择图片…',()=>board(shot.id))}>{graphic?'更换图':'＋ 分镜图'}</button>{graphic&&<button onClick={()=>run('解除关联…',()=>board(shot.id,true))}>移除</button>}</div></td>
    <td><b>{scene.title}</b><p>{v?.visualBrief||v?.text||shot.action}</p></td>
    <td>{v?v.caption||"—":shot.action.replace(/^S\d+ · /,'')||'—'}</td>
    <td title={file?.path}>{file?.name||'未关联'}{v&&<small>入点 {stamp(v.start)}</small>}</td>
    <td>{v?v.duration.toFixed(2)+' s':'—'}</td>
    <td><button onClick={()=>story(scene.id,shot.id)}>编辑</button>{v&&<button onClick={()=>go('edit')}>精剪</button>}</td>
   </tr>
  })}</tbody></table></div>}
 </div>
}

function SourceGrid({revision,hasShots,c,index,choose,back}:{revision:number,hasShots:boolean,c:State,index:number,choose:(i:number)=>void,back:()=>void}){
 const [seconds,perShot]=useState('3')
 const [total,setTotal]=useState('60'),[rough,showCut]=useState('')
 const [paths,write]=useState(''),[filter,setFilter]=useState(0),[search,query]=useState('')
 const {run,running,message}=useJob()
 const all=combined(c),s=c.plan,shot=s?.shots[index]
 const list=all.filter(a=>(!filter||a.type===['','video','image','audio'][filter])&&[a.name,a.tags?.join(' '),s?.notes?.[a.id]].join(' ').toLowerCase().includes(search.toLowerCase()))
 const additions=c.catalog.items.filter(a=>!s?.assets.some(x=>x.id===a.id)&&!Object.values(c.catalog.boards).includes(a.id))
 return <section className="ds-card ds-sources">
  <div className="ds-row"><textarea aria-label="原片路径" value={paths} rows={2} placeholder="粘贴视频、图片、音频或文件夹路径，每行一个。文件保留在原位置。" onChange={e=>write(e.target.value)}/>
   <button disabled={running} onClick={()=>run('等待选择文件…',async()=>{const p=await pick();if(p)write([paths,p].filter(Boolean).join('\n'));return ''})}>＋ 选文件</button>
   <button disabled={running} onClick={()=>run('等待选择文件夹…',async()=>{const {path}=await post<{path:string}>('pick',{folder:true});if(path)write([paths,path].filter(Boolean).join('\n'));return ''})}>选文件夹</button>
   <button className="ds-primary" disabled={running||!paths.trim()} onClick={()=>run('本机读取媒体、分析时长和画面…',async()=>{
    const d=await post<Catalog>('linkMedia',{key:c.key,paths})
    await c.refreshCatalog();write('');return '已识别 '+d.found+' 个媒体文件，跳过 '+d.skipped+' 个。原文件保持不变。'+(d.warning||'')
   })}>分析并入库</button>
  </div>
  <div className="ds-row"><Tabs labels={['全部 '+all.length,'视频','图片','音频']} active={filter} choose={setFilter}/>
   <input placeholder="搜索文件名或画面内容" value={search} onChange={e=>query(e.target.value)}/>
   <ShotSelect c={c} index={index} choose={choose}/>
   {s&&additions.length>0&&<button disabled={c.busy} onClick={()=>c.send('importLinks',{ids:additions.map(a=>a.id)})}>加入选片范围 · {additions.length}</button>}
   {s&&<button disabled={c.busy} onClick={()=>c.send('plan')}>重选未锁镜头</button>}
   {!s&&hasShots&&all.some(a=>a.type==='video')&&<><label>每镜秒数 <input style={{width:74}} type="number" min={1} max={30} step={.1} value={seconds} onChange={e=>perShot(e.target.value)}/></label>
    <button className="ds-primary" disabled={running||c.busy} onClick={()=>run('按分镜检索素材，检查重复区间…',async()=>{
      const r=await post<{count:number}>('buildCut',{key:c.key,revision,seconds});c.send('read');return '已建立 '+r.count+' 镜，画面描述不会自动写成字幕'
    })}>按分镜建立实拍时间线</button></>}
   {!s&&!hasShots&&all.some(a=>a.type==='video')&&<>
    <label>目标秒数 <input style={{width:78}} type="number" min={1} max={600} value={total} onChange={e=>setTotal(e.target.value)}/></label>
    <button className="ds-primary" disabled={running||c.busy||+total<1||+total>600} onClick={()=>run('从导演方案提取分场画面，正在选片…',async()=>{
     const r=await post<{project:string,shots:number}>('planCut',{key:c.key,revision,seconds:+total})
     showCut(r.project);return '已生成 '+r.shots+' 镜，原方案保留在原项目。'
    })}>按方案拆镜并新建粗剪</button>
    {rough&&<a href={'/?project='+rough+'&workspace=edit'}>打开粗剪与预览 →</a>}
   </>}
   <button onClick={back}>回到分镜表</button></div>
  {message&&<p role="status">{message}</p>}
  <div className="ds-media-grid">{list.map(a=>{
   const uses=[...(s?.layers?.filter(l=>l.assetId===a.id).map(l=>l.track)||[]),...(s?.shots.filter(v=>v.assetId===a.id).map(x=>x.id)||[]),s?.overlay?.assetId===a.id?'V2':'',s?.voiceId===a.id?'A1':'',s?.sfx?.assetId===a.id?'A2':'',s?.musicId===a.id?'A3':''].filter(Boolean)
   return <article key={a.id} title={a.path}>
    {a.type==='audio'?<audio src={'/dir/listen/'+c.key+'/'+a.id} controls preload="none"/>:<img alt={a.name} loading="lazy" src={art(c,a.id,Math.min(.5,a.duration/2))}/>}
    <b>{a.name}</b><small>{a.type==='image'?'图片':a.duration.toFixed(2)+' 秒'}　{uses.length?'已用 '+uses.join(' · '):'未上轨'}</small>
    {(a.tags||s?.notes?.[a.id])&&<small>{s?.notes?.[a.id]||a.tags?.join(" · ")}</small>}
    {shot&&<button disabled={c.busy||shot.locked} onClick={()=>c.send('insert',{uid:a.id,id:shot.id})}>插入时间轴</button>}
    {shot&&a.type!=='audio'&&<button disabled={c.busy||shot.locked} onClick={()=>c.send('register',{path:a.path,id:shot.id})}>＋ 加到 {shot.id} 候选</button>}
   </article>
  })}</div>
  {!list.length&&<p className="ds-empty">还没有匹配的原片。可以粘贴多个路径后一起分析。</p>}
 </section>
}

function Playhead({time,total,seek}:{time:number,total:number,seek:(t:number)=>void}){
 const [input,edit]=useState<string|null>(null)
 return <input aria-label="播放头时码" className="ds-time-input" value={input??tc(Math.round(time*30))}
  title="输入 时:分:秒:帧 或总帧数，回车定位" onFocus={e=>e.target.select()} onBlur={()=>edit(null)} onChange={e=>{e.target.setCustomValidity('');edit(e.target.value)}}
  onKeyDown={e=>{
   if(e.key==='Escape'){edit(null);e.currentTarget.blur()}
   if(e.key!=='Enter'||input==null)return
   const text=input.trim(), parts=text.split(':').map(Number)
   const frame=/^\d+$/.test(text)?Number(text):/^\d{1,3}:[0-5]\d:[0-5]\d:[0-2]\d$/.test(text)?
      ((parts[0]*60+parts[1])*60+parts[2])*30+parts[3]:-1
   if(frame<0||frame>=Math.round(total*30)){
    e.currentTarget.setCustomValidity('请输入片内时码或总帧数，帧位为 00 至 29')
    e.currentTarget.reportValidity()
    return
   }
   seek(frame/30);e.currentTarget.blur()
  }}/>
}
export const editTools=['视频粗剪','旁白制作','视觉包装','音乐音效','字幕花字','审片返修','剪映联动']
export const editGroups=[
 ['单镜精剪','候选审核','补充素材','音画铺排','分镜设计','AI 选片','镜头效果','多轨参数','动作与卡点','口播精剪'],
 ['参考配音','台词与选句','角色与读音','本地旁白','试听与采用'],
 ['包装动效','可编辑动效','商业片与模板','品牌视觉记忆','镜头效果','生成图片','生成视频','回传候选','方向转场'],
 ['本地音频库','自动选配','动画音效落点','配乐编排','生成音乐音效','混音'],
 ['识别与花字','动态花字','分镜文案','字幕位置'],
 ['批注返修','任务与重试','审片记录','版本与精修'],
 ['保存回读','窗口定位']
]
const groups=editGroups,tools=editTools
function Standalone({c,tool,setTool,part,partTo,ratio,jobs,projectAssets,toMedia,openScript}:Omit<EditorProps,'index'|'setIndex'>&{ratio:string,openScript:()=>void}){
 const section=groups[tool][part]||groups[tool][0]
 const props={c,jobs,index:0,projectAssets}
 const generate:Record<string,'image'|'video'|'voice'>={'生成图片':'image','生成视频':'video','参考配音':'voice','本地旁白':'voice'}
 const draft:Record<string,string>={'可编辑动效':'动效','动态花字':'花字','商业片与模板':'商业片'}
 const guides:Record<string,number>={'包装动效':5,'识别与花字':7,'自动选配':6}
 const independent=section in generate||section in draft||section in guides||['品牌视觉记忆','角色与读音','本地音频库','生成音乐音效','回传候选','试听与采用'].includes(section)
 return <div className="ds-editor ds-standalone">
  <EditRail {...{groups,tools,tool,part,setTool,partTo,toMedia}}/>
  <section className="ds-card ds-free-inspect">
   <div className="ds-row"><h2>{section}</h2><small>独立制作 · 暂无时间线</small></div>
   <div key={section}>
    {section in generate&&<Maker {...props} kind={generate[section]}/>}
    {section in draft&&<ArtDesk c={c} index={0} ratio={ratio} group={draft[section]}/>}
    {section in guides&&<Guide c={c} initial={guides[section]} ratio={ratio}/>}
    {section==='角色与读音'&&<VoiceLibrary {...props} open={()=>setTool(1)}/>}
    {section==='品牌视觉记忆'&&<Brand c={c}/>}
    {section==='本地音频库'&&<CueDesk c={c} index={0} time={0} seek={()=>{}}/>}
    {section==='生成音乐音效'&&<AudioGenerator {...props}/>}
    {(['回传候选','试听与采用'].includes(section)||section in generate)&&<Returns {...props} only={tool===1?'voice':undefined}/>}
    {!independent&&<>
     <h3>{section}需要工作台时间线</h3>
     <p>先关联原片建立实拍粗剪，或进入场景与片段编辑。旁白、花字、品牌和商业片可先独立制作，生成的候选会留在素材资产。</p>
     <div className="ds-flex"><button onClick={toMedia}>前往原片库</button><button onClick={openScript}>进入场景与片段编辑</button></div>
     <div className="ds-flex"><button onClick={()=>setTool(1)}>制作旁白</button><button onClick={()=>setTool(2)}>制作包装</button><button onClick={()=>{setTool(2);partTo(2)}}>制作商业片</button><button onClick={()=>{setTool(4);partTo(1)}}>制作花字</button></div>
    </>}
   </div>
  </section>
 </div>
}
type EditorProps={part:number,partTo:(n:number)=>void,projectAssets:WorkspaceFlatProps['snapshot']['assets'],jobs:ReturnType<typeof useReturns>,c:State,index:number,setIndex:(i:number)=>void,tool:number,setTool:(i:number)=>void,toMedia:()=>void}
function Editor({part,partTo,jobs,projectAssets,c,index,setIndex,tool,setTool,toMedia}:EditorProps){
 const section=groups[tool][part]||groups[tool][0]
 const player=useRef<HTMLVideoElement>(null)
 const s=c.plan!,v=s.shots[index],native=s.nativeReview?.mode==='native'
 const [ready,readyFor]=useState(''),[rate,speed]=useState(1),[peaks,draw]=useState<number[]>([])
 const [auto,automatic]=useState(()=>localStorage.getItem('ds-auto-preview')!=='off')
 const [building,build]=useState(''), [problem,warn]=useState(''), [copyMsg,copied]=useState('')
 const hasVideo=native||!!c.preview||ready===c.rev
 const clip='/dir/screen/'+c.key+(native?'':'-'+c.rev+'.mp4')
 const starts:number[]=[]
 let total=0
 for(const shot of s.shots){starts.push(total);total+=shot.duration}
 const frameKey='ds-frame:'+c.key
 const [time,now]=useState(()=>{
  try{
   const saved=JSON.parse(sessionStorage.getItem(frameKey)||'null')
   const t=saved?.frame/30
   if(saved?.rev===c.rev&&saved?.id===v.id&&Number.isInteger(saved.frame)&&t>=starts[index]-.001&&t<starts[index]+v.duration-.001)return t
  }catch{/* invalid temporary cursor */}
  return starts[index]
 })
 const [playing,play]=useState(false),[muted,mute]=useState(false),[inspect,showSource]=useState(false)
 const [volume,setVolume]=useState(()=>Math.min(1,Math.max(0,Number(localStorage.getItem('ds-viewer-volume')??1)))||1)
 const viewer=useRef<HTMLDivElement>(null)
 const [full,expand]=useState(false)
 const prior=useRef(clip)
 async function fullScreen(){
  if(document.fullscreenElement){await document.exitFullscreen();return}
  if(full){expand(false);return}
  try{if(viewer.current?.requestFullscreen){await viewer.current.requestFullscreen();return}}catch{/* inline fallback */}
  expand(true)
 }
 useEffect(()=>{
  const key=(e:KeyboardEvent)=>{if(e.key==='Escape')expand(false)}
  document.addEventListener('keydown',key)
  return ()=>document.removeEventListener('keydown',key)
 },[])

 const [error,fail]=useState(false)
 function sync(t:number){
  const i=starts.filter(x=>x<=t+.0001).length-1
  if(i>=0&&i!==index)setIndex(i)
  now(t)
 }
 function seek(t:number){
  const pos=Math.max(0,Math.min(total-1/30,Math.round(t*30)/30))
  if(player.current){player.current.pause();player.current.currentTime=pos}
  sync(pos)
 }
 const current=useRef(c.rev)
 current.current=c.rev
 const source=s.assets.find(a=>a.id===v.assetId)
 const playingLayers=(s.layers||[]).filter(x=>time>=x.start&&time<x.start+x.duration)
 const tracker=useRef(time)
 tracker.current=time
 async function prepare(){
  if(building)return
  build(c.rev);warn('')
  try{
   await post('previewMovie',{key:c.key,rev:c.rev})
   if(c.rev===current.current){fail(false);readyFor(c.rev);window.dispatchEvent(new CustomEvent('ds-preview',{detail:c.rev}))}
  }catch(e){if(c.rev===current.current)warn(String(e))}
  finally{build('')}
 }
 useEffect(()=>{
  warn('');draw([]);copied('')
  if(hasVideo&&!native){
   let active=true
   post<{peaks:number[]}>('waveform',{key:c.key,rev:c.rev}).then(r=>{if(active)draw(r.peaks)}).catch(()=>{})
   return ()=>{active=false}
  }
 },[clip,hasVideo])
 useEffect(()=>{
  if(!auto||hasVideo||building||problem||total>120)return
  const task=setTimeout(()=>void prepare(),1100)
  return ()=>clearTimeout(task)
 },[auto,c.rev,building,hasVideo,problem])
 const until=useRef<number>(0)
 async function listen(first:number,last:number){
  const el=player.current
  if(!el)throw Error('请先生成本机预览')
  seek(Math.max(0,first/30-.35))
  until.current=last/30+.35
  await el.play()
 }
 const latest=useRef(sync)
 latest.current=sync
 useEffect(()=>{
  let frame=0
  const update=()=>{
   const el=player.current
   if(el&&!el.paused){latest.current(el.currentTime);if(until.current&&el.currentTime>=until.current){el.pause();until.current=0}}
   frame=requestAnimationFrame(update)
  }
  frame=requestAnimationFrame(update)
  return ()=>cancelAnimationFrame(frame)
 },[])
 function toggle(){
  until.current=0
  const el=player.current
  if(!el){void prepare();return}
  if(el.paused)void el.play().catch(()=>warn('浏览器无法播放此预览'));else el.pause()
 }
 useEffect(()=>{
  function keyboard(e:KeyboardEvent){
   if(e.ctrlKey||e.metaKey||e.altKey||(e.target as Element)?.closest('input,select,textarea,button,video,[contenteditable=true],dialog'))return
   if(!['Space','ArrowLeft','ArrowRight'].includes(e.code))return
   e.preventDefault()
   if(e.code==='Space')toggle()
   else seek(tracker.current+(e.code==='ArrowLeft'?-1:1)/30)
  }
  window.addEventListener('keydown',keyboard)
  return ()=>window.removeEventListener('keydown',keyboard)
 })
 const inspector=useRef<HTMLElement>(null)
 useEffect(()=>{
  const body=inspector.current?.querySelector('.a-params')
  if(body)body.scrollTop=0
 },[tool,part])
 function jump(i:number){seek(starts[i]||0)}
 useEffect(()=>{
  const follow=(event:Event)=>jump((event as CustomEvent<number>).detail)
  window.addEventListener('ds-director-jump',follow)
  return ()=>window.removeEventListener('ds-director-jump',follow)
 })
 useEffect(()=>{
  if(prior.current===clip)return
  prior.current=clip
  fail(false);play(false)
  const from=starts[index],end=from+v.duration
  const at=tracker.current
  now(at>=from-.001&&at<end-.001?at:from)
 },[clip])
 useEffect(()=>{
  const remember=()=>sessionStorage.setItem(frameKey, JSON.stringify({
   id:v.id,rev:c.rev,frame:Math.max(0,Math.min(Math.round(tracker.current*30),Math.round(total*30)-1))
  }))
  const playerEl=player.current
  window.addEventListener('pagehide',remember)
  playerEl?.addEventListener('pause',remember)
  return ()=>{
   window.removeEventListener('pagehide',remember)
   playerEl?.removeEventListener('pause',remember)
   remember()
  }
 },[frameKey,v.id,c.rev,clip,hasVideo])

 const noPreview=!hasVideo||error
 const here={c,index,time,seek}
 const shotKey=c.rev+v.id
 const guided:Record<string,number>={'AI 选片':2,'本地旁白':1,'包装动效':5,'自动选配':6,'识别与花字':7,'审片记录':4}

 return <div className="ds-editor">
  <EditRail {...{groups,tools,tool,part,setTool,partTo,toMedia}} hasCut synced={c.sync?.rev===c.rev}/>
  <div className={'ds-viewer'+(full?' a-full':'')} ref={viewer} aria-label="工程预览">
   <div className="ds-view-label">
    <b>工程预览</b>
    <span className="a-screen-shot" title={(v.caption||v.text)+' · '+tc(Math.round(starts[index]*30))+' – '+tc(Math.round((starts[index]+v.duration)*30))}>{v.id}　{v.caption||v.text}</span>
    <span className="a-origin">{native?'剪映导出':noPreview?'镜头静帧':'本机合成'}{s.canvasSize?' · '+s.canvasSize.join(' × '):''}</span>
    <label title="两分钟以内自动合成，长片按需生成"><input type="checkbox" checked={auto} onChange={e=>{automatic(e.target.checked);localStorage.setItem('ds-auto-preview',e.target.checked?'on':'off')}}/> 自动预览</label>
    <button type="button" className="a-monitor-key" aria-label="查看原片信息" aria-expanded={inspect} onClick={()=>showSource(!inspect)} title="原片、时码与轨道信息"><Glyph name="info"/></button>
   </div>
   <div className="ds-monitor">
   {noPreview?<><img alt="所选镜头" src={art(c,v.assetId,v.start+time-starts[index])}/>
     <button className="ds-primary" disabled={!!building||c.busy} onClick={()=>void prepare()}>{building?'正在合成工作台预览…':error?'重新生成预览':'▶　生成本版预览'}</button></>:
    <video key={clip} ref={player} muted={muted} playsInline preload="metadata" poster={art(c,v.assetId,v.start)}
      aria-label="工程视频" onClick={toggle} onDoubleClick={()=>void fullScreen()}
      onPlay={()=>play(true)} onPause={()=>play(false)} onEnded={()=>play(false)}
      onLoadedMetadata={e=>{e.currentTarget.currentTime=tracker.current;e.currentTarget.playbackRate=rate;e.currentTarget.volume=volume}} onTimeUpdate={e=>sync(e.currentTarget.currentTime)}>
      <source src={clip} type='video/mp4; codecs="avc1.4D4028, mp4a.40.2"'/>
      <source src={clip.replace(/\.mp4$/,'')+'.webm'} type="video/webm" onError={()=>fail(true)}/>
    </video>}
   </div>
   {problem&&<p role="status">{problem}</p>}
   {inspect&&<div className="ds-shot-info"><span title={source?.path}>{source?.name}　源 {tc(Math.round(v.start*30))} – {tc(Math.round((v.start+v.duration)*30))}　{playingLayers.map(x=>x.track).join(' · ')}</span>
   <button onClick={async()=>{const str=[v.id,tc(Math.round(time*30)),v.caption||v.text].join(' · ');try{await navigator.clipboard.writeText(str);copied('已复制')}catch{copied(str)}}}>{copyMsg||'复制镜号与时码'}</button>
   <span title={v.caption||v.text}>{v.caption||v.text}</span></div>}
   <div className="ds-transport">
    <Playhead time={time} seek={seek} total={total}/>
    <div className="a-playback">
     <button type="button" aria-label="上一镜" title="上一镜" disabled={!index} onClick={()=>jump(index-1)}><Glyph name="prev"/></button>
     <button className="a-one-frame" type="button" aria-label="前一帧" title="前一帧 · ←" onClick={()=>seek(time-1/30)}>−1</button>
     <button type="button" className="a-play" aria-label={playing?'暂停':'播放'} title="播放 / 暂停 · 空格" onClick={toggle} disabled={!!building}><Glyph name={playing?'pause':'play'} size={17}/></button>
     <button className="a-one-frame" type="button" aria-label="后一帧" title="后一帧 · →" onClick={()=>seek(time+1/30)}>+1</button>
     <button type="button" aria-label="下一镜" title="下一镜" disabled={index===s.shots.length-1} onClick={()=>jump(index+1)}><Glyph name="next"/></button>
    </div>
    <div className="a-play-options">
     <code>{stamp(total)}</code>
     <select aria-label="预览倍速" value={rate} onChange={e=>{speed(+e.target.value);if(player.current)player.current.playbackRate=+e.target.value}}>{[.5,.75,1,1.25,1.5,2].map(n=><option key={n} value={n}>{n}×</option>)}</select>
     <div className="a-vol"><button aria-label={muted?'开启预览声音':'预览静音'} title={muted?'开启预览声音':'预览静音'} disabled={noPreview} onClick={()=>mute(!muted)}><Glyph name={muted?'mute':'volume'}/></button>
      <input type="range" aria-label="预览音量" min={0} max={1} step={0.05} disabled={noPreview}
       value={muted?0:volume} onChange={e=>{
        const n=Number(e.target.value)
        mute(!n)
        if(!n)return
        if(player.current)player.current.volume=n
        localStorage.setItem('ds-viewer-volume',String(n))
        setVolume(n)
       }}/></div>
     <button aria-label="切换全屏" title="切换全屏" onClick={()=>void fullScreen()}><Glyph name="expand"/></button>
    </div>
   </div>
   <input className="a-scrub" style={{'--played':(100*time/total)+'%'} as React.CSSProperties} type="range" min={0} max={Math.max(0,Math.round(total*30)-1)} step={1} aria-label="预览进度" value={Math.round(time*30)} onChange={e=>seek(+e.target.value/30)}/>
  </div>
  <aside ref={inspector} className="ds-card ds-inspect">
    <div className="ds-row a-tool-head"><h2>{section}</h2><ShotSelect c={c} index={index} choose={jump}/></div>
    <div className="a-params" key={section}>
    {['可编辑动效','商业片与模板','动态花字'].includes(section)&&<ArtDesk key={section} c={c} index={index} frame={Math.round(time*30)} group={section==='动态花字'?'花字':section==='商业片与模板'?'商业片':'动效'}/>}
    {section==='品牌视觉记忆'&&<Brand c={c}/>}
    {['补充素材','配乐编排','动画音效落点'].includes(section)&&<Supplement key={section} c={c} frame={Math.round(time*30)} foley={section==='动画音效落点'} music={section==='配乐编排'}/>}
    {['口播精剪','动作与卡点','方向转场'].includes(section)&&<PrecisionTools key={section+c.rev+(section==='方向转场'?index:'')} c={c} index={index} section={section} listen={listen}/>}
    {section==='单镜精剪'&&<CutStation key={shotKey} {...here}/>}
    {section==='音画铺排'&&<><Composition key={shotKey} {...here}/><DialogueAlign key={shotKey+c.rev} c={c} index={index}/></>}
    {section==='镜头效果'&&<Effects key={shotKey} {...here}/>}
    {['分镜设计','角色与读音','分镜文案'].includes(section)&&<ScriptCard key={shotKey} {...here}/>}
    {section==='台词与选句'&&<LineDesk {...here} jobs={jobs}/>}
    {section==='本地音频库'&&<CueDesk {...here}/>}
    {['生成图片','生成视频'].includes(section)&&<Maker key={section} kind={section==='生成图片'?'image':'video'} projectAssets={projectAssets} c={c} index={index} jobs={jobs}/>}
    {section==='回传候选'&&<Returns c={c} index={index} jobs={jobs}/>}
    {section==='试听与采用'&&<><CueDesk {...here}/><Returns playhead={Math.round(time*30)} only="voice" c={c} index={index} jobs={jobs}/></>}
    {section==='参考配音'&&<><Maker playhead={Math.round(time*30)} projectAssets={projectAssets} kind="voice" c={c} index={index} jobs={jobs}/><Returns playhead={Math.round(time*30)} only="voice" c={c} index={index} jobs={jobs}/></>}
    {section==='自动选配'&&<button disabled={c.busy} onClick={()=>window.dispatchEvent(new CustomEvent('ds-audio-cue',{detail:Math.round(time*30)/30}))}>音效落点取播放头 · {stamp(time)}</button>}
    {section==='生成音乐音效'&&<AudioGenerator c={c} index={index} jobs={jobs}/>}
    {section==='候选审核'&&<LocalShot key={v.slateId} id={v.slateId} embed/>}
    {section==='批注返修'&&<div className="cutbox"><ReviewDesk project={c.key} rev={c.rev} shots={s.shots} focus={v.slateId} select={id=>jump(s.shots.findIndex(x=>x.slateId===id))} video={()=>player.current} hasVideo={!noPreview}/></div>}
    {section in guided&&<Guide key={section} c={c} initial={guided[section]} fixed={index} frame={Math.round(time*30)}/>}
    {['音画铺排','版本与精修'].includes(section)&&<DecisionTools key={c.rev} c={c}/>}
    {section==='任务与重试'&&<Timeline tab={4} c={c}/>}
    {section==='保存回读'&&<><p>工作台自动保存剪辑。仅点击上方同步时才写入剪映。</p><SavedCut c={c}/></>}
    {section==='窗口定位'&&<><details open><summary>可选窗口联动</summary><p>剪映窗口需打开当前草稿、最大化并适配完整时间线。按 4K 布局校准。</p>
     <button disabled={c.busy} onClick={()=>{if(confirm("确认已在剪映打开当前草稿并适配完整时间线？"))c.send("bind")}}>绑定窗口</button>
     <button disabled={c.busy} onClick={()=>c.send("back")}>读取播放头</button>
     <button disabled={c.busy} onClick={()=>c.send("seek",{i:index})}>定位所选镜头</button>
     {s.nativeReview&&<details><summary>剪映核验记录 · {s.nativeReview.frames} 帧</summary><p>首字幕 +{s.nativeReview.delay} 帧 · F{s.nativeReview.first} 换镜</p>{Object.entries(s.nativeReview.visible||{}).map(([n,r])=><p key={n}>{n}　{r.map(x=>x.join('–')).join(' / ')}</p>)}</details>}</details></>}
    {['多轨参数','混音','字幕位置'].includes(section)&&<div className="cutbox ds-mix" key={c.rev}><h3>轨道参数</h3><Timeline tab={0} c={c}/></div>}
    </div>
  </aside>
  <Lanes peaks={peaks} c={c} time={time} index={index} starts={starts} total={total} seek={seek} setIndex={setIndex}/>
 </div>
}
function AudioGenerator({c,index,jobs}:Pick<EditorProps,'c'|'index'|'jobs'>){
 const [k,set]=useState(0)
 const kind=k===0?'music':'sfx'
 return <details open><summary>生成音乐或音效</summary><Tabs labels={['音乐','音效']} active={k} choose={set}/><Maker key={kind} kind={kind} c={c} index={index} jobs={jobs}/><Returns only={kind} c={c} index={index} jobs={jobs}/></details>
}

function StudioNote({text}:{text:string}){
 const [visible,show]=useState(true)
 useEffect(()=>{
  if(text!=='工作台已保存')return
  const task=setTimeout(()=>show(false),2600)
  return ()=>clearTimeout(task)
 },[text])
 return visible?<div className="ds-message" role="status"><span>{text}</span><button type="button" aria-label="关闭消息" onClick={()=>show(false)}><Glyph name="close" size={14}/></button></div>:null
}
