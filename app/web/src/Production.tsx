import {Effort} from './Effort'
import {useRef, useState, type ReactNode} from 'react'
import {post, pick, ReferenceView, type Reference} from './Direction'
import {PlanAuthor} from './PlanAuthor'
import './creation.css'
import {Rhythm} from './Rhythm'

const modes = [
  ['导演方案','已有完整方案，或从一句创意起步','M6 3h9l4 4v14H6z M14 3v5h5 M9 12h7 M9 16h5'],
  ['上传脚本','有脚本和部分素材，需要拆解分镜','M4 16v4h16v-4 M12 16V3 M7 8l5-5 5 5'],
  ['从素材创建','只有原片，由 AI 识别画面并安排节奏','M3 5h18v14H3z M3 9h18 M7 5v4 M12 5v4 M17 5v4 M10 12l4 2-4 2z'],
  ['参考视频','借鉴样片的结构、节奏或镜头语言','M8 4h13v12H8z M4 8H2v12h14v-1 M13 8l3 2-3 2z'],
] as const
const hints:Record<string,string> = {
  '':'写下要突出的主体、必留段落、声音或转场要求。',
  自由描述:'描述开场、情绪转折、必留内容和结尾。',
  电影叙事:'远景交代环境，逐步推近人物，保留表演停顿。',
  商业宣传:'从需求切入，展示产品与结果，品牌收尾。',
  高级品牌广告:'材质特写、克制推镜和留白。',
  快节奏卡点:'落在鼓点上换景，保留完整台词。',
  情绪氛围:'从安静到热烈，高潮后留一拍。',
  纪录片:'保留现场原声、人物停顿和自然动作。',
  剧情反转:'前段隐藏线索，反转处切人物反应。',
  短视频爆款:'前三秒展示结果，再快速交代过程。',
  产品种草:'先展示使用场景，再突出细节和体验。',
  知识科普:'分步骤展示，为关键结论留足阅读时间。',
  极简高级:'保持画面留白，减少冗余转场。',
  动画演绎:'用已有动画解释原理，在重点处停留。',
  参考视频风格:'描述希望借鉴的构图、剪点或画面节奏。',
}
type Props={
  title:string, plan:string, ratio:string, languages:string[], pending:boolean,
  setTitle:(x:string)=>void,setPlan:(x:string)=>void, children:ReactNode,
  secondary:ReactNode,
}
type Analysis={seconds:number,count:number,bpm?:number,cuts:number[],script:string,evidence:{name:string,label:string}[]}
type Brief={strategy:string[],rules:string[],guide?:string}
type Result={project:string,path:string,draft?:string,tracks:number,shots:number,frames:number}
type Track='music'|'voice'|'fx'|'overlay'
const tracks:[Track,string][]=[['music','配乐'],['voice','旁白'],['fx','音效'],['overlay','画中画']]
const formats='.txt,.md,.srt,.vtt,.csv,.xlsx,.docx,.pdf'

async function readDocument(file:File) {
  if(file.size>12*1024*1024)throw Error('文件超过 12 MB，请按章节导入。')
  const content=await new Promise<string>((resolve,reject)=>{
    const r=new FileReader()
    r.onload=()=>resolve(String(r.result).split(',')[1])
    r.onerror=()=>reject(Error('文件读取失败'))
    r.readAsDataURL(file)
  })
  return (await post<{text:string}>('document',{content,name:file.name})).text
}

export function Production({title,plan,setTitle,setPlan,ratio,languages,pending,children,secondary}:Props) {
  const [mode,select]=useState(0)
  const [idea,describe]=useState('')
  const [oldPlan,undo]=useState<{title:string,plan:string}>()
  const [scripts,changeScripts]=useState<Record<number,string>>({})
  const [style,setStyle]=useState(''),[note,write]=useState('')
  const [time,duration]=useState(''),[speed,quality]=useState('focus')
  const [tagsAsText,showTags]=useState(false)
  const [locations,paths]=useState([''])
  const [media,assign]=useState<Record<Track,string>>({music:'',voice:'',fx:'',overlay:''})
  const [replacement,replace]=useState<string[]>([]),[paceOnly,setPaceOnly]=useState(false)
  const [reference,pathOf]=useState(''),[ref,analyzed]=useState<Reference>()
  const [level,accuracy]=useState('auto'),[goal,request]=useState(''),[pace,rhythm]=useState(true)
  const [push,zoom]=useState(true),[repair,fix]=useState('')
  const [summary,brief]=useState<Brief>(),[survey,report]=useState<Analysis>()
  const [status,message]=useState(''),[running,working]=useState(false),[failed,fail]=useState(false)
  const [done,result]=useState<Result>()
  const reader=useRef<HTMLInputElement>(null)
  const busy=running||pending
  const typedScript=scripts[mode]||''
  const script=typedScript||survey?.script||''
  const onlyRhythm=mode===3&&paceOnly
  const excludePaths=mode===3?[reference,...(onlyRhythm?replacement:[])].map(s=>s.trim()).filter(Boolean):undefined
  const selected=Array.from(new Set([...locations,...(mode===3&&!onlyRhythm?replacement:[])].map(p=>p.trim()).filter(Boolean))).join('\n')
  const flow=['plan','script','sources','reference'][mode]
  const context=JSON.stringify({片名:title,方向:mode===0?idea:undefined,画幅:ratio,旁白语言:languages,创作方式:modes[mode][0],
    剪辑风格:mode?style:undefined,剪辑要求:mode?note:undefined,目标秒数:mode?time:undefined,脚本:script,
    参考要求:mode===3?onlyRhythm?'仅参考剪点节奏，保持本片主体和事实':goal:undefined,切点:mode===3?ref?.cuts:undefined,策略:summary?.strategy,视觉建议:summary?.guide,素材概况:survey?.evidence?.map(x=>x.label)})
  function reset(){message('');fail(false);result(undefined);brief(undefined)}
  function changeScript(s:string){changeScripts(v=>({...v,[mode]:s}));reset()}
  function switchMode(i:number){
    if(busy||mode===i)return
    reset();select(i);report(undefined)
  }
  async function run(label:string,fn:()=>Promise<string>){
    if(busy)return
    working(true);fail(false);message(label)
    try{message(await fn())}catch(error){fail(true);message(error instanceof Error?error.message:String(error))}
    finally{working(false)}
  }
  function updatePath(i:number,p:string){
    const lines=p.split(/\r?\n/).filter(Boolean)
    paths(old=>[...old.slice(0,i),...(lines.length?lines:['']),...old.slice(i+1)])
    report(undefined);reset()
  }
  async function choose(set:(value:string)=>void){
    await run('请选择本机文件…',async()=>{const value=await pick();if(value)set(value);return ''})
  }
  function validateTime(){
    if(time&&(!Number.isFinite(+time)||+time<1||+time>600))throw Error('时长可留空，或填写 1 至 600 秒。')
  }
  async function pull(p:string){
    if(!p.trim())throw Error('请先选择参考视频，或粘贴参考视频路径。')
    const r=await post<Reference>('reference',{path:p,level})
    analyzed(r)
    return r
  }
  async function inspect(){
    validateTime()
    if(!selected)throw Error('请先填写原素材位置。')
    const r=await post<Analysis>('analyzeSources',{paths:selected,excludePaths,style,note,seconds:time,music:media.music})
    changeScript('');report(r)
    return r
  }
  const [splitDraft,setSplitDraft]=useState<{original:string,draft:string,count:number}>()
  function expand(){
    if(!script.trim()||!confirm('分批将脚本文字、风格与要求发给当前 Agent，每批最多 8 段。会使用 Agent 额度，本机复用相同输入下的已完成批次。仅预览，保留原文。'))return
    void run('开始细拆分镜…',async()=>{
      const result=await post<{text:string,count:number,batches:number,reused:number}>('splitScript',{title,script,style,note,seconds:time,ratio,confirmed:true})
      setSplitDraft({original:script,draft:result.text,count:result.count})
      return '细拆完成 · '+result.count+' 镜，复用 '+result.reused+' / '+result.batches+' 批。请核对后再填入。'
    })
  }
  function authorStoryboard(){
    if(!confirm('将当前创意、脚本、剪辑要求和已分析的画面标签交给 Agent。'+(mode===3?onlyRhythm?'参考片仅发送剪点，不发截图。':'参考片还会发送抽帧表。':'')+'使用 Agent 账户额度，继续吗？'))return
    void run('正在编排分镜…',async()=>{
      const referenceData=mode===3?(ref||await pull(reference)):undefined
      const source=!script.trim()&&selected?await inspect():survey
      const b={confirmed:true,text:JSON.stringify({...JSON.parse(context),素材概况:source?.evidence?.map(x=>x.label),
        切点:referenceData?.cuts,音乐速度:source?.bpm}),sheets:onlyRhythm?undefined:referenceData?.images}
      const r=await post<{text:string,title?:string}>('director',b)
      if(!r.text?.trim()||r.text.length>50000)throw Error('生成内容为空或超过 5 万字，原文已保留。')
      report(undefined);changeScript(r.text)
      return '分镜已填入脚本，请核对后创建项目。'
    })
  }
  async function submit(){
    validateTime()
    const sample=mode===3?(ref||await pull(reference)):undefined
    if(mode===1&&!script.trim())throw Error('请先上传或粘贴脚本。')
    if(!selected){
      if(!script.trim())throw Error('请补充原片，或先用 Agent 编排分镜。')
      if(plan.trim()&&!confirm('将当前脚本整理到导演方案，原方案可撤销。继续吗？'))return ''
      undo({title,plan})
      setPlan(['# '+(title||'新项目'),'## 创作方向',style,note,mode===3&&!onlyRhythm?goal:'','## 完整内容',script].filter(Boolean).join('\n\n'))
      select(0);report(undefined);brief(undefined)
      return '脚本已转入导演方案。请核对项目名称、旁白和画幅后创建。'
    }
    let evidence=survey, text=script.trim()
    if(!text){message('正在分析本机画面与音乐…');evidence=await inspect();text=evidence.script}
    const lines=text.split(/\r?\n/).filter(s=>!s.trimStart().startsWith('#')).flatMap(s=>{
      const first=s.indexOf('|')
      if(first<0)return s.split(/[。！？]/)
      const pairs=s.slice(first+1).split(/[。！？](?=[^。！？|]+[|])/)
      pairs[0]=s.slice(0,first+1)+pairs[0]
      return pairs
    }).filter(s=>s.trim()).length
    const seconds=Number(time)||Math.max(lines,Math.min(lines*30,sample?.seconds||evidence?.seconds||lines*3))
    const cuts=sample&&pace?sample.cuts:evidence?.cuts
    const titleToUse=title.trim()||selected.split('\n')[0].split(/[\\/]/).filter(Boolean).pop()?.replace(/\.[^.]*$/,'').slice(0,56)||'实拍剪辑'
    if(!title)setTitle(titleToUse)
    message('正在检索原片、核对选段并生成独立工程，请保留页面…')
    if(speed==='agent'&&!confirm('发送分镜、要求与每镜最多四张候选帧，由安装方 Agent 主动选镜并铺到工作台时间线。可能消耗该账户额度。继续吗？'))return '已取消，未提交'
    const payload={title:titleToUse,paths:selected,excludePaths,script:text,seconds,flow,style,note,mode:speed,directorConfirmed:speed==="agent",
        referenceGoal:mode===3&&!onlyRhythm?goal:'',referenceCuts:cuts?JSON.stringify(cuts):undefined,
        visualOnly:!!evidence&&!typedScript.trim()&&!tagsAsText,independent:true,push,review:speed!=='quick',repairShot:speed==='deep'?repair.trim():'',...media}
    const r=await post<Result>(speed==='deep'?'deepCut':'produceCut',payload,location.hostname === "127.0.0.1"?'/dir/flow':speed==='deep'?'/dir/automatic':'/dir/produce')
    result(r)
    return '已生成 '+r.shots+' 镜 · '+r.tracks+' 轨 · '+r.frames+' 帧'+(speed==='deep'?'，本机审片已完成。':'。')
  }
  const upload=<input ref={reader} hidden type="file" accept={formats} onChange={e=>{
    const f=e.target.files?.[0];e.target.value=''
    if(!f)return
    void run('正在读取文件…',async()=>{
      const s=await readDocument(f)
      if(mode===0){undo({title,plan});setPlan(s)}else{report(undefined);changeScript(s)}
      if(!title)setTitle(f.name.replace(/\.[^.]*$/,'').slice(0,56))
      return '已读取 '+f.name
    })
  }}/>
  const scriptField=<div className="dc-field">
    <div className="dc-row"><label htmlFor="dc-script">{mode===1?'脚本内容':'脚本（可选）'}</label>
      <button type="button" onClick={()=>reader.current?.click()}>上传脚本</button>
      <button type="button" disabled={!script.trim()} onClick={()=>run('分析脚本中…',async()=>{
        const v=await post<Brief>('brief',{text:[title,script,style,note].join('\n'),seconds:Number(time)})
        brief(v);return '已分析脚本方向和本机经验。'
      })}>解析脚本方向</button>
      {mode===1&&<button type="button" disabled={!script.trim()} onClick={expand}>分批细拆 / 续作</button>}</div>
    {mode===1&&splitDraft&&<details open className="ds-extra"><summary>分镜细拆预览 · {splitDraft.count} 镜</summary>
      <pre style={{whiteSpace:'pre-wrap',overflowWrap:'anywhere',maxHeight:260,overflow:'auto'}}>{splitDraft.draft}</pre>
      <button type="button" disabled={script!==splitDraft.original} onClick={()=>{report(undefined);changeScript(splitDraft.draft)}}>填入分镜</button>
      <button type="button" disabled={script!==splitDraft.draft} onClick={()=>changeScript(splitDraft.original)}>恢复细拆前原文</button>
      <button type="button" onClick={()=>setSplitDraft(undefined)}>收起预览并清除本页副本</button>
    </details>}
    <textarea id="dc-script" rows={mode===1?5:3} maxLength={50000} value={script} onChange={e=>{changeScript(e.target.value);report(undefined)}}
      placeholder={mode===1?'粘贴脚本或上传文件。用 # 分场，换行分镜，画面描述与字幕之间用 | 分隔。':'留空时由 AI 根据原片画面、剪辑风格与所选音乐安排镜头。'}/>
    <small>{mode===1?'支持 TXT、Markdown、Word、PDF、Excel、CSV、SRT、VTT。':'无需预先写分镜。生成前可先分析素材，检查建议镜头。'}</small>
    {mode!==1&&(!typedScript.trim()||survey)&&<label className="dc-check"><input type="checkbox" checked={tagsAsText} onChange={e=>showTags(e.target.checked)}/>把自动识别的画面标签用作字幕（默认仅用于选镜）</label>}
    {summary&&<div className="dc-proof"><b>剪辑方向</b>{[...summary.strategy,...summary.rules].map((x,i)=><p key={i}>{x}</p>)}{summary.guide&&<details><summary>本机视觉建议与片型结构</summary>{summary.guide}</details>}</div>}
    {survey&&<div className="dc-proof">分析了 {survey.count} 段原片 · 建议 {survey.seconds} 秒 {survey.bpm?'· '+survey.bpm+' BPM':''}<p>{survey.evidence.map(x=>x.label).join(' → ')}</p></div>}
  </div>
  const sourceFields=<div className="dc-field">
    <div className="dc-row"><label htmlFor="dc-source-0">原素材位置</label>
    <button type="button" onClick={()=>paths([...locations,''])}>＋ 添加位置</button></div>
    {locations.map((p,i)=><div className="dc-row" key={i}><input aria-label={'素材位置 '+(i+1)} id={'dc-source-'+i} value={p}
      placeholder="粘贴本机视频或文件夹路径，可一次粘贴多行"
      onPaste={e=>{const t=e.clipboardData.getData('text');if(t.includes('\n')){e.preventDefault();updatePath(i,t)}}}
      onChange={e=>updatePath(i,e.target.value)}/>
      <button type="button" onClick={()=>choose(x=>updatePath(i,x))}>选文件</button>
      {locations.length>1&&<button type="button" aria-label={'移除位置 '+(i+1)} onClick={()=>{paths(locations.filter((_,j)=>j!==i));report(undefined);reset()}}>×</button>}</div>)}
    <small>递归读取子目录，工程直连原片。{mode===1?'没有原片时可先建立文字方案。':''}</small>
  </div>
  return <>
    <div className="dc-heading"><h1>Agent 导演</h1><span>选择创作起点</span></div>
    <section className="dc-work" aria-label="新建作品">
      <nav className="dc-options" aria-label="创作方式">
        {modes.map(([label,hint,icon],i)=><button type="button" key={label} aria-label={label} aria-pressed={mode===i} disabled={busy}
          onClick={()=>switchMode(i)}>
          <svg aria-hidden="true" viewBox="0 0 24 24"><path d={icon}/></svg>
          <span><strong>{label}</strong><small>{hint}</small></span><span aria-hidden="true">›</span>
        </button>)}
      </nav>
      <div className="dc-editor" data-flow={flow}>
        <fieldset className="dc-body" disabled={busy}>
          {upload}
          <div className="dc-row dc-title"><h2>{['导入导演方案','解析脚本','从素材创建','分析参考视频'][mode]}</h2>
            {mode===0&&<button type="button" onClick={()=>reader.current?.click()}>导入文件</button>}
          </div>
 <Effort/>
          {mode===0?<><PlanAuthor idea={idea} describe={describe} plan={plan} title={title} ratio={ratio} languages={languages}
            onApply={r=>{
              undo({title,plan});setPlan(r.text);reset()
              if(!title.trim())setTitle((r.title||idea||'新项目').trim().slice(0,56))
            }}
            onUndo={oldPlan?()=>{setPlan(oldPlan.plan);setTitle(oldPlan.title);undo(undefined);reset()}:undefined}/>
            {children}</>:<form className="dc-form" onSubmit={e=>{e.preventDefault();void run('准备项目…',submit)}}>
            <div className="dc-row"><label htmlFor="dc-name">项目名称</label><input id="dc-name" value={title} maxLength={56} onChange={e=>setTitle(e.target.value)} placeholder="可留空，默认使用原片或脚本名称"/>
              <label htmlFor="dc-time">目标时长</label><input id="dc-time" value={time} type="number" step="any" min="1" max="600" onChange={e=>{duration(e.target.value);report(undefined)}} placeholder="自动"/>秒</div>
            {mode===3&&<div className="dc-field">
              <label htmlFor="dc-reference">参考视频</label>
              <div className="dc-row"><input id="dc-reference" value={reference} placeholder="粘贴参考视频原路径，最长 5 分钟" onChange={e=>{pathOf(e.target.value);analyzed(undefined);report(undefined);reset()}}/>
                <button type="button" onClick={()=>choose(x=>{pathOf(x);analyzed(undefined);report(undefined);reset()})}>上传参考视频</button>
                <select value={level} aria-label="分析精度" onChange={e=>{accuracy(e.target.value);analyzed(undefined)}}>
                  <option value="auto">自动精度</option><option value="low">粗略</option><option value="medium">标准</option><option value="high">精细</option></select>
                <button type="button" disabled={!reference.trim()} onClick={()=>run('正在分析参考片…',async()=>{await pull(reference);return '已提取剪点与参考画面。'})}>分析参考片</button>
                {(reference||ref)&&<button type="button" onClick={()=>{pathOf('');analyzed(undefined);reset()}}>移除</button>}</div>
              <label className="dc-check"><input type="checkbox" checked={paceOnly} onChange={e=>{setPaceOnly(e.target.checked);if(e.target.checked)rhythm(true);report(undefined);reset()}}/>仅借节奏，不传参考帧、不使用替换候选</label>
              {!paceOnly&&<>
               <div className="dc-row">
                <button type="button" onClick={()=>choose(p=>{if(p){replace(v=>Array.from(new Set([...v,p])));report(undefined);reset()}})}>上传替换素材</button>
                <button type="button" disabled={!replacement.length} onClick={()=>{replace([]);report(undefined);reset()}}>清空替换素材</button>
               </div>
               <small>可选人物、商品或品牌的图片和视频。只按原路径加入候选，仍需选镜确认。</small>
               {replacement.map(p=><div key={p} className="dc-row"><span style={{overflowWrap:'anywhere'}}>{p}</span><button type="button" onClick={()=>{replace(v=>v.filter(x=>x!==p));report(undefined);reset()}}>移除候选</button></div>)}
              <input value={goal} onChange={e=>request(e.target.value)} maxLength={350} aria-label="参考要求" placeholder="参考要求，例如保留开场结构和剪辑节奏，替换为自己的产品"/>
              </>}
              <label className="dc-check"><input type="checkbox" disabled={paceOnly} checked={pace} onChange={e=>rhythm(e.target.checked)}/>按参考片节奏分配镜长，参考片本身不加入成片</label>
              {ref&&<ReferenceView r={ref}/>}
              <Rhythm current={ref} take={item=>{pathOf('');analyzed(item);rhythm(true);reset();if(item.principle&&!note.includes(item.principle))write([note,item.principle].filter(Boolean).join('\n').slice(0,1200));message('套用节奏 · '+item.name)}} disabled={busy}/></div>}
            {mode===1?scriptField:sourceFields}
            <div className="dc-grid">
              <label>剪辑风格<select value={style} onChange={e=>{setStyle(e.target.value);report(undefined);reset()}}>{Object.keys(hints).map(x=><option value={x} key={x}>{x||'AI 自动判断'}</option>)}</select></label>
              <label>剪辑模式<select value={speed} onChange={e=>quality(e.target.value)}>
                <option value="agent">Agent 主导 · 看图选镜并铺轨</option><option value="quick">快速 · 语义选片</option><option value="focus">精细 · 三帧复核</option><option value="deep">深度 · 生成审片视频并逐帧检查</option></select></label>
            </div>
            <label>剪辑要求<textarea rows={2} value={note} onChange={e=>{write(e.target.value);brief(undefined);report(undefined)}} placeholder={hints[style]} maxLength={1200}/></label>
            {mode===1?sourceFields:scriptField}
            <div className="dc-row"><label htmlFor="dc-music">配乐</label>
              <input id="dc-music" value={media.music} onChange={e=>{assign({...media,music:e.target.value});report(undefined)}} placeholder="可选，输入本地音乐路径"/>
              <button type="button" onClick={()=>choose(p=>{assign({...media,music:p});report(undefined)})}>选音乐</button></div>
            <details><summary>旁白、音效、画中画与关键帧</summary>
              {tracks.slice(1).map(([k,t])=><div key={k} className="dc-row"><label htmlFor={'dc-'+k}>{t}</label>
                <input id={'dc-'+k} placeholder="本机文件绝对路径" value={media[k]} onChange={e=>assign({...media,[k]:e.target.value})}/>
                <button type="button" onClick={()=>choose(p=>assign({...media,[k]:p}))}>选择文件</button></div>)}
              <label className="dc-check"><input type="checkbox" checked={push} onChange={e=>zoom(e.target.checked)}/>添加 104% 缓推关键帧</label>
            </details>
            {speed==='deep'&&<input aria-label="返修镜号" value={repair} onChange={e=>fix(e.target.value)} placeholder="自动返修镜号（可选，仅待复核镜头）"/>}
            <div className="dc-row dc-actions">
              {mode!==1&&<button type="button" disabled={!selected} onClick={()=>{if(!typedScript.trim()||confirm('用本机分析结果替换当前分镜文本？'))void run('分析画面和音乐中…',async()=>{await inspect();return '已填入画面建议，可调整镜头或补写字幕。'})}}>分析原片</button>}
              <button type="button" className="dc-ai" onClick={()=>authorStoryboard()}>✧ Agent 编排分镜</button>
              <button type="submit" className="primary-button" disabled={mode===3&&!ref&&!reference.trim()||mode===2&&!selected}>{(mode===1||mode===3)&&!selected?'转入导演方案':'创建项目并开始粗剪'} ↗</button>
            </div>
          </form>}
        </fieldset>
        <div aria-live="polite" className={failed?'dc-status dc-failed':'dc-status'}>{running?'◌  ':''}{status}</div>
        {done&&<div className="dc-result"><a href={'/?project='+done.project+'&workspace=edit'}>查看粗剪时间线 →</a><small>已保存到工作台 · 未同步至剪映</small></div>}
      </div>
    </section>
    <div className="dc-secondary">{secondary}</div>
  </>
}
