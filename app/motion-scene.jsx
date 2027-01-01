import React from 'react'
import {registerRoot,Composition,Sequence,AbsoluteFill,useCurrentFrame,useVideoConfig} from 'remotion'
const names=['品牌标题','数字增长','人物名条','数据柱图','流程节点','产品卖点','章节开场','光环标志','节拍波形','划屏转场']
function Scene(p){
 const {width:w,height:h,durationInFrames:total}=useVideoConfig(),n=p.frames||total,f=useCurrentFrame(),t=f/n,q=1-Math.pow(1-Math.min(1,t*4),4),s=Math.min(w,h),a=p.强调色,b=p.背景色,c=p.文字色,m=p.主文案,j=names.indexOf(p.模板)
 const items=m.split(/→|\n/).slice(0,6),vs=items.map(x=>Number(x.match(/[\d.]+/)?.[0])||0)
 const move=p.动效==='自动'?['上浮','滑入','弹入','淡入'][j%4]:p.动效
 const tf=move==='上浮'?'translateY('+(1-q)*s*.08+'px)':move==='滑入'?'translateX('+(q-1)*w*.25+'px)':move==='弹入'?'scale('+(q+.08*Math.sin(q*Math.PI))+')':'none'
 const face={fontWeight:800,fontSize:Math.min(s*.108,w*.8/Math.max(4,m.length*.75)),overflowWrap:'anywhere',whiteSpace:'pre-wrap'}
 return <>
  <AbsoluteFill className="ac-frame" style={{background:p.transparent?'transparent':'radial-gradient(ellipse at '+(15+t*60)+'% 10%,'+a+'44,'+b+' 70%),'+b,color:c,fontFamily:p.font||'Microsoft YaHei',justifyContent:'center',alignItems:'center'}}>
  {j===7&&[0,1,2].map(i=><div key={i} style={{position:'absolute',width:s*.7,height:s*(.4+i*.09),borderRadius:'50%',border:'3px solid '+a,opacity:.55,transform:'rotate('+(i*55+t*120)+'deg)'}}/>)}
  <div style={{width:'82%',opacity:q,transform:tf,position:j===2?'absolute':'relative',bottom:j===2?'10%':'auto',...(j===2?{background:b+'ee',padding:s*.026,width:Math.min(w*.8,Math.max(s*.35,s*.122*m.length+s*.1,s*.046*p.副标题.length+s*.08)),maxWidth:'80%',left:'7%',borderRadius:s*.009}:{}),textAlign:[1,7,8].includes(j)?'center':'left'}}>
  {j===8&&<div style={{display:'flex',height:s*.36,alignItems:'center',justifyContent:'center'}}>{Array.from({length:48},(_,i)=><i key={i} style={{width:'1%',margin:'0 .4%',background:a,borderRadius:50,height:(10+85*Math.abs(Math.sin(t*20+i*.2)*Math.cos(t*9-i*.15)))+'%'}}/>)}</div>}
  {j===3||j===4?items.map((v,i)=><div key={i} style={{fontSize:s*.044,marginBottom:s*.024,opacity:Math.min(1,Math.max(0,t*8-i*.45))}}>{j===4?'0'+(i+1)+'   ':''}{v}<div style={{height:s*.014,background:a,width:100*q*(j===3?vs[i]/Math.max(1,...vs):1)+'%'}}/></div>):<div style={{...face,color:j===1?a:c,borderLeft:[2,5,6].includes(j)?s*.013+'px solid '+a:'none',paddingLeft:j===2?'3%':0}}>{j===1?m.replace(/\d+/,x=>Math.round(+x*q)):m}</div>}
  {[0,5,6].includes(j)&&<div style={{background:a,width:q*(j===6?90:30)+'%',height:s*.008,margin:'2% 0'}}/>}
  <div style={{fontSize:s*.04,color:a,marginTop:s*.025}}>{p.副标题}</div></div>
  {j===9&&[0,1].map(i=><div key={i} style={{position:'absolute',inset:'-40%',background:i?b:a,transform:'translateX('+((t*2-1-i*.16)*150)+'%) skew(-18deg)'}}/>)}
  </AbsoluteFill>
 </>
}
export function Timeline(p){
 let at=0
 return (p.scenes||[p]).map((scene,i)=>{
  const start=at
  at+=scene.frames
  return <Sequence key={i} name={scene.模板+' · '+scene.主文案} from={start} durationInFrames={scene.frames}><Scene {...scene} transparent={p.transparent}/></Sequence>
 })
}
registerRoot(()=> <Composition id="Studio" component={Timeline} width={1920} height={1080} fps={30} durationInFrames={90}
 calculateMetadata={({props})=>({durationInFrames:props.frames,width:props.width,height:props.height})}/>)
