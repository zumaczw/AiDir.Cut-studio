"""Render fixed scenes or an explicitly approved local project snapshot."""
import json, os, re, shutil, subprocess, tempfile, uuid
from pathlib import Path

templates = '品牌标题 数字增长 人物名条 数据柱图 流程节点 产品卖点 章节开场 光环标志 节拍波形 划屏转场'.split()
sizes = {'16:9': (1920,1080), '9:16': (1080,1920), '1:1': (1080,1080), '2:1': (1920,960)}


def recipe(data):
    index=data.get('template')
    if type(index)!=int or not 0<=index<len(templates):
        raise ValueError('请选择模板')
    move=data.get('move','自动')
    ratio=data.get('ratio','16:9')
    frames=data.get('frames')
    if move not in ('自动','上浮','滑入','弹入','淡入') or ratio not in sizes:
        raise ValueError('请选择动效和画幅')
    if type(frames)!=int or not 15<=frames<=450:
        raise ValueError('时长应在 0.5 至 15 秒之间')
    title=str(data.get('text','')).strip()
    sub=str(data.get('sub','')).strip()
    if (not title and index!=9) or len(title)>160 or len(sub)>48:
        raise ValueError('请核对主文案与副标题长度')
    if index==1 and not re.search(r'\d+',title):
        raise ValueError('数字增长需要数字')
    if index in (3,4):
        rows=re.split(r'→|\n',title)
        if not 2<=len(rows)<=6 or not all(row.strip() for row in rows):
            raise ValueError('请分行填写 2 至 6 项')
        if index==3 and any(not re.search(r'\d+',row) for row in rows):
            raise ValueError('柱图每行都需要数值')
    colors=[data.get(k,'') for k in ('accent','base','ink')]
    if not all(re.fullmatch('#[a-fA-F0-9]{6}',x) for x in colors):
        raise ValueError('颜色格式无效')
    width,height=sizes[ratio]
    return dict(模板=templates[index],主文案=title,副标题=sub,强调色=colors[0],背景色=colors[1],文字色=colors[2],
                动效=move,width=width,height=height,frames=frames)


def sequence(data):
    rows=data.get('scenes',[data])
    if not isinstance(rows,list) or not 1<=len(rows)<=12:raise ValueError('请选择 1 至 12 个场景')
    scenes=[recipe(dict(x,ratio=data.get('ratio','16:9'))) for x in rows]
    return dict(scenes=scenes,width=scenes[0]['width'],height=scenes[0]['height'],
                frames=sum(x['frames'] for x in scenes),transparent=data.get('transparent') is True)


def render(root,data):
    key=data['key']
    if not re.fullmatch('[a-f0-9]{32}',key):raise ValueError('项目无效')
    props=sequence(data)
    return render_snapshot(root, key, props, data=data)


def render_snapshot(root, key, props, data=None, snapshot_from=None):
    data = data or {}
    home=Path(os.environ.get('AICUT_REMOTION_HOME',str(Path.home()/'AiDir-Remotion')))
    browser=next((home/'node_modules/.remotion').rglob('chrome-headless-shell.exe'),None)
    node=shutil.which('node')
    if not node:
        import sys
        path=Path(sys.executable).parent.parent/'node/bin/node.exe'
        if path.is_file():node=str(path)
    if not browser or not node or not (home/'node_modules/@remotion/renderer').is_dir():
        raise ValueError('本机缺少 Node、Remotion 或无头浏览器，请检查 AICUT_REMOTION_HOME')
    target=root/'.stories'/'.aicut'/key/'generated'/'remotion'/uuid.uuid4().hex
    target.mkdir(parents=True)
    out=target/('Remotion-'+props['scenes'][0]['模板']+('.mov' if props['transparent'] else '.mp4'))
    entry=[]
    if data.get('sourceRev') or data.get('code'):
        import motion_native as native,motion_project as mp
        with native.guard:files=mp.prepare(native.env/key,data,props)
        snapshot=target/'source'
        mp.put(snapshot,files)
        props['ticket']=target.name
        (snapshot/'input.json').write_text(json.dumps(props),'utf8')
        entry=[snapshot/'index.jsx']
        home=native.env
    if snapshot_from:
        import motion_native as native

        snapshot = target / "source"
        snapshot.mkdir()
        for name in (
            "index.jsx",
            "Design.jsx",
            "format.json",
            "params.json",
            "commercial.json",
            "linked.json",
            "studio.json",
            "refine.json",
            "source-row.json",
        ):
            if (snapshot_from / name).is_file():
                shutil.copyfile(snapshot_from / name, snapshot / name)
        entry = [snapshot / "index.jsx", "Film"]
        home = native.env
    spec=target/'recipe.json'
    spec.write_text(json.dumps(props,ensure_ascii=False),'utf8')
    with tempfile.TemporaryDirectory(dir=target) as work:
        (Path(work)/'empty').mkdir()
        result=subprocess.run([node,Path(__file__).with_name('motion-render.cjs'),spec,out,work,browser,*entry],
            cwd=home,capture_output=True,timeout=1200,creationflags=subprocess.CREATE_NO_WINDOW,
            env=dict(os.environ,TEMP=work,TMP=work))
        if result.returncode or not out.is_file():
            raise ValueError('Remotion 渲染失败 '+result.stderr.decode('utf8','replace')[:300])
    from auto6 import studio
    probe=__import__('pathlib').Path(__import__('shutil').which('ffprobe') or 'ffprobe.exe')
    result=json.loads(subprocess.check_output([probe,'-v','error','-select_streams','v:0','-show_streams','-of','json',out],timeout=20))['streams'][0]
    if int(result['nb_frames'])!=props['frames'] or any(result[k]!=props[k] for k in ('width','height')):
        raise ValueError('渲染尺寸或帧数不匹配')
    if props['transparent']:
        if not result['pix_fmt'].startswith('yuva'):raise ValueError('未检测到透明通道')
        from preview8 import ff
        subprocess.run([ff,'-v','error','-i',out,'-filter_complex',
            'color=c=0x394659:s=%dx%d:r=30[bg];[bg][0:v]overlay=shortest=1,format=yuv420p'%(props['width'],props['height']),
            '-an','-c:v','libx264','-preset','veryfast',target/'preview.mp4'],check=True,timeout=300,creationflags=subprocess.CREATE_NO_WINDOW)
    return out
