import React from 'react'
import {useCurrentFrame,useVideoConfig,AbsoluteFill,Img,OffthreadVideo} from 'remotion'
import Design from './Design'
const Assets=React.createContext([])
export function Media({index=0,style}){
 const frame=useCurrentFrame()
 const item=React.useContext(Assets)[index]
 if(!item)throw Error('缺少关联素材 '+index)
 const props={src:item.url,style:{width:'100%',height:'100%',objectFit:'cover',...style}}
 return <Img {...props} src={item.type==='image'?item.url:item.url+'?frame='+Math.min(frame,Math.max(0,Math.floor(item.duration*30)-2))}/>
}
export default function Bridge(p){
 const frame=useCurrentFrame(),{width,height,durationInFrames}=useVideoConfig()
 if(!p.custom)return p.children
 return <Assets.Provider value={p.media}><AbsoluteFill style={{background:p.transparent?'transparent':p.scenes[0].背景色}}>
 <Design {...(p.axes||{})} params={p.axes||{}} frame={frame} frames={durationInFrames} width={width} height={height} title={p.scenes[0].主文案} subtitle={p.scenes[0].副标题} transparent={p.transparent}/>
 </AbsoluteFill></Assets.Provider>
}
