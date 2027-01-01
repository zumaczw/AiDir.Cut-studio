(()=>{
const panel=document.createElement('dialog')
panel.style.cssText='width:min(620px,90vw);max-height:83vh;padding:24px;border:none;border-radius:18px;color:#15345c;box-shadow:0 20px 90px #13294c40'
panel.innerHTML='<style>dialog#dir22 :is(button,input,select,textarea){border-radius:8px;padding:9px;border:1px solid #cad9ec;color:#204875;background:white;margin:4px 2px;font:14px system-ui}#dir22 button:hover{background:#e1edff}#dir22 pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f3f7fd;padding:12px;font:14px/1.7 system-ui}#dir22 summary{cursor:pointer;padding:12px 0}</style><button style="float:right">关闭</button><h2>导演调度 · 2.2</h2><p>新粗剪默认交付到 <select></select></p><small>剪映首剪自动新建草稿。后续修改需手动同步。双版本请先选择目标。</small><hr><input style="width:94%" placeholder="资料查证时填写本机资料目录"><textarea style="width:94%" placeholder="输入创意要求、检索词或公开视频链接"></textarea><br><button>导演方法</button><button>资料查证</button><button>分析公开链接</button><button>刷新任务</button><button>通用精修经验</button><button>版本与回退</button><pre hidden></pre><section></section>'
panel.id='dir22';document.body.append(panel)
const el=s=>panel.querySelector(s), out=el('pre'),sel=el('select'),area=el('section')
const send=async(action,args={})=>{const r=await fetch('/dir/flow',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({op:'studio22',action,...args})});const v=await r.json();if(!r.ok)throw Error(v.error);return v}
const show=async(fn)=>{out.hidden=false;out.textContent='处理中…';try{const v=await fn();out.textContent=JSON.stringify(v,null,2)}catch(e){out.textContent=e.message}}
const query22=new URLSearchParams(location.search),prEntry=query22.get('entry')==='premiere'
const refresh=async()=>{
 if(prEntry){out.hidden=false;out.textContent='同步至 Premiere · 正在检查可用项目'}
 const d=await send('status')
 if(prEntry)out.textContent=!d.hosts.includes('pr')?'未部署 Premiere 版，请先启用 PR 支持。':!d.projects.length?'请先完成粗剪。':'展开项目，导出多轨 XML + SRT 后在 Premiere 导入。2.2 配套面板可选「导入多轨」，旧版请另导入字幕。'
 sel.replaceChildren(...[...d.hosts,'preview'].map(k=>new Option(({pr:'Premiere',jy:'剪映',preview:'仅预览'})[k],k,false,k===d.target)))
 area.textContent='运行中 '+d.tasks.filter(x=>!['failed','interrupted'].includes(x.phase)).length+' 项 · 通用经验 '+d.learning+' 组'
 for(const t of d.tasks){const e=document.createElement('p');e.textContent=t.token+' · '+t.phase;area.append(e)}
 for(const p of d.projects){
 const box=document.createElement('details'),name=document.createElement('summary'),log=document.createElement('pre')
 name.textContent=p.title+' · '+(prEntry?p.prReceipt?.status:(p.draft?.status||'工作台版本'))
 log.textContent=JSON.stringify({位置:p.path,异常:p.draft?.error||p.readOnly,主轨差异:p.shotChanges,变更段:p.changedSegments,PR导入:p.prReceipt,选片来源:p.selection,导演决策:p.director,分区版本:p.versions,任务:p.tasks},null,2)
 if(prEntry&&p.key&&p.key===query22.get('project'))box.open=true
 box.append(name,log);area.append(box)
 if(p.path&&p.readOnly&&d.hosts.includes('jy')&&!prEntry){
 const group=document.createElement('details')
 group.innerHTML='<summary>人工字幕复核 · 追加时间线</summary><p>请在剪映保存并退出工程。以下是工作台字幕，请填入在客户端核对过的修改。新时间线基于工作台重建，不会继承未确认的原生特效。旧时间线保留。</p>'
 const fields=[]
 for(const [id,caption] of Object.entries(p.captions||{})){
  const line=document.createElement('label'),field=document.createElement('input')
  field.value=caption;field.maxLength=300;line.append(id,field);line.style.display='block';fields.push({id,field,caption});group.append(line)
 }
 const branch=document.createElement('button');branch.textContent='确认修改并追加新时间线'
 branch.onclick=()=>show(async()=>{
 const captions=Object.fromEntries(fields.filter(v=>v.field.value!==v.caption).map(v=>[v.id,v.field.value]))
 if(!Object.keys(captions).length)throw Error('没有修改')
 if(!confirm('只将已核对字幕带入工作台复核版，保留原时间线。确认追加？'))return '已取消'
 const r=await send('reviewBranch',{key:p.key,rev:p.rev,generation:p.draft.generation,confirmed:true,captions})
 await refresh();return r.title})
 group.append(branch);box.append(group)
 }
 const controls=document.createElement('details')
 controls.innerHTML='<summary>自定义动效 · 参数</summary><small>仅支持读取这些参数的新版 Design 组件。保存后重新渲染。</small>'
 const axes={...p.axes}
 for(const k of ['运动强度','信息密度','设计变化']){
 const label=document.createElement('label'),slider=document.createElement('input'),v=document.createElement('output')
 slider.type='range';slider.min=0;slider.max=100;slider.value=axes[k]??50;v.textContent=axes[k]??'默认'
 slider.oninput=()=>{v.textContent=slider.value;axes[k]=Number(slider.value)}
 label.style.display='block';label.append(k,slider,v);controls.append(label)}
 const apply=document.createElement('button');apply.textContent='保存动效参数'
 apply.onclick=()=>show(async()=>{const r=await send('motionAxes',{key:p.key,axesRev:p.axesRev,axes});p.axesRev=r.axesRev;return r})
 controls.append(apply);box.append(controls)
 if(d.hosts.includes('pr')){const btn=document.createElement('button');btn.textContent='导出 PR 多轨 XML + SRT';btn.onclick=()=>show(async()=>{const r=await send('pr',p);await refresh();return {状态:'已导出，请在配套面板选择导入多轨',文件:r.file,字幕数:r.subtitles,注意:r.warnings}});box.append(btn)}
 }}
const btns=panel.querySelectorAll('button');btns[0].onclick=()=>panel.close()
sel.onchange=()=>show(()=>send('target',{target:sel.value}))
;['route','lookup','reference'].forEach((key,i)=>btns[i+1].onclick=()=>show(()=>send(key,{text:el('textarea').value,folder:el('input').value})))
btns[6].onclick=()=>show(()=>send('updates'))
btns[5].onclick=()=>show(()=>send('generic'))
btns[4].onclick=()=>show(async()=>{await refresh();return '已刷新'})
function mount(){const slot=document.querySelector('.brand-cn');if(!slot||slot.querySelector('button'))return
slot.style.cssText='display:block;letter-spacing:0;font-size:12px';const b=document.createElement('button');b.style.cssText='border:0;background:transparent;color:#1468c8;padding:0;cursor:pointer;font:inherit';b.textContent='导演调度 2.2 ↗';b.onclick=()=>{panel.showModal();refresh().catch(e=>{out.hidden=false;out.textContent=e.message})};slot.replaceChildren(b)}
if(prEntry){panel.showModal();refresh().catch(e=>{out.hidden=false;out.textContent=e.message})}
new MutationObserver(mount).observe(document.getElementById('root'),{childList:true,subtree:true});mount()
})()
