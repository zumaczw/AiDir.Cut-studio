import {z} from 'zod'
import {createPortal} from 'react-dom'
import {writeStaticFile} from '@remotion/studio'
import {getRemotionEnvironment} from 'remotion'
import defaults from './input.json'
const schema=z.object({
 transparent:z.boolean(),width:z.number(),height:z.number(),
 scenes:z.array(z.object({模板:z.enum(names),主文案:z.string().max(160),副标题:z.string().max(48),
 强调色:z.string(),背景色:z.string(),文字色:z.string(),动效:z.enum(['自动','上浮','弹入','滑入','淡入']),
 frames:z.number().int().min(15).max(450)})).min(1).max(12)
})
function Work(p){
 const [label,set]=React.useState('回传至 Dir.studio')
 const env=getRemotionEnvironment()
 const [rows,change]=React.useState(null)
 const [index,choose]=React.useState(0)
 const current=rows||p.scenes
 const row=current[index]||current[0]
 function update(field,value){change(current.map((v,i)=>i===index?{...v,[field]:value}:v));set('回传至 Dir.studio')}
 return <><Timeline {...p} scenes={current}/>{env.isStudio&&!env.isRendering&&createPortal(<><details style={{position:'fixed',right:22,bottom:105,zIndex:9998,background:'#202633',color:'#fff',font:'14px Microsoft YaHei',padding:12,borderRadius:7,width:245}}>
 <summary style={{cursor:'pointer'}}>场景参数 · Dir.studio</summary>
 <select aria-label="编辑场景" value={index} onChange={e=>choose(+e.target.value)}>{current.map((v,i)=><option key={i} value={i}>{i+1} · {v.模板}</option>)}</select>
 {['主文案','副标题','强调色','背景色','文字色'].map(k=><label key={k} style={{display:'block',marginTop:8}}>{k}<input style={{width:'100%'}} type={k.endsWith('色')?'color':'text'} value={row[k]} onChange={e=>update(k,e.target.value)}/></label>)}
 <label>动效<select value={row.动效} onChange={e=>update('动效',e.target.value)}>{['自动','上浮','滑入','弹入','淡入'].map(m=><option key={m}>{m}</option>)}</select></label>
 </details><button style={{position:'fixed',bottom:50,right:22,padding:12,zIndex:9999,border:0,borderRadius:8,background:'#165fd4',color:'white',cursor:'pointer'}} onClick={async()=>{
 try{await writeStaticFile({filePath:'return-'+defaults.ticket+'.json',contents:JSON.stringify({...p,scenes:current,ticket:defaults.ticket})});set('已回传 · 在 Dir.studio 读取')}
 catch(e){set('回传失败，请重试')}
 }}>{label}</button></>,document.body)}</>}
registerRoot(()=> <Composition id="Studio" component={Work} schema={schema} defaultProps={defaults} fps={30} width={1920} height={1080} durationInFrames={90} calculateMetadata={({props})=>({durationInFrames:props.scenes.reduce((s,x)=>s+x.frames,0),width:props.width,height:props.height})}/>)
