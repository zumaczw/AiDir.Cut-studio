"""Windows x64. All state belongs to the selected installation."""
import concurrent.futures as cf
import hashlib, json, os, shutil, subprocess as sp, sys, time, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
T = Path(os.environ["AIDIR_TOOLS"])
cache = T / "cache"
voice = T / "voice"
uv = T / "bin/uv.exe"
vpy = voice / "qwen/Scripts/python.exe"
rev = '3f87518e904a35cced3f25f9ecba77b8960d1958'
chunk = 16 * 1024 * 1024
def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def fetch(row):
    name,size,sha,url = row
    dst = T / name
    dst.parent.mkdir(parents=True,exist_ok=True)
    if dst.is_file() and dst.stat().st_size == size and digest(dst)==sha:
        print('Verified',name,flush=True)
        return dst
    sources=[url]
    if '/qwen/' in name and name.endswith('.safetensors'):
        sources.insert(0,'https://modelscope.cn/models/Qwen/Qwen3-TTS-12Hz-1.7B-Base/resolve/master/'+name.split('/qwen/')[1])
    if 'download-r2.pytorch.org' in url:
        sources.insert(0,url.replace('download-r2.pytorch.org/whl','mirrors.sjtug.sjtu.edu.cn/pytorch-wheels'))
        sources.append(url.replace('download-r2','download'))
    parts=cache/sha
    parts.mkdir(exist_ok=True)
    def download(i):
        end=min(i+chunk,size)
        f=parts/str(i)
        if f.is_file() and f.stat().st_size==end-i:
            return f
        tmp=f.with_suffix('.partial')
        for attempt in range(6):
            cmd=['curl.exe','-fsSL','--proto','=https','--connect-timeout','20','--max-time','300','--speed-limit','4096','--speed-time','55']
            saved=tmp.stat().st_size if tmp.exists() and size>chunk else 0
            if saved>=end-i:
                saved=0
            piece=tmp.with_suffix('.next')
            piece.unlink(missing_ok=True)
            if size>chunk:
                cmd+=['--range',f'{i+saved}-{end-1}','--max-filesize',str(end-i-saved)]
            # Only use a partial response if the server honored the range request.
            res=sp.run(cmd+['-w','%{http_code}','-o',piece,sources[attempt%len(sources)]],stdout=sp.PIPE)
            valid = res.stdout==b'206' if size>chunk else res.stdout in (b'200',b'206')
            if valid and piece.exists() and 0<piece.stat().st_size<=end-i-saved:
                if saved:
                    with tmp.open('ab') as w, piece.open('rb') as r: shutil.copyfileobj(r,w)
                    piece.unlink()
                else: piece.replace(tmp)
            if valid and tmp.exists() and tmp.stat().st_size==end-i:
                tmp.replace(f)
                return f
            print('Retry',name,'part',i//chunk,'attempt',attempt+1,flush=True)
            time.sleep(2**attempt)
        raise RuntimeError(f'{name}: failed at {i}, retry Install.ps1')
    print('Downloading',name,size,'bytes',flush=True)
    out=dst.with_suffix(dst.suffix+'.partial')
    with cf.ThreadPoolExecutor(5 if size>2_000_000_000 else 4) as pool, out.open('wb') as w:
        for j,p in enumerate(pool.map(download,range(0,size,chunk))):
            with p.open('rb') as f: shutil.copyfileobj(f,w)
            if j%8==7: print(name, min(100,(j+1)*chunk*100//size),'%',flush=True)
    if digest(out)!=sha:
        for i in range(0,size,chunk): (parts/str(i)).unlink(missing_ok=True)
        raise RuntimeError('SHA256 mismatch: '+name)
    out.replace(dst)
    for i in range(0,size,chunk): (parts/str(i)).unlink(missing_ok=True)
    print('Verified',name,flush=True)
    return dst

def install_bridge(target):
        source=ROOT/'bridge22'
        manifest=json.loads((ROOT/'bridge22.sha256.json').read_text('utf8'))
        for name,expected in manifest.items():
            src=source/name
            out=target/name
            if not src.resolve().is_relative_to(source.resolve()) or not out.resolve().is_relative_to(target.resolve()):
                raise ValueError(name)
            if digest(src)!=expected:raise ValueError('Bridge checksum mismatch: '+name)
        for name in manifest:
            out=target/name
            out.parent.mkdir(parents=True,exist_ok=True)
            tmp=out.with_suffix(out.suffix+'.partial')
            shutil.copyfile(source/name,tmp)
            tmp.replace(out)

def unpack(row,prefix,target):
    z=fetch(row)
    with zipfile.ZipFile(z) as archive:
        for x in archive.infolist():
            if not x.filename.startswith(prefix) or x.is_dir(): continue
            out=target/x.filename[len(prefix):]
            if not out.resolve().is_relative_to(target.resolve()): raise ValueError(x.filename)
            out.parent.mkdir(parents=True,exist_ok=True)
            tmp=out.with_suffix(out.suffix+'.partial')
            with archive.open(x) as f,tmp.open('wb') as w: shutil.copyfileobj(f,w)
            tmp.replace(out)

def common():
    install_bridge(T/'shared/bridge')
    assert (T/'shared/bridge/direct.py').is_file()
    unpack(['cache/ffmpeg.zip',91169531,'8d5fbaf2d28fcc72e8d2c22628977cf8863641592c9ec15358290490f9195b9e',
            'https://files.pythonhosted.org/packages/00/ba/b3b0bc096cf3662a7a771976145d060e6fdc5d51360d18adfc918ebdd017/ffmpeg_binaries-1.1.0-py3-none-win_amd64.whl'],
           'ffmpeg/binaries/bin/',T/'bin')
    for tool in ('ffmpeg','ffprobe'):
        print(sp.check_output([T/'bin'/(tool+'.exe'),'-version']).splitlines()[0],flush=True)
    unpack(['cache/vosk.zip',1358736686,'7f5580bf7ca3d9e8ce8be68337378950ed78ef974df7a7d4ead8dbe32bec2fa1',
            'https://alphacephei.com/vosk/models/vosk-model-cn-0.22.zip'],
           'vosk-model-cn-0.22/',T/'speech/vosk-model-cn-0.22')

def install(py,*args):
    sp.run([uv,'--no-config','pip','install','--python',py,*args],check=True)

def torch_setup(device):
    if device=='auto':
        try:
            driver=sp.check_output(['nvidia-smi','--query-gpu=driver_version','--format=csv,noheader'],timeout=8)
            device='cu128' if int(driver.split(b'.')[0])>=572 else 'cpu'
        except (OSError,ValueError,sp.SubprocessError): device='cpu'
    print('Torch:',device,flush=True)
    if not vpy.is_file(): sp.run([uv,'--no-config','venv','--python',sys.executable,vpy.parents[1]],check=True)
    variants={
      'cu128':[(3461384651,'0ad925202387f4e7314302a1b4f8860fa824357f9b1466d7992bf276370ebcff'),(4673203,'cce3a60cd9a97f7360c8f95504ac349311fb7d6b9b826135936764f4de5f782d')],
      'cpu':[(619352539,'2be20b2c05a0cce10430cc25f32b689259640d273232b2de357c35729132256d'),(2495725,'9b302192b570657c1cc787a4d487ae4bbb7f2aab1c01b1fcc46757e7f86f391e')]}
    wheels=[]
    for pkg,(size,sha) in zip(('torch','torchaudio'),variants[device]):
        name=f'{pkg}-2.8.0+{device}-cp312-cp312-win_amd64.whl'
        url='https://download-r2.pytorch.org/whl/'+device+'/'+name.replace('+','%2B')
        wheels.append(fetch(('cache/'+name,size,sha,url)))
    install(vpy,*wheels,'qwen-tts==0.1.1','numpy==2.2.6','transformers==4.57.3','accelerate==1.12.0','soundfile','onnxruntime')
    shutil.copyfile(ROOT/'qwen.json',voice/'manifest.json')

def motion():
    node=T/'node'
    home=T/'remotion'
    home.mkdir(exist_ok=True)
    if not (node/'node.exe').exists() or not (node/'node_modules/npm/bin/npm-cli.js').exists():
        unpack(['cache/node.zip',35556852,'c97fa376d2becdc8863fcd3ca2dd9a83a9f3468ee7ccf7a6d076ec66a645c77a',
                'https://nodejs.org/dist/v22.22.0/node-v22.22.0-win-x64.zip'],
                'node-v22.22.0-win-x64/',node)
    exe=node/'node.exe'
    npm=node/'node_modules/npm/bin/npm-cli.js'
    cli=home/'node_modules/@remotion/cli/remotion-cli.js'
    env=dict(os.environ,PATH=str(node)+os.pathsep+os.environ['PATH'],npm_config_cache=str(cache/'npm'),REMOTION_DISABLE_TELEMETRY='1')
    lock=ROOT/'motion/package-lock.json'
    marker=home/'.runtime-version'
    if not cli.exists() or not marker.exists() or marker.read_text()!=digest(lock):
        for f in ('package.json','package-lock.json'):
            shutil.copyfile(ROOT/'motion'/f,home/f)
        sp.run([exe,npm,'ci','--ignore-scripts','--no-audit','--no-fund','--registry=https://registry.npmjs.org'],cwd=home,env=env,check=True,timeout=1500)
        marker.write_text(digest(lock))
    sp.run([exe,cli,'browser','ensure'],cwd=home,env=env,check=True,timeout=900)
    browser=next((home/'node_modules/.remotion').rglob('chrome-headless-shell.exe'))
    sp.run([browser,'--version'],cwd=home,env=env,check=True,timeout=30,creationflags=sp.CREATE_NO_WINDOW)
    print('Remotion OK',flush=True)

def check():
    sys.path.insert(0,str(ROOT/'app'))
    import auto6,visual,voice_suite,writer,desk_runtime
    import numpy as np
    text=visual.words(visual.w,['风景'])
    image=visual.infer(visual.w,'vision',{'pixel_values':np.zeros((1,3,224,224),np.float32)})
    assert text.shape==image.shape and np.isfinite(text@image.T).all()
    print('Chinese CLIP OK',text.shape,flush=True)
    import mediapipe as mp
    v=mp.tasks.vision
    opts=v.PoseLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_buffer=(T/'pose_landmarker_lite.task').read_bytes()))
    with v.PoseLandmarker.create_from_options(opts) as det:
        det.detect(mp.Image(image_format=mp.ImageFormat.SRGB,data=np.zeros((128,128,3),np.uint8)))
    print('Pose OK',flush=True)
    import vosk
    os.chdir(T/'speech')
    vosk.SetLogLevel(-1)
    m=vosk.Model('vosk-model-cn-0.22')
    decoder=vosk.KaldiRecognizer(m,16000)
    decoder.AcceptWaveform(bytes(32000))
    print('Vosk OK',decoder.FinalResult(),flush=True)
    del decoder,m
    voice_suite.probe('qwen')
    status=desk_runtime.model_inventory()
    if len(status['models'])!=4 or not all(i['ready'] for i in status['models']): raise RuntimeError(status)
    import tempfile
    with tempfile.TemporaryDirectory(dir=T/'tmp') as folder:
        sample=Path(folder)/'probe.mp4'
        sp.run([T/'bin/ffmpeg.exe','-v','error','-f','lavfi','-i','color=blue:s=320x180:r=30','-frames:v','15','-c:v','libx264',sample],check=True)
        info=json.loads(sp.check_output([T/'bin/ffprobe.exe','-v','error','-show_streams','-of','json',sample]))
        if info['streams'][0]['nb_frames']!='15': raise RuntimeError('frame test failed')
    print('All models and FFprobe verified',flush=True)
    (T/'health.json').write_text(json.dumps(status),encoding='utf8')

if __name__=='__main__':
    jobs=sorted(json.loads((ROOT/'models.json').read_text()),key=lambda x:-x[1])
    with cf.ThreadPoolExecutor(6) as ex:
        tasks=[ex.submit(torch_setup,sys.argv[1]),ex.submit(common),ex.submit(install,sys.executable,'-r',ROOT/'requirements.txt')]
        tasks.extend(ex.submit(fetch,item) for item in jobs)
        for f in cf.as_completed(tasks):
            try: f.result()
            except Exception as exc:
                print('Failed component:',str(exc),flush=True)
                raise
    motion()
    check()

