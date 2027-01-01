const codeChoices=new Map()
function editablePanel(top,bar,compact=false){
 const box=el(top,'article',null)
 box.style.cssText='padding:12px;margin:8px 0;border:1px solid #374650;border-radius:10px;overflow-wrap:anywhere'
 box.dataset.ac='code';el(box,'b','代码视频 · 可编辑源工程')
 const note=el(box,'small','先在 Studio 预览。点右下角「编辑内容」，修改后点击「保存参数」，再回来确认渲染。')
 note.style.display='block'
 const row=()=>{let r=el(box,'div',null);r.className='row';r.style.margin='8px 0';return r}
 const menu=el(row(),'select',null);menu.style.width='100%';menu.title='剪辑序列的源工程'
 const first=row(),second=row(),info=el(box,'small',''),area=el(box,'div',null)
 const origin=scope,version=s.version
 const fxLabel=el(box,'label','采用到空轨时自动匹配本地音效'),fx=el(fxLabel,'input',null)
 fx.type='checkbox';fx.style.width='auto';fx.checked=true
 const fine=el(box,'details',null);fine.dataset.ac='fine';el(fine,'summary','AI 视觉精修 · 保留原稿')
 const mode=el(fine,'select',null);mode.title='精修方向';mode.style.width='100%'
 for(const name of ["自动优化", "增强视觉冲击", "增强高级感", "简化画面", "优化文字排版", "优化动画节奏", "优化色彩与对比度", "优化空间层次", "优化运动流畅度", "消除 AI 设计感"])el(mode,'option',name).value=name
 const requirement=el(fine,'textarea',null);requirement.maxLength=500;requirement.rows=2;requirement.placeholder='补充要求（选填），例如减慢节奏、减少装饰，保留品牌蓝。'
 el(fine,'small','精修已保存的参数，另建可编辑版本。仅发送文案、参数与品牌要求，不发送源文件。')
 const verdict=el(fine,'div',null);verdict.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere;margin:6px 0'
 let reviewStamp=''
 requirement.addEventListener('input',()=>{reviewStamp=''})
 const overrides=acAxes(fine)
 let active='',busy=false
 const call=(op,x={})=>api('/editable',{op,version,key:active,...x})
 const button=(r,label,fn)=>{
  const b=el(r,'button',label)
  b.onclick=async()=>{
   if(busy||work||scope!==origin)return
   busy=true;menu.disabled=true;b.disabled=true
   try{await fn()}catch(e){info.textContent=e.message}
   finally{busy=false;menu.disabled=false;b.disabled=false}
  }
  return b
 }
 const choose=async key=>{
  if(key!==active){verdict.textContent='';if(reviewStamp)requirement.value='';reviewStamp=''}
  overrides.support?.([]);active=key;area.textContent='';info.textContent=''
  if(!active)return
  codeChoices.set(origin,key)
  const h=await call('history')
  if(active!==key)return
  overrides.support?.(h.axes||[])
  info.textContent=h.path
  if(h.versions.length)versions(h.versions)
 }
 async function list(preferred){
  const {items}=await call('list')
  menu.textContent=''
  el(menu,'option','选择已保存的源工程').value=''
  for(const item of items)el(menu,'option',item.name+' · '+item.key.slice(0,7)).value=item.key
  menu.value=preferred||codeChoices.get(origin)||''
  await choose(menu.value)
 }
 menu.onchange=()=>choose(menu.value).catch(e=>info.textContent=e.message)
 function versions(items){
  const history=el(area,'select',null);history.title='渲染历史';history.style.maxWidth='100%'
  items.forEach((v,i)=>el(history,'option','V'+(items.length-i)+' · '+v.date).value=i)
  const player=el(area,'video',null);player.controls=true;player.style.cssText='display:block;width:100%;max-height:260px;margin:6px 0'
  history.onchange=()=>player.src=items[+history.value].url;history.onchange()
  const r=el(area,'div',null);r.className='row'
  for(const [op,label] of [['apply','采用到空轨'],['update','原位更新选中片段']]){
   button(r,label,async()=>{
    const rev=items[+history.value],pick=latest
    const msg=op==='apply'?'在播放头上方空轨添加此版本的画面。'+(fx.checked?'匹配到的音效会同步铺到空音轨。':''):'仅更新选中的同源等长视频片段。保留其他片段及音轨，目标片段自身效果可能丢失。'
    if(!await studioConfirm(history.selectedOptions[0].textContent+' · '+msg))return
    if(op==='update'&&latest.split('|')[6]!==pick.split('|')[6])throw Error('选择已改变')
    info.textContent=(await call(op,{confirm:true,revision:rev.id,pick,foley:fx.checked})).message
   })
  }
 }
 async function open(op,x={}){
  info.textContent='正在打开实时预览…'
  const r=await call(op,x)
  await list(r.key)
  info.textContent=(r.advice?r.advice+' · ':'')+(r.count?'已创建 '+r.count+' 版，打开第一版。'+(r.errors?.length?'未创建 '+r.errors.length+' 版 · '+r.errors.join('；'):''):'')+' 实时预览 · '+r.path
  return r
 }
 open.setFoley=v=>fx.checked=v
 button(fine,'分析预览画面',async()=>{
  if(!active)throw Error('请先选择已在 Studio 打开并保存的源工程')
  const before=active
  if(!await studioConfirm('只分析已保存的可信源工程。将抽取最多 3 张缩略图，连同精修要求及品牌规范发送给当前 Agent，消耗一次评审请求。不会导出影片或改动序列。'))return
  if(scope!==origin||before!==active)return
  info.textContent='正在抽取关键画面并评审，请稍候…'
  const r=await call('critique',{confirm:true,note:requirement.value})
  if(scope!==origin||before!==active||!box.isConnected)return
  verdict.textContent=''
  el(verdict,'p','采样 '+r.seconds.join(' / ')+' 秒 · '+r.report)
  if(r.fix){
   el(verdict,'p',r.fix)
   const use=el(verdict,'button','填入精修建议')
   use.onclick=()=>{
    if(active!==before||scope!==origin)return
    const combined=[requirement.value.trim(),r.fix].filter(Boolean).join('\\n')
    if(combined.length>500){info.textContent='合并超过 500 字，请先精简补充要求';return}
    requirement.value=combined;reviewStamp=r.stamp;use.disabled=true;requirement.focus()
   }
  }
  info.textContent='评审已完成。可填入建议，确认后再点 AI 精修当前作品。'
 })
 button(fine,'AI 精修当前作品',async()=>{
  if(!active)throw Error('请选择已保存的源工程')
  await authorizeAstra('low')
  await open('refine',{mode:mode.value,note:requirement.value,axes:overrides(),reviewStamp,agent:true})
 })
 button(fine,'仅本地调整',async()=>{
  if(!active)throw Error('请选择已保存的源工程')
  await open('refine',{mode:mode.value,note:requirement.value,axes:overrides(),agent:false})
 })
 if(!compact)button(bar,'导入 Studio 参数到独立工程',()=>open('import'))
 if(!compact){
  const idea=el(box,'details',null);el(idea,'summary','自由创作 · 独立源码')
  const request=el(idea,'textarea',null);request.style.width='100%';request.rows=3;request.maxLength=900
  request.placeholder='例如：平面地图逐渐折成纸飞机，绕过城市后飞出画面。复杂三维或特殊交互请选择 Agent 编写源码。'
  const text=el(idea,'input',null);text.placeholder='上屏原文（选填）';text.maxLength=160
  const secs=el(el(idea,'label','时长（秒）'),'input',null);secs.type='number';secs.min='.4';secs.max='15';secs.step='.1';secs.value='5'
  const make=async source=>{
   const style=request.value.trim(),seconds=Number(secs.value)
   if(!style||seconds<.4||seconds>15)throw Error('请写明创意并填写 0.4–15 秒时长')
   if(!source&&!await studioConfirm('向 Agent 发送创意、原文和品牌规范，创建可编辑矢量图层并预览。继续？'))return
   if(!source)await authorizeAstra('low')
   const r=await open('new',{cine:source?'':'自由构图',authorized:!source,text:text.value.trim(),opaque:true,style,seconds})
   if(source){
    if(scope!==origin||r.key!==active)throw Error('当前工程已变化，请重新选择')
    await handoff('请自由编写独立 Remotion 源码，替换占位设计，不局限于预设。创意：'+style+'。仅显示这些原文：'+(text.value.trim()||'无文字'))
   }
  }
  button(idea,'生成自由构图预览',()=>make(false))
  button(idea,'交给 Agent 编写源码',()=>make(true))
  el(idea,'small','源码模式先打开占位工程，再将指令复制到工程对话中发送。仅确认后渲染。')
 }
 if(!compact)button(first,'新建代码视频',()=>open('new')).className='primary'
 if(!compact)campaignPanel(box,el,call,button,open,info,()=>active,{"SaaS 演示片": "使用障碍|入口|操作|反馈|效率收益", "展会招商片": "行业趋势|规模|看点|商机|报名", "年度总结片": "回顾|节点|数据|成果|展望", "观点表达片": "论点|反差|论据|结论", "科技概念片": "概念|机制|应用|未来", "品牌发布片": "情绪|悬念|揭晓|价值", "企业宣传片": "理念|实力|业务|客户价值|愿景", "产品发布片": "痛点|转折|产品揭晓|功能实证|行动号召"})
 button(first,'打开源工程',()=>open('open'))
 button(first,'编辑选中片段源工程',()=>open('selected',{pick:latest}))
 async function handoff(brief=''){
  const r=await call('chat')
  const t=el(openBox('在工程对话中补充要求并发送'),'textarea',null);t.value=r.prompt+brief;t.rows=5;t.style.width='100%'
  el($('bar'),'button','复制指令',()=>{t.select();if(document.execCommand('copy'))close()})
 }
 button(second,'用 Agent 修改',()=>handoff())
 button(second,'刷新列表',()=>list(active))
 button(second,'确认渲染成品',async()=>{
  if(!active)throw Error('请先选择并预览源工程')
  if(!await studioConfirm('已在 Studio 核对预览并保存参数？将导出新版成品（透明 MOV 或带背景 MP4），不自动写入序列。'))return
  info.textContent='正在渲染，请稍候…'
  const t=Date.now(),timer=setInterval(()=>info.textContent='正在渲染 · '+Math.floor((Date.now()-t)/1000)+' 秒',1000)
  try{const r=await call('export',{confirm:true});await list(r.key);info.textContent='已导出 · '+r.path}finally{clearInterval(timer)}
 }).className='primary'
 if(!compact)list().catch(e=>info.textContent=e.message)
 return open
}

function campaignPanel(box,el,call,button,open,info,current,formats){
 const root=el(box,'details',null);root.dataset.ac='campaign'
 root.style.margin='10px 0'
 el(root,'summary','商业片编排 · Excel 批量草稿 · 本机模板库')
 const field=(name,tag='input',placeholder='')=>{
  const label=el(root,'label',name),x=el(label,tag,null)
  label.style.display='block';x.title=name;x.placeholder=placeholder;x.style.cssText='display:block;width:100%;margin:5px 0 10px;padding:7px;box-sizing:border-box'
  return x
 }
 Object.assign(formats,{'连续揭晓发布片':'悬念|产品揭晓|功能实证|成果|行动号召','操作实证短片':'使用障碍|操作|反馈|数据|行动号召','工艺品牌短片':'轮廓|入墨|工艺|揭晓|落款'})
 const type=field('商业片结构','select')
 Object.keys(formats).forEach(k=>el(type,'option',k).value=k)
 const subject=field('整片主文案','input','输入品牌名称或标题'),sub=field('整片副标题','input','选填')
 const text=field('每幕一行','textarea');text.rows=5
 const timing=field('整片时长（秒）');timing.type='number';timing.min=1;timing.max=3600;timing.value=20
 const weights=field('分幕权重（选填）','input','按各幕相对时长填写，例如 2,1,1,5,1')
 const desc=el(root,'small','')
 const assets=el(root,'details',null);el(assets,'summary','每幕配图或产品截图（选填）')
 const tray=el(assets,'div',null)
 const slots=Array.from({length:5},(_,i)=>{
  const l=el(tray,'label',null),n=el(l,'span',null),input=el(l,'input',null)
  input.type='file';input.accept='.png,.jpg,.jpeg,.webp';input.style.width='100%'
  return {l,n,input}
 })
 type.onchange=()=>{
  const names=formats[type.value].split('|')
  slots.forEach(({n,l,input},i)=>{l.hidden=!names[i];n.textContent=names[i]||'';input.title='场景配图 '+(i+1)})
  weights.placeholder='按幕顺序填写相对时长，例如 '+names.map((_,i)=>i===2?2:1).join(',')
  text.placeholder=formats[type.value].split('|').join('\n');desc.textContent='依次填写 '+formats[type.value].replaceAll('|',' → ')+'。可省略空幕，时长均分。'}
 type.onchange()
 const line=()=>{const row=el(root,'div',null);row.className='row';row.style.flexWrap='wrap';return row}
 const base=()=>({format:type.value,seconds:Number(timing.value)})
 button(line(),'创建整片预览',async()=>{
  const data={...base(),text:subject.value.trim(),sub:sub.value.trim(),body:text.value,weights:weights.value,images:[]}
  for(const {l,input} of slots){
   const item=input.files[0]
   data.images.push(!l.hidden&&item?(await api('/motion-ref',item,{'X-Name':encodeURIComponent(item.name),'X-Motion-Role':'asset'})).key:'')
  }
  await open('campaign',data)
 })
 el(root,'small','Excel 首张表，每行一版。必填列「主文案」，选填「类型、品牌、副标题、时长秒、分幕权重、内容、强调色、文字色、背景色」。内容用 | 分幕，也可按上方幕名分别建列。使用已确认的数据，保留单位。')
 const file=field('本地 Excel（选填）');file.type='file';file.accept='.xlsx'
 const tab=field('或粘贴 Excel 表格','textarea','主文案\t内容\t时长秒\n春季发布\t入场|体验|收束\t15');tab.rows=3
 tab.oninput=()=>{if(tab.value)file.value=''}
 file.onchange=()=>{if(file.files.length)tab.value=''}
 button(line(),'批量创建草稿',async()=>{
  const data=base(),f=file.files[0]
  if(f){
   if(f.size>1048576||!f.name.toLowerCase().endsWith('.xlsx'))throw Error('请选择 1 MB 内的 .xlsx 表格')
   data.excel=await new Promise((ok,no)=>{const r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]);r.onerror=()=>no(Error('文件读取失败'));r.readAsDataURL(f)})
  }else if(tab.value.trim())data.table=tab.value
  else throw Error('请选择或粘贴 Excel 数据')
  await open('campaign',data)
 })
 el(root,'small','最多 100 版，仅打开第一版。其余在上方源工程列表中打开，确认渲染后才能采用。')
 const name=field('模板名称','input','保存当前商业片或新增动效的参数及设计图')
 const templates=field('跨工程模板','select')
 const archive=el(root,'label','显示已归档模板'),archived=el(archive,'input',null);archived.type='checkbox';archived.style.width='auto'
 const refresh=async id=>{
  const data=await call('templates',{archived:archived.checked});templates.textContent=''
  el(templates,'option','选择模板').value=''
  data.items.forEach(x=>el(templates,'option',x.name+' · '+x.kind+' · '+x.id.slice(0,5)).value=x.id)
  if(id)templates.value=id
  reuse.hidden=archived.checked
  archiveButton.textContent=archived.checked?'恢复模板':'归档模板'
 }
 archived.onchange=()=>refresh().catch(e=>info.textContent=e.message)
 root.ontoggle=()=>{if(root.open)refresh().catch(e=>info.textContent=e.message)}
 const actions=line()
 button(actions,'存为模板',async()=>{
  if(!current())throw Error('请先选择源工程')
  const v=await call('storeTemplate',{name:name.value});archived.checked=false;await refresh(v.id);info.textContent='已存入本机模板库，跨工程可用。'
 })
 const reuse=button(actions,'套用到新草稿',()=>open('reuseTemplate',{template:templates.value}))
 const archiveButton=button(actions,'归档模板',async()=>{
  if(archived.checked){
   await call('restoreTemplate',{template:templates.value});await refresh();info.textContent='已恢复模板';return
  }
  const template=templates.value
  if(template&&await studioConfirm('从模板列表隐藏当前模板，保留源文件和所有已生成草稿。')){await call('archiveTemplate',{template});await refresh();info.textContent='已归档，原工程未修改。'}
 })
}
