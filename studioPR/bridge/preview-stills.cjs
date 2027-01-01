// Render three stills only. No movie, browser launch UI, audio or project write.
const path=require('path'),fs=require('fs')
const req=require('module').createRequire(path.resolve('package.json'))
async function run(){
 const {bundle}=req('@remotion/bundler'),{selectComposition,renderStill}=req('@remotion/renderer')
 const dir=process.argv[2], serveUrl=await bundle({entryPoint:path.resolve('index.jsx'),publicDir:path.resolve('public'),enableCaching:false,outDir:path.join(dir,'bundle')})
 process.chdir(process.argv[3])
 const composition=await selectComposition({serveUrl,id:'Film',timeoutInMilliseconds:15000})
 const {width,height,durationInFrames:n,fps}=composition
 const frames=[...new Set([.16,.53,.86].map(t=>Math.round(t*(n-1))))]
 for(const frame of frames){
  await renderStill({serveUrl,composition,frame,output:path.join(dir,frame+'.png'),imageFormat:'png',scale:Math.min(1,640/Math.max(width,height)),timeoutInMilliseconds:15000})
 }
 fs.writeFileSync(path.join(dir,'samples.json'),JSON.stringify({frames,fps}))
}
run().catch(e=>{console.error(e.message);process.exitCode=1})
