const vm=require('vm'),fs=require('fs'),assert=require('assert')
const store={},dir='base/AIcutDirector/',root='E:/bound',p='D:\\new project\\外地.prproj',source='D:\\pic.jpg',key='b'.repeat(32),id='a'.repeat(32)
function File(f){
 this.fsName=f;this.exists=f in store;this.name=f.split('\\').pop();this.displayName=this.name
 this.open=m=>m==='w'||this.exists;this.read=()=>store[f];this.close=()=>{};this.write=v=>store[f]=v;this.remove=()=>delete store[f]
}
function Folder(){this.exists=true}
Folder.userData={fsName:'base'}
function Time(){Object.defineProperty(this,'ticks',{get:()=>String(Math.round(this.seconds*254016000000))})}
const item={nodeId:'img1',isOffline:()=>false,getMediaPath:()=>source,getInPoint:()=>({ticks:0}),getOutPoint:()=>({ticks:1}),setOutPoint(){},setInPoint(){}}
const lane=()=>({isLocked(){return !!this.locked},setLocked(n){this.locked=n},clips:{numItems:0},overwriteClip(media,t){this.clips={numItems:1,0:{projectItem:media,nodeId:1,start:{seconds:+t/254016000000},end:{seconds:2},name:"图像 'A' (1)!",inPoint:{seconds:0}}}}})
const v=lane(),a=lane()
let seq={name:'新序列',sequenceID:'seq',timebase:8467200000,videoTracks:{numTracks:1,0:v},audioTracks:{numTracks:1,0:a},frameSizeHorizontal:1920,frameSizeVertical:1080,getPlayerPosition:()=>({seconds:0})}
const project={path:p,activeSequence:seq,rootItem:{findItemsMatchingMediaPath:()=>[item]}}
const env={File,Folder,Time,app:{project,version:'25'}}
store[p]='';store[source]='';store[dir+'root.txt']=root
vm.runInNewContext(fs.readFileSync('cep/bridge.jsx','utf8'),env)
function request(cmd,body='',target=p,sid='seq'){
 store[dir+'request.txt']=[id,cmd,Date.now(),key,target,sid].join('\n')
 store[root+'/jobs/'+key+'.tsv']=body
 env.aiCutTick()
 return store[dir+id+'.txt']
}
const body=['PROJECT\t'+p,'seq','8467200000 1920x1080','SNAP\t','SOURCE','FULL\tV1','V1\t0\t60\t'+source+'\t0\tstill'].join('\n')
assert(request('timeline-read').includes('TIMELINE2'))
assert(request('timeline-write',body,'E:/wrong.prproj').startsWith('ERROR'))
assert(request('timeline-write',body,p,'other').startsWith('ERROR'))
assert(!v.clips.numItems)
const result=request('timeline-write',body)
assert(result.includes('\nV1\t0\t2'),result)
assert(request('timeline-write',body).startsWith('ERROR'))
assert(store[dir+'active.tsv'].includes('seq'))
console.log('CEP simulated project, sequence, 30fps still overwrite, stale snapshot OK')

// Exercise the existing additive, single-file V1 path with a snapshot and zero audio.
const next='D:\\S01_animation.mp4'
store[next]=''
const silent={...item,nodeId:'movie',getMediaPath:()=>next}
project.rootItem.findItemsMatchingMediaPath=f=>f===next?[silent]:[item]
const snap=encodeURIComponent(result.slice(result.indexOf('\n')))
const single=['PROJECT\t'+p,'seq','8467200000 1920x1080','SNAP\t'+snap,'V1\t0\t60\t'+next].join('\n')
const readback=request('timeline-write',single)
assert(readback.includes(next)&&!a.clips.numItems,readback)
assert(request('timeline-write',single).startsWith('ERROR'))
console.log('CEP single V1 movie overwrite and stale retry OK')

const orig={...silent,name:'orig.mp4',createSubClip(name,start,end,hard,video,audio){
 assert.deepStrictEqual([hard,video,audio],[0,1,0])
 return {...silent,nodeId:'videoOnly',name}
}}
project.rootItem.findItemsMatchingMediaPath=()=>[{...silent,name:'AC 1 orig.mp4'},orig]
const overwrite=v.overwriteClip
v.overwriteClip=function(m,t){assert(a.isLocked());overwrite.call(this,m,t)}
const vid=body.replace(source,next).replace('still','video').replace('SNAP\t','SNAP\t'+encodeURIComponent(readback.slice(readback.indexOf('\n'))))
const applied=request('timeline-write',vid)
assert(applied.includes('VONLY1')&&applied.includes('\nV1\t0\t2')&&!a.clips.numItems&&!a.isLocked(),applied)
console.log('PASS source V1 video-only, audio protection and restore')

// Paired native cut: audio-only and video-only subclips use the original media.
const srcItem={...silent,name:'native.mp4',createSubClip(name,start,end,hard,video,audio){
 assert.strictEqual(+start,254016000000)
 assert.strictEqual(+end,3*254016000000)
 assert.strictEqual(video+audio,1)
 return {...silent,nodeId:video?'nv':'na',name,getAudioChannelMapping:()=>({audioClipsNumber:1})}
}}
project.rootItem.findItemsMatchingMediaPath=()=>[srcItem]
a.overwriteClip=function(m,t){assert(v.isLocked()&&!a.isLocked());assert.strictEqual(m.nodeId,'na');overwrite.call(this,m,t)}
const jobBody=['PROJECT\t'+p,'seq','8467200000 1920x1080','SNAP\t'+encodeURIComponent(applied.slice(applied.indexOf('\n'))),'NATIVE1','FULL\tV1','WITH_A1','V1\t0\t60\t'+next+'\t30\tvideo','A1\t0\t60\t'+next+'\t254016000000\taudio'].join('\n')
const two=request('timeline-write',jobBody)
assert(two.includes('NATIVE1')&&two.includes('A1\t0\t2')&&!v.isLocked()&&!a.isLocked(),two)
assert(request('timeline-write',jobBody).startsWith('ERROR'))
console.log('PASS native dual-track source offsets and lock restore')

project.sequences={0:seq,numSequences:1}
project.openSequence=()=>project.activeSequence=project.sequences[1]
seq.clone=()=>{
 const duplicate=l=>{const t=lane();t.clips={numItems:1,0:{...l.clips[0],components:{numItems:0}}};return {numTracks:1,0:t}}
 project.sequences[1]={...seq,sequenceID:'new',videoTracks:duplicate(v),audioTracks:duplicate(a),getSettings:()=>({}),setSettings(z){this.frameSizeHorizontal=z.videoFrameWidth;this.frameSizeVertical=z.videoFrameHeight}}
 project.sequences.numSequences++
}
const branchJob=['PROJECT\t'+p,'seq','8467200000 1920x1080','SNAP\t'+encodeURIComponent(two.slice(two.indexOf('\n'))),'VARIANT1\t1080\t1920\tcopy\t0\t30\t60'].join('\n')
assert(request('timeline-write',branchJob.replace('SNAP','STALE')).startsWith('ERROR'))
assert.equal(project.sequences.numSequences,1)
const variant=request('timeline-write',branchJob)
assert(variant.startsWith('VARIANT1\tnew'),variant)
assert.equal(project.activeSequence.frameSizeHorizontal,1080)
assert.equal(project.activeSequence.audioTracks[0].clips[0].end.seconds,1)
assert.equal(seq.frameSizeHorizontal,1920)
assert.equal(seq.audioTracks[0].clips[0].end.seconds,2)
assert(request('timeline-write',branchJob).startsWith('ERROR'))
console.log('PASS cloned variant, audio/video trim, source protection, stale job')
