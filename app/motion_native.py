"""Launch an isolated Remotion Studio on demand and accept validated scene props."""
import motion_project as mp
import json, os, re, shutil, socket, subprocess, threading, time, uuid
from pathlib import Path
from motion_studio import sequence,templates,sizes

base=Path(__file__).resolve().parent
env=Path(os.environ.get('AICUT_REMOTION_HOME',base/'wip'/'remotion-env'))
guard=threading.Lock()
running={}


def editor(root,b):
    key=b['key']
    if not re.fullmatch('[a-f0-9]{32}',key):raise ValueError('项目编号无效')
    folder=env/key
    public=folder/'public'
    with guard:
        if b['op'] in ('motionRead','motionRestore'):
            file=folder/'input.json'
            if not file.exists():raise ValueError('请先打开 Remotion 工作台')
            ticket=json.loads(file.read_text('utf8'))['ticket']
            if not re.fullmatch('[a-f0-9]{32}',ticket):raise ValueError('回传编号错误')
            file=public/('return-'+ticket+'.json')
            if b['op']=='motionRestore' and not file.exists():file=folder/'input.json'
            if not file.is_file() or file.stat().st_size>128000:raise ValueError('请先在 Remotion 中点击回传至 Dir.studio')
            p=json.loads(file.read_text('utf8'))
            ratio=next((k for k,v in sizes.items() if v==(p['width'],p['height'])),None)
            if not ratio or p.get('ticket')!=ticket:raise ValueError('请检查画幅和回传版本')
            result=dict(ratio=ratio,transparent=p['transparent'],scenes=[dict(template=templates.index(x['模板']),text=x['主文案'],
                sub=x['副标题'],accent=x['强调色'],base=x['背景色'],ink=x['文字色'],move=x['动效'],frames=x['frames']) for x in p['scenes']])
            sequence(result)
            files=mp.sources(folder)
            return dict(result,sourceRev=mp.revision(files),code=mp.body(files),layers={k:v for k,v in files.items() if k not in ('Design.jsx','Bridge.jsx') and len(v)<=200000},media=[a['id'] for a in p.get('media',[])],files=list(files),folder=str(folder))
        props=sequence(b)
        props['ticket']=uuid.uuid4().hex
        cli=env/'node_modules/@remotion/cli/remotion-cli.js'
        import sys
        node=shutil.which('node') or Path(sys.executable).parent.parent/'node/bin/node.exe'
        if not cli.exists() or not Path(node).is_file():raise ValueError('独立 Studio 环境未安装')
        public.mkdir(parents=True,exist_ok=True)
        files=mp.prepare(folder,b,props,opening=True)
        mp.put(folder,files)
        (folder/'input.json').write_text(json.dumps(props,ensure_ascii=False),'utf8')

        shutil.copyfile(env/'package.json',folder/'package.json')
        item=running.get(key)
        if item and item[0].poll() is None:
            proc,port=item
        else:
            with socket.socket() as sock:
                sock.bind(('127.0.0.1',0))
                port=sock.getsockname()[1]
            with (folder/'studio.log').open('wb') as log:
                proc=subprocess.Popen([node,base/'motion-local.cjs',cli,'studio','index.jsx','--no-open','--port',str(port),'--ipv4'],
                    cwd=folder,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW,env=dict(os.environ,NO_COLOR='1'))
            running[key]=(proc,port)
        for _ in range(100):
            if proc.poll() is not None:break
            with socket.socket() as s:
                s.settimeout(.15)
                if s.connect_ex(('127.0.0.1',port))==0:return dict(url=f'http://127.0.0.1:{port}/Studio',sourceRev=mp.revision(files),folder=str(folder))
            time.sleep(.2)
        raise ValueError('Studio 启动失败，请检查隔离环境的 studio.log')
