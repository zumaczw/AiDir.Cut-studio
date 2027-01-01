import React from 'react'
import {AbsoluteFill,Img,useCurrentFrame,useVideoConfig} from 'remotion'
const scene=__DATA__
export default function Design(p){
 const frame=useCurrentFrame(),{width,height,durationInFrames:n}=useVideoConfig()
 const t=Math.min(1,frame/Math.max(1,n-1)*p.动画速度)
 return <AbsoluteFill style={{overflow:'hidden',fontFamily:p.字体}}>
 {scene.layers.map((base,i)=>{
 const a={...base}
 for(const k of ['x','y','u','v','start','end','color'])a[k]=p['层'+String(i+1).padStart(2,'0')+'_'+k]??a[k]
 if(t<a.start||t>a.end)return null
 if(!/^#[0-9a-f]{6}$/i.test(a.color))a.color='#ffffff'
 const r=(t-a.start)/Math.max(.001,a.end-a.start)
 const q=a.ease==='linear'?r:a.ease==='snap'?1-Math.pow(1-r,4)*Math.cos(6*r):r*r*(3-2*r)
 const strength=Math.min(1.5,Math.max(.2,(p.运动强度||5)/5))
 const x=a.x+(a.u-a.x)*q,y=a.y+(a.v-a.y)*q-strength*(a.ease==='arc'?Math.sin(r*Math.PI)*12:0)
 const type=a.kind,txt=type==='title'?p.主文案:p.副标题
 const size=Math.min(height*a.h/125,width*a.w/105/Math.max(1,...txt.split('\n').map(s=>s.length)))
 const style={position:'absolute',left:x+'%',top:y+'%',width:a.w+'%',height:a.h+'%',display:'grid',placeItems:'center',color:/^#[0-9a-f]{6}$/i.test(a.color)?a.color:'#ffffff',opacity:a.alpha*Math.min(1,r*10,a.end>=1?1:10*(1-r)),transform:'translate(-50%,-50%) rotate('+a.turn*q*strength+'deg) scale('+Math.max(.01,a.scale+(1-a.scale)*q)+')'}
 return <div key={i} style={style}>
 {type==='asset'?<Img src={scene.image} style={{position:'absolute',width:'100%',height:'100%',objectFit:'contain'}}/>:
 type==='title'||type==='sub'?<div style={{fontSize:type==='title'&&p.主标题字号?p.主标题字号:size,fontWeight:type==='title'?750:450,textAlign:'center',whiteSpace:'pre'}}>{txt}</div>:
 <svg width="100%" height="100%" viewBox="0 0 100 100" preserveAspectRatio="none" fill={a.color}>
 {type==='rect'?<rect width="100" height="100"/>:type==='ring'||type==='ellipse'?<ellipse cx="50" cy="50" rx="48" ry="48" fill={type==='ring'?'none':a.color} stroke={a.color} strokeWidth="2"/>:type==='line'?<path d={a.d} stroke={a.color} strokeWidth="2" strokeLinecap="round" pathLength="1" strokeDasharray="1" strokeDashoffset={1-Math.min(1,r*2)} fill="none"/>:<path d={a.d}/>}
 </svg>}</div>
 })}
 </AbsoluteFill>
}
