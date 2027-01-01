"""Use the local isolated CEP harness, stub editing and account decisions, real HTML JS and render endpoint."""
from pathlib import Path
source=Path(__file__).with_name('verify_panel.py').read_text('utf8')
source=source[:source.index("if(await f.innerText('#heading')")]
source=source.replace("seq=['id']","seq=['B']").replace("1920x1080","480x270").replace("dict(V1=[0])","dict(V1=[[0]*5])").replace("{'V1':[0]}","{'V1':[[0]*5]}")
source=source.replace(' astra.decide=local_decision',""" astra.decide=lambda *args:[dict(category='测试',lead='画面',rhythm='快',sound='音乐',seconds=2,scenes=[],strategy='先慢后快',shots='0–3 展示',sequence=[dict(start=i/3,visual=v,label='',move='up',x=.5,y=.5) for i,v in enumerate(['ui','product','badge'])],kind='hud',photo=False,layout='林晓'+chr(10)+'星河科技 总经理'+chr(10)+'晨光研究院 理事')]
 def noput(w,h,jobs,data):
  assert jobs[0][0]=='V2'
  return '模拟写入'
 direct.put=noput
 """)
source+=r'''
await f.getByText('环境自检',{exact:true}).click()
await f.locator('#body').filter({hasText:'HyperFrames'}).waitFor()
await f.locator('#close').click()
console.log('PASS diagnostics')
await f.getByText('品牌视觉记忆（选填）',{exact:true}).first().click()
await f.getByPlaceholder(/新建请输入新名称/).fill('模拟品牌')
await f.getByPlaceholder(/强调、背景/).fill('#CC4411 #102338 #FFFFFF')
await f.getByText('保存品牌并应用',{exact:true}).click()
await f.getByText(/个序列的终稿记录 · 已保存/).waitFor()
console.log('PASS brand profile')

let calls=0
p.on('request',r=>{if(r.url().endsWith('/reference-cut'))calls++})
await f.getByText('＋ 上传参考视频',{exact:true}).waitFor()
await f.locator('#directorDesk input[accept^=".mp4"]').setInputFiles(process.argv[3]+'/src.mp4')
if(calls)throw Error('unexpected reference request')
await f.getByText('分析参考视频',{exact:true}).click()
await f.getByText('确认执行',{exact:true}).click()
await f.getByText(/已关联导演方案/).first().waitFor()
if(calls!==1||!(await f.innerText('#directorDesk')).includes('先慢后快'))throw Error('reference')
await f.evaluate(()=>load())
await f.getByText(/已恢复本次分析/).first().waitFor()
if(calls!==1)throw Error('unexpected repeat analysis')
console.log('PASS opt-in reference before first cut and refresh')
await f.locator('input[placeholder^="粘贴本地素材"]').fill(process.argv[3])
await f.locator('#directorProposal').click()
await f.getByText('确认执行',{exact:true}).click()
await f.getByText('确认开始剪辑',{exact:true}).waitFor()
await f.locator('#close').click()
await f.waitForFunction(()=>!work)
console.log('PASS director proposal and cancellation')
await p.request.get(process.argv[2]+'/unlock')
await f.evaluate(()=>load())
await f.waitForFunction(()=>s.directorMode==='review'&&!work)
async function go(n){
 await f.locator('nav button').filter({hasText:n}).click()
 await f.waitForFunction(()=>!work)
 console.log(n,await f.innerText('#hint'))
}
for(const name of ['分镜脚本','补充素材','视频粗剪','旁白制作','音乐音效','字幕花字','Codex 生成素材','最终交付']){
 await go(name)
 if(await f.innerText('#hint'))throw Error(await f.innerText('#hint'))
}
await go('视频粗剪')
await f.getByText('＋ 生成其他剪辑版本',{exact:true}).click()
const pane=f.locator('article').filter({has:f.getByText('生成新版本',{exact:true})}).last()
await pane.locator('select').first().selectOption('更改画幅比例')
await pane.getByPlaceholder(/请输入横屏/).fill('竖屏 9:16 1080×1920')
await pane.getByText('识别结果 · 1080 × 1920').waitFor()
await pane.getByPlaceholder(/请输入横屏/).fill('竖屏 1920x1080')
await pane.getByText(/分辨率冲突/).waitFor()
if(!await pane.getByText('生成新版本',{exact:true}).isDisabled())throw Error('conflict')
console.log('PASS version disclosure and dimensions')
await go('视觉包装')
const panel=f.locator('#studio [data-motion]')
const menu=panel.locator('select[title="预设动效动画方案"]')
await menu.selectOption('bars')
const input=panel.locator('textarea').nth(2)
if(!(await input.getAttribute('placeholder')).includes('最高值'))throw Error('example')
await input.fill('蓝色光线')
const tags=panel.locator('select[title="风格标签"]')
await tags.selectOption({label:'清新扁平'})
if(await input.inputValue()!=='蓝色光线，清新扁平')throw Error('tag')
await tags.selectOption({label:'自由输入'})
if(await input.inputValue()!=='蓝色光线')throw Error('free')
await panel.getByText('带背景动画',{exact:true}).click()
await panel.getByText('如选择带背景动画，请在创意描述中输入背景需求。',{exact:true}).waitFor()
await menu.selectOption('compose')
for(const width of [380,600,900]){
 await p.locator('iframe').evaluate((e,v)=>e.width=v,width)
 await f.waitForTimeout(100)
 if(!await f.evaluate(()=>{let el=document.querySelector('section');return el.scrollWidth<=el.clientWidth+1}))throw Error('layout '+width)
}
console.log('PASS layout, style, output, examples')
async function generate(box,again=false){
 await box.getByText(again?'重新生成':'生成预览',{exact:true}).click()
 await f.getByText('确认执行',{exact:true}).click()
 await f.waitForFunction(()=>!work,null,{timeout:40000})
 console.log('status',await box.locator('[role=status]').innerText())
 await box.getByText('采用',{exact:true}).waitFor()
 if(!await box.locator('video').isVisible())throw Error('video')
}
await generate(panel)
await f.evaluate(()=>drawStudio())
await generate(panel,true)
await menu.selectOption('imitate')
await panel.locator('input[type=file]').first().setInputFiles(process.argv[3]+'/src.mp4')
await generate(panel)
await panel.getByText('采用',{exact:true}).click()
await panel.getByText(/模拟写入.*MP4/).waitFor()
await go('字幕花字')
if(await f.locator('#memo').isVisible())throw Error('memo')
const title=f.locator('#capZone [data-motion]')
await title.locator('select[title="花字方案"]').selectOption('lower')
if(await f.locator('#titleCopy').getAttribute('placeholder')!=='输入要呈现的文字，或选择分镜文案制作花字。'||await title.locator('textarea').count()!==2||await f.locator('#scriptTitles option').first().innerText()!=='选择分镜花字文案（非必选）')throw Error('title input')
if(!(await f.locator('#titleStyle').getAttribute('placeholder')).includes('职务'))throw Error('lower')
await f.locator('#titleCopy').fill('林晓\n星河科技 总经理\n晨光研究院 理事')
await f.locator('#titleSeconds').fill('0.4')
await generate(title)
await title.getByText('采用',{exact:true}).click()
await title.getByText(/模拟写入.*MOV/).waitFor()
if(errors.length)throw Error(errors.join())
console.log('PASS preview, regenerate, adoption, multi-role and hidden memo')
}finally{await b.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
"""
 try:
  result=sp.run(['node','-e',js,str(edge),review.origin,str(raw)],cwd=tools/'motion',timeout=150)
  assert result.returncode==0
 finally:srv.shutdown()
'''
exec(compile(source,'motion_ui_harness','exec'))
