const path=require('node:path'), fs=require('node:fs')
const local=require('node:module').createRequire(path.resolve('package.json'))
const {bundle}=local('@remotion/bundler')
const {selectComposition,renderMedia}=local('@remotion/renderer')
async function render(){
 const [recipe,out,work,browserExecutable]=process.argv.slice(2)
 const inputProps=JSON.parse(fs.readFileSync(recipe,'utf8'))
 const serveUrl=await bundle({entryPoint:process.argv[6]||path.join(__dirname,'motion-scene.jsx'),
   outDir:path.join(work,'dist'),publicDir:path.join(work,'empty'),enableCaching:false,
   webpackOverride:config=>({...config,resolve:{...config.resolve,modules:[path.resolve('node_modules'),'node_modules']}})})
 const config={serveUrl,inputProps,browserExecutable}
 const composition=await selectComposition({...config,id:process.argv[7]||'Studio'})
 await renderMedia({...config,composition,...(inputProps.transparent?{codec:'prores',proResProfile:'4444',pixelFormat:'yuva444p10le',imageFormat:'png'}:{codec:'h264'}),muted:true,outputLocation:out,concurrency:2})
}
render().catch(e=>{console.error(e);process.exitCode=1})
