"""Offline helpers for the currently open production draft."""
import sys, shutil, json, subprocess, os, argparse, math
from pathlib import Path
from director import table, require

def encoder():
    exe=os.getenv('AI_CUT_FFMPEG') or shutil.which('ffmpeg')
    if exe: return exe
    tools=Path(__file__).resolve().parents[2]/'.director-tools'/'imageio_ffmpeg'/'binaries'
    installed=next(tools.glob('ffmpeg-*.exe'),None)
    if installed:return str(installed)
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()
def run(*args,cwd=None):
    subprocess.run([encoder(),'-hide_banner','-loglevel','error','-nostdin','-n',*map(str,args)],check=True,cwd=cwd)
def stamp(t):
    h,m=divmod(round(float(t)*1000),3600000)
    m,s=divmod(m,60000)
    return f'{h:02}:{m:02}:{s//1000:02},{s%1000:03}'
def preview(dest,clips,voice,vertical):
    # Decode one input at a time. A single encoder reads all frames via pipes.
    # Decoded frames never touch disk, even for mixed formats or long paths.
    require(not dest.exists(),'预览文件已存在，请使用新草稿')
    require(not voice or voice.is_file(),'指定的音频文件不可用')
    w,h=(540,960) if vertical else (960,540)
    vf=f'scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p'
    exe=[encoder(),'-hide_banner','-loglevel','error','-nostdin','-n']
    consume=exe+['-f','rawvideo','-pixel_format','yuv420p','-video_size',f'{w}x{h}','-framerate','30','-i','pipe:0']
    if voice:consume+=['-i',str(voice.resolve()),'-map','0:v:0','-map','1:a:0','-c:a','aac']
    consume+=['-c:v','libx264','-preset','veryfast',str(dest)]
    with subprocess.Popen(consume,stdin=subprocess.PIPE) as sink:
        cursor=0
        for path,start,end in clips:
            count=round(end*30)-cursor
            require(count>0,'片段短于预览帧，保留原清单')
            cursor+=count
            decode=exe+['-ss',str(start),'-i',str(path),'-an','-vf',vf,'-frames:v',str(count),'-f','rawvideo','pipe:1']
            with subprocess.Popen(decode,stdout=subprocess.PIPE) as src:
                total=0
                while chunk:=src.stdout.read(256*1024):
                    total+=len(chunk)
                    sink.stdin.write(chunk)
                require(src.wait()==0 and total==count*w*h*3//2,f'预览未完成，请检查片段长度 {path.name}')
        sink.stdin.close()
        require(sink.wait()==0,'预览编码失败')
    run('-xerror','-i',dest,'-f','null','-')
    print(dest)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('project',type=Path)
    ap.add_argument('job',choices=['frames','rough','srt'])
    ap.add_argument('--source',type=Path)
    ap.add_argument('--times',type=float,nargs='+')
    ap.add_argument('--voice',type=Path)
    ap.add_argument('--preview',action='store_true',help='仅粗剪时显式导出单一 V1 预览，默认打印多轨原路径清单')
    ap.add_argument('--vertical',action='store_true')
    a=ap.parse_args()
    root=a.project.resolve()
    s=json.loads((root/'director.json').read_text(encoding='utf8'))
    require(s['state']=='draft' and s['stage']==dict(frames=3,rough=5,srt=8)[a.job],'当前阶段不可执行该任务')
    d=root/s['version']
    if a.job=='frames':
        require(a.source and a.source.is_file() and a.times,'指定本地媒体及秒数')
        import hashlib
        name=a.source.stem+'-'+hashlib.sha256(str(a.source.resolve()).encode()).hexdigest()[:8]
        for t in a.times:
            require(t>=0 and math.isfinite(t),'无效时间')
            dest=d/f'{name}-{t:.3f}.jpg'
            run('-ss',t,'-i',a.source.resolve(),'-frames:v','1','-vf','scale=640:-2',dest)
            require(dest.is_file(),'该时间未取到帧')
            print(dest)
        return
    rows=table(d/'清单.csv')
    if a.job=='rough':
        require(rows,'没有可用行')
        if not a.preview:
            # The CSV is authoritative. No extra project file, FFmpeg or media copy.
            for row in rows:
                if row['文件']:require(Path(row['文件']).is_absolute(),'素材应填写本地绝对路径')
            print(json.dumps(dict(schema=1,preview=False,tracks=rows),ensure_ascii=False))
            return
        rows=[r for r in rows if r['轨道']=='V1']
    require(rows,'没有可用行')
    prev=0
    out=[]
    for i,r in enumerate(rows,1):
        start,end=float(r['开始秒']),float(r['结束秒'])
        require(math.isfinite(end) and prev<=start<end,'时间重叠或无效')
        if a.job=='srt':
            require(r['字幕'].strip() and round(start*1000)<round(end*1000),'空字幕或持续时间太短')
            out.append(f"{i}\n{stamp(start)} --> {stamp(end)}\n{r['字幕'].strip()}\n\n")
        else:
            path=Path(r['文件'])
            left,right=float(r['源入秒']),float(r['源出秒'])
            require(path.is_absolute() and path.is_file() and 0<=left<right and abs(start-prev)<.001 and abs(right-left-end+start)<.001,'V1 需要连续、等速的本地视频绝对路径和时间')
            out.append((path,left,end))
        prev=end
    if a.job=='srt':
        with (d/'字幕.srt').open('x',encoding='utf-8-sig') as f: f.writelines(out)
        return
    preview(d/('V1旁白预览.mp4' if a.voice else 'V1画面预览.mp4'),out,a.voice,a.vertical)
if __name__=='__main__': main()
