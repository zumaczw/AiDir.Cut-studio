import React from 'react'
import {AbsoluteFill,Img,Audio,staticFile,getRemotionEnvironment,useCurrentFrame,useVideoConfig} from 'remotion'
import spec from './commercial.json'
const clamp=v=>Math.max(0,Math.min(1,v)), smooth=v=>clamp(v)**2*(3-2*clamp(v))
const TAU=Math.PI*2
export default function Design(p){
 const {width:w,height:h,fps,durationInFrames:n}=useVideoConfig(),frame=useCurrentFrame()
 const d=spec.asset, m=Math.min(w,h), f=Math.max(0,frame-Math.round(p.拍点偏移帧||0)), a=p.强调色, b=p.背景色, white=p.文字色
 const key=Math.max(1,Math.min(n-1,(p.揭晓帧??d.anchor)+(p.拍点偏移帧||0)))
 const r=frame/Math.max(1,n-1), vel=clamp(p.运动强度/10)
 const pause=d.pauses.some(([l,h])=>l<=f&&f<h)
 const silent=d.pauses.reduce((v,[l,h])=>v+Math.max(0,Math.min(f,h)-l),0)
 const flow=(f-silent*.93)/fps*p.动画速度
 const levels=d.levels[Math.round(f/fps*50)]||[0,0,0]
 const response=[0,0,0]
 for(const e of d.events){
  const x=(f-e.frame)/fps
  if(x<-.09||x>.48)continue
  const g=x<0?-.19*Math.sin(Math.PI*(-x)/.09):Math.exp(-x*[9,12,18][e.band])*Math.cos(x*13)
  response[e.band]+=g*e.weight
 }
 const [bass,mid,top]=response.map((v,i)=>Math.max(-.22,Math.min(1,(v+levels[i]/760)*(pause?.08:1)*[p.低频推进,p.中频转动,p.高频粒子][i]/100)))
 const sign=p.反向?-1:1
 const turn=smooth((frame-key)/Math.max(3,Math.min(n*.32,fps*.78))+.55)
 const reveal=smooth((frame-key)/Math.max(2,Math.min(n*.22,fps*.52))+.13)
 const pass=Math.sin(Math.PI*turn)**4, opening=smooth(r*6)
 const phase=sign*(flow*(.38+.5*vel)+turn*1.6+mid*.15)
 const zoom=(.58+.42*opening)*(1+bass*.21*vel+pass*2.2)
 const size=m*(.274+reveal*.107)*zoom
 const centre=[w*.5,h*(.48+.02*reveal)]
 // Sweep the same torus through the lens, then unroll it into the title's orbit.
 function point(t,radius,z){
  const x=Math.cos(t)*radius,y=Math.sin(t)*radius
  const pitch=.88*(1-reveal)+.15*Math.sin(phase*1.7), roll=phase*.36
  const depth=y*Math.sin(pitch)+z*Math.cos(pitch), height=y*Math.cos(pitch)-z*Math.sin(pitch)
  const k=3.7/(3.7-depth)
  return [centre[0]+size*(x*Math.cos(roll)-height*Math.sin(roll))*k,centre[1]+size*(height*Math.cos(roll)+x*Math.sin(roll))*k,k]
 }
 const paths=Array.from({length:19},(_,i)=>{
  const path=Array.from({length:121},(_,j)=>{
   const t=j*TAU/120, swirl=t*3+phase+i*.162
   const radius=1+(.14-.066*reveal)*Math.cos(swirl)+mid*.043*Math.sin(t*6)+.018*Math.sin(5*t+phase*2)
   const [x,y]=point(t,radius,(.28-.19*reveal)*Math.sin(swirl))
   return (j?'L':'M')+x.toFixed(2)+' '+y.toFixed(2)
  }).join('')
  return <path key={i} d={path} fill="none" stroke={i===1||i===18?white:'url(#silk)'} opacity={i===1?.94:.4+.3*Math.cos(i*.34)**2} strokeWidth={Math.max(.68,m*(i===1?.0038:.00195))} strokeDasharray={i===1||i===18?m*.275+' '+m*.86:undefined} strokeDashoffset={-phase*m*.29}/>
 })
 const count=76+Math.round(20*Math.min(10,Math.max(1,p.信息密度)))
 const flecks=Array.from({length:count},(_,i)=>{
  const seed=(i*.61803398875)%1, t=seed*TAU+phase*(.18+i%6*.084)
  const spread=.16*Math.sin(i*43+flow)+(.41+seed*.36)*(pass+.48*top)*(i%2?1:-1)
  const [x,y,k]=point(t,1+spread,(.45+.22*top)*Math.cos(i+phase))
  return <circle key={i} cx={x} cy={y} r={Math.max(.44,m*k*(.0012+.00068*(i%4)+top*.003))} fill={i%3?a:white} opacity={.36+.57*seed}/>
 })
 const words=String(p.主文案||'').trim(), unit=Array.from(words).reduce((n,c)=>n+(/^[ -~]$/.test(c)?.59:1),0)
 const font=Math.min(p.主标题字号||m*.105,m*.57/Math.min(10,Math.max(1,unit)),m*.39/Math.ceil(Math.max(1,unit)/10))
 const env=getRemotionEnvironment()
 return <AbsoluteFill style={{overflow:'hidden',background:p.透明通道?'transparent':'radial-gradient(ellipse at 50% 48%, '+a+'20, transparent 72%), '+b}}>
  {d.listen&&env.isStudio&&!env.isRendering&&<Audio src={staticFile('listen.wav')}/>}
  <svg width={w} height={h} style={{position:'absolute',opacity:(.24+.76*opening)*(1-pass*.36)}}>
   <defs>
    <linearGradient id="silk" gradientTransform={'rotate('+phase*25+' .5 .5)'}>
     <stop offset="0" stopColor={white}/><stop offset=".18" stopColor={a}/>
     <stop offset=".44" stopColor={a} stopOpacity=".15"/><stop offset=".7" stopColor={a}/>
     <stop offset=".85" stopColor={white}/><stop offset="1" stopColor={a}/>
    </linearGradient>
   </defs>
   {paths}{flecks}
  </svg>
  <AbsoluteFill style={{alignItems:'center',justifyContent:'center',color:white,fontFamily:p.字体,textAlign:'center',opacity:reveal,transform:'scale('+(1+(1-reveal)*.26+bass*.02)+')'}}>
   {d.image&&<Img src={d.image} style={{width:m*.4,height:m*(words?.26:.46),objectFit:'contain',marginBottom:words?m*.03:0}}/>}
   {words&&<div style={{maxWidth:m*.61,fontSize:font,fontWeight:700,letterSpacing:unit<6?'.065em':0,lineHeight:1.14,overflowWrap:'anywhere',whiteSpace:'pre-line'}}>{words}</div>}
   {p.副标题&&<div style={{maxWidth:m*.56,fontSize:m*.03,marginTop:m*.025,overflowWrap:'anywhere'}}>{p.副标题}</div>}
  </AbsoluteFill>
 </AbsoluteFill>
}
