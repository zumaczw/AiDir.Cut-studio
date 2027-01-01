import {useState} from 'react'
import type {State} from './director_workspace/LocalCut'
import {post} from './Direction'
import {tc} from './Lanes'

type Excerpt={uid:string,name:string,start:number,end:number,id:string}
type Version={title:string,rev:string,id:string,created:number,frames:number,size:number[],style?:string}
type Decision={manual:boolean,paused:boolean,clips:Excerpt[],token:string,editions:Version[]}
type Choice={id:string,assetId:string,start:number,reason:string}
type Source={uid:string,get:()=>[number,number],select:(id:string,t:number)=>void}
export function DecisionTools({c,clip}:{c:State,clip?:Source}){
 const [title,name]=useState(''),[d,set]=useState<Decision>(),[msg,notify]=useState(''),[busy,wait]=useState(false)
 const [index,choose]=useState(0),[preview,review]=useState<{index:number,rev:string,shots:Choice[]}>()
 const [style,mode]=useState("精选片段"),[size,dimensions]=useState("9:16"),[note,brief]=useState("")
 const [seconds,duration]=useState(""),[start,offset]=useState("")
 const total=c.plan?.shots.reduce((n,v)=>n+Math.round(v.duration*30),0)||0
 const full=style==="多语言改编",agent=full||!["精选片段","更改画幅比例"].includes(style)
 const frames=seconds&&!full?Math.round(Number(seconds)*30):total
 const first=start&&!agent?Math.round(Number(start)*30):0
 const valid=Number.isFinite(frames)&&frames>0&&first>=0&&frames+first<=total&&(!full||!!note.trim())
 const run=async(action:string,extra:object={})=>{
  if(busy)return
  wait(true);notify('')
  try{
   const arg={key:c.key,rev:c.rev,token:d?.token,action,...extra}
   if(action==='variant'){
    if(!valid)throw Error('请核对片长、起点和目标语言')
    if(agent&&!confirm(full?'仅把已编辑台词和字幕发给当前 Agent 翻译？可能产生用量，新版本将留空 A1 供重新配音，当前剪辑保持不变。':'仅把剪点、分镜文本与版本要求发给当前 Agent 选择区间与景别？可能产生用量。当前剪辑保持不变。'))return
    const result=await post<Decision>('variant',{...arg,style,size,note,title,start:first,frames,agent,confirmed:true})
    set(result);name('');notify('已生成「'+result.editions[0]?.title+'」。当前剪辑保持不变，可在下方载入审看。')
    return
   }
   if(action==='suggest'){
    const reply=await post<{shots:Choice[]}>('decisions',{...arg,index})
    review({...reply,rev:c.rev,index});choose(index+1)
    return
   }
   if(action==='clip'&&clip){
    const [start,end]=clip.get()
    Object.assign(arg,{start,end,uid:clip.uid})
   }
   const v=await post<Decision>('decisions',arg)
   set(v)
   if(action==='save')name('')
   if(action==='manual')review(undefined)
   if(action==='clip')notify('已保存原片选区。只记录路径关系与入出帧。')
  }catch(e){notify(String(e))}finally{wait(false)}
 }
 return <details className="ds-extra" onToggle={e=>{if(e.currentTarget.open)void run('read')}}>
  <summary>{clip?'无损截取 · 原片选区':'剪辑版本与人工精修'}</summary>
  {msg&&<output>{msg}</output>}
  {d&&<fieldset className="ds-tools" disabled={busy||c.busy}>
  {clip?<>
    <small>保存当前源入点和出点。选回时先填入编辑框，确认后才修改镜头。</small>
    <button onClick={()=>run('clip')}>保存原片选区</button>
    {d.clips.map(x=><div className="ds-flex" key={x.id}>
     <button onClick={()=>{
      const a=[...c.catalog.items,...c.plan?.assets||[]].find(i=>i.id===x.uid)
      if(!a){notify('选区对应的原片不在素材库。');return}
      clip.select(x.uid,x.start/30)
      notify('已填入源入点，按当前镜长计算出点，请核对后应用。')
     }}>{x.name} · {tc(x.start)}–{tc(x.end)}</button>
     <button onClick={()=>run('removeClip',{id:x.id})}>移除标记</button>
    </div>)}
  </>:<>
   <label>命名版本<input maxLength={64} placeholder="如 展会快剪 · 第一次审片" value={title} onChange={e=>name(e.target.value)}/></label>
   <div className="ds-flex">
    <button disabled={!title.trim()} onClick={()=>run('save',{title})}>保存当前版本</button>
    <button disabled={d.manual} onClick={()=>run('suggest')}>{preview?'换一组候选':'预览其他剪辑版本'}</button>
   </div>
   {preview&&preview.rev===c.rev&&<>
    <small>仅更换以下未锁定镜头的源画面。保留时长、字幕与声音。</small>
    {preview.shots.map(v=><div className="ds-flex" key={v.id}>
     <img loading="lazy" width={96} alt={v.id} src={'/dir/frame/'+c.key+'/'+v.assetId+'/'+Math.round(v.start*30)}/>
     <span>{v.id} · {c.plan?.assets.find(x=>x.id===v.assetId)?.name} · {tc(Math.round(v.start*30))}</span>
    </div>)}
    <button onClick={()=>{if(confirm('保存旧版本并按预览修改当前工作台主画面？不写剪映。'))c.send('alternate',{index:preview.index,shots:preview.shots,confirmed:true})}}>按预览采用到 V1</button>
   </>}
   <div className="ds-tools">
    <b>生成其他剪辑版本</b>
    <label>剪辑风格<select value={style} onChange={e=>mode(e.target.value)}>{['精选片段','更改画幅比例','多语言改编','节奏快剪','纪实叙事','产品展示','自定义风格'].map(v=><option key={v}>{v}</option>)}</select></label>
    {style==='更改画幅比例'&&<label>画幅或偶数分辨率<input value={size} list="ds-aspects" onChange={e=>dimensions(e.target.value)}/><datalist id="ds-aspects">{['16:9','9:16','1:1','4:3','3:4','2:1','4:5'].map(x=><option key={x}>{x}</option>)}</datalist></label>}
    {!full&&<div className="ds-flex">
     {!agent&&<label>起点（秒）<input type="number" step="any" min={0} value={start} placeholder="0" onChange={e=>offset(e.target.value)}/></label>}
     <label>目标时长（秒）<input type="number" step="any" min={1/30} max={total/30} placeholder={String(+(total/30).toFixed(3))} value={seconds} onChange={e=>duration(e.target.value)}/></label>
    </div>}
    <label>{full?'版本要求 · 目标语言':agent?'版本要求':'版本备注'}<textarea rows={2} maxLength={1200} value={note} placeholder={full?'如 英语，保留品牌名称':agent?'如 保留完整采访与人物反应':'选填，随剪辑版本保存'} onChange={e=>brief(e.target.value)}/></label>
    <small>{full?'保留原时长，仅新版本移除 A1 和已采用的配音。请按新译文复核配音和字幕。':agent?'Agent 根据文字选取连续片段，调整镜头景别。':'本机保留片内各轨与字幕，截取配乐后需重新核对淡入淡出。'} 生成后手动载入，原剪辑和剧本保留。</small>
    {!valid&&<small>{full?'请填写目标语言。':'起点加时长须在 '+tc(total)+' 以内。'}</small>}
    <button disabled={d.manual||!valid||d.paused&&agent} onClick={()=>void run('variant')}>{agent?'请 Agent 生成新版本':'本机生成新版本'}</button>
   </div>
   {d.editions.map(v=><div key={v.id} className="ds-flex">
    <span>{v.title} · {new Date(v.created*1000).toLocaleString()}<small>{v.style}　{v.size?.join('×')}　{tc(v.frames)}</small></span>
    <button disabled={v.rev===c.rev} onClick={()=>{if(confirm('保留当前版，载入「'+v.title+'」到工作台？如涉及锁定镜头，将停止。'))c.send('edition',{id:v.id,version:v.rev,confirmed:true})}}>{v.rev===c.rev?'当前版':'载入'}</button>
   </div>)}
   <button onClick={()=>run('read')}>重读版本与状态</button>
   <hr/>
   <small>仅影响本项目接下来的导演与生成请求。已发出的任务可能继续计费。</small>
   <button onClick={()=>{if(confirm(d.paused?'恢复此项目向 Agent 和外部生成服务提交新任务？':'暂停此项目后续的 Agent 与外部生成请求？本机离线工具继续可用。'))void run(d.paused?'resume':'pause',{confirmed:true})}}>{d.paused?'恢复 Agent 请求':'暂停 Agent 请求'}</button>
   <small>转入人工精修后，本项目永久关闭整片自动导演。保留单镜和手动编辑，切换剪辑版本不解除保护。</small>
   <button disabled={d.manual} onClick={()=>{if(confirm('保存当前版本，确认本项目进入人工精修？此操作无法撤回，再次使用整片导演需要另建项目。'))void run('manual',{confirmed:true})}}>{d.manual?'已进入人工精修':'确认转入人工精修'}</button>
  </>}
  </fieldset>}
  {busy&&<small>正在核对项目…</small>}
 </details>
}
