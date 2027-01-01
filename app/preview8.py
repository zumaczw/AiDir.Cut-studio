"""Local check render for 30 fps studio drafts, separate from native export."""
import sys,json,subprocess
from pathlib import Path
base=Path(__file__).resolve().parent
ff=Path(__import__('imageio_ffmpeg').get_ffmpeg_exe())
def render(src,out):
 d=json.loads((Path(src)/'draft_content.json').read_text('utf8'))
 size=d.get("canvas_config") or {}
 width,height=size.get("width",1920),size.get("height",1080)
 if any(type(x) is not int or not 64<=x<=8192 or x%2 for x in (width,height)):
  raise ValueError("预览画幅无效")
 # Fit source media in the output canvas without distorting a face or a logo.
 rw,rh=[2*round(x*2/3) for x in (width,height)]
 def fit(w,h,alpha=False):
  pad="black@0" if alpha else "black"
  fmt="format=yuva420p," if alpha else ""
  return (
      f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
      f"{fmt}pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:{pad},setsar=1"
  )
 t={x['name']:x['segments'] for x in d['tracks']}
 m={a['id']:a for k in ['videos','audios','texts'] for a in d['materials'][k]}
 args=[str(ff),'-hide_banner','-loglevel','error','-filter_complex_threads','4','-n']
 graph=[];av=[];n=0
 def feed(x):
  nonlocal n
  f=m[x['material_id']]['path'];r=x['source_timerange']
  if Path(f).suffix.lower() in {'.png','.jpg','.jpeg','.webp'}:args.extend(['-loop','1','-framerate','30'])
  args.extend(['-threads','2','-ss',str(r['start']/1e6),'-t',str(r['duration']/1e6),'-i',f])
  n+=1
  return n-1
 for x in t['V1']:
  i=feed(x);frames=round(x['target_timerange']['duration']*.00003)
  keys=x.get('common_keyframes') or []
  k={item['property_type']:item['keyframe_list'] for item in keys}
  def ends(key,default):
   if not k.get(key):return default,default
   return tuple(k[key][i]['values'][0] for i in (0,-1))
  speed=float(x.get('speed',1))
  if not .25<=speed<=4:raise ValueError('变速超出范围')
  def expr(key,default,var):
   pts=[(round(p['time_offset']*.00003),float(p['values'][0])) for p in k.get(key,[])]
   if not pts:return str(default)
   value=str(pts[0][1])
   for (a,b),(c,d) in zip(pts,pts[1:]):
    value+=f'+({d-b})*clip(({var}-{a})/{max(1,c-a)},0,1)'
   return value
  zoom=expr('KFTypeScaleX',1,'on')
  rotation=ends('KFTypeRotation',0)[1]
  saturation=ends('KFTypeSaturation',0)[1]
  pos=x['clip']['transform']
  dx=round(width/2*pos['x'])
  dy=round(-height/2*pos['y'])
  move=round(width/2*ends('KFTypePositionX',pos['x'])[1])-dx
  pan = (
      f',pad={width*2}:{height*2}:{width//2}:{height//2}:black,'
      f'crop={width}:{height}:{width//2-dx}-({move})*n/{max(1,frames-1)}:{height//2-dy}'
      if dx or dy or move else ''
  )
  if 'KFTypePositionX' in k or 'KFTypePositionY' in k:
   xx=expr('KFTypePositionX',pos['x'],'n');yy=expr('KFTypePositionY',pos['y'],'n')
   pan=f",pad={width*2}:{height*2}:{width//2}:{height//2}:black,crop={width}:{height}:'{width//2}*(1-({xx}))':'{height//2}*(1+({yy}))'"
  if 'KFTypeRotation' in k:pan+=f",rotate='({expr('KFTypeRotation',0,'n')})*PI/180'" 
  if saturation:pan+=f',eq=saturation={1+saturation}'
  if k.get('KFTypeAlpha'):
   alpha=expr('KFTypeAlpha',1,'N')
   pan+=f",format=gbrp,geq=r='r(X,Y)*({alpha})':g='g(X,Y)*({alpha})':b='b(X,Y)*({alpha})',format=yuv420p" 
  graph.append(f"[{i}:v]setpts=(PTS-STARTPTS)/{speed},fps=30,tpad=stop_mode=clone:stop=2,{fit(rw,rh)},zoompan=z='{zoom}':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=1:s={width}x{height}:fps=30,setsar=1{pan},trim=end_frame={frames},setpts=PTS-STARTPTS[v{i}]")
  probe=__import__('pathlib').Path(__import__('shutil').which('ffprobe') or 'ffprobe.exe')
  streams=subprocess.check_output([str(probe),'-v','error','-select_streams','a','-show_entries','stream=index','-of','csv=p=0',m[x['material_id']]['path']],timeout=20)
  sound=f'[{i}:a]aresample=48000,atempo={speed**.5},atempo={speed**.5},apad' if streams.strip() else 'anullsrc=r=48000:cl=stereo'
  gain=x.get('volume',1)
  graph.append(f"{sound},volume={gain},atrim=duration={frames/30},asetpts=PTS-STARTPTS[a{i}]")
  av.append(f'[v{i}][a{i}]')
 graph.append(''.join(av)+f'concat=n={len(av)}:v=1:a=1[main][live]')
 video='[main]';audio='[live]';count=1
 for x in [x for k in sorted((k for k in t if k.startswith('V') and k[1:].isdigit() and k!='V1'),key=lambda k:int(k[1:])) for x in t[k]]:
  i=feed(x);b=x['target_timerange']['start']/1e6
  full=x.get('clip',{}).get('scale',{}).get('x')==1
  ow,oh=(width,height) if full else (round(width*.14)*2,round(height*.14)*2)
  pos='0:0' if full else f'{round(width*.68)}:{round(height*.04)}'
  graph.append(f'[{i}:v]fps=30,{fit(ow,oh,True)},setpts=PTS-STARTPTS+{b}/TB[p{i}]')
  graph.append(f'{video}[p{i}]overlay={pos}:eof_action=pass:repeatlast=0[o{i}]')
  video=f'[o{i}]'
 for j,x in enumerate(t.get('Sub',[])):
  r=x['target_timerange'];a=r['start']/1e6;b=a+r['duration']/1e6
  title=json.loads(m[x['material_id']]['content'])['text']
  f=out.parent/f'caption{j}.txt';f.write_text(title,'utf8')
  font_size=max(12,round(min(width,height)/20))
  y=round(height/2*(1-x['clip']['transform']['y']))
  graph.append(f"{video}drawtext=fontfile='C\\:/Windows/Fonts/msyhbd.ttc':textfile={f.name}:expansion=none:fontsize={font_size}:fontcolor=white:borderw=3:bordercolor=black@0.8:x=(w-tw)/2:y={y}-th/2:enable='gte(t,{a})*lt(t,{b})'[s{j}]")
  video=f'[s{j}]'
 for track in [k for k in t if k.startswith('A') and k[1:].isdigit()]:
  for x in t.get(track,[]):
   i=feed(x);r=x['target_timerange'];delay=round(r['start']/1000);fade=''
   if track=='A3' and x is t[track][0] and d['materials']['audio_fades']:
    f=d['materials']['audio_fades'][0];fi=f['fade_in_duration']/1e6;fo=f['fade_out_duration']/1e6
    if fi:fade+=f',afade=t=in:d={fi}'
    if fo:fade+=f",afade=t=out:st={r['duration']/1e6-fo}:d={fo}"
   graph.append(f"[{i}:a]aresample=48000,volume={x['volume']}{fade},adelay={delay}:all=1[m{i}]")
   audio+=f'[m{i}]';count+=1
 graph.append(audio+f'amix=inputs={count}:duration=first:normalize=0,alimiter=limit=0.95:level=false:latency=true[sound]')
 args+=['-filter_complex',';'.join(graph),'-map',video,'-map','[sound]','-c:v','libx264','-threads','6','-preset','veryfast','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',str(out)]
 subprocess.run(args,cwd=out.parent,check=True)
if __name__=='__main__':render(sys.argv[1],Path(sys.argv[2]).resolve())
