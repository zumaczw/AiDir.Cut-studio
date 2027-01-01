"""Compare two native 1080p30 exports. Decode all frames and keep a frame log."""
import subprocess as sp,sys,csv,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
root=Path(__file__).resolve().parent
ff=Path(__import__('imageio_ffmpeg').get_ffmpeg_exe())
def ffread(path,*params):
 return sp.check_output([str(ff),'-v','error','-threads','4','-i',str(path),*params,'-'])
def stream(path):
 with sp.Popen([str(ff),'-v','error','-threads','4','-i',str(path),'-an','-vf','extractplanes=y','-fps_mode','passthrough','-f','rawvideo','-'],stdout=sp.PIPE) as p:
  while buf:=p.stdout.read(1920*1080):
   yield np.frombuffer(buf,np.uint8).reshape(1080,1920)
  if p.wait():raise ValueError(path)
def audio(path):
 return np.frombuffer(ffread(path,'-vn','-ac','2','-ar','44100','-f','f32le'),np.float32).reshape(-1,2)
def run(a,b,folder):
 folder.mkdir(exist_ok=True)
 rows=[];caps=[];prev=None
 for i,(x,y) in enumerate(zip(stream(a),stream(b),strict=True)):
  dif=np.abs(x.astype(np.int16)-y)
  rows.append([i,round(i/30,6),round(float(dif.mean()),5),int(dif.max()),int((dif>10).sum()),round(float(y.std()),3),bool(prev is not None and np.array_equal(prev,y))])
  if i<90:caps.append(y[875:970,790:1130].copy())
  prev=y
 with (folder/'frames.csv').open('w',newline='') as f:
  w=csv.writer(f);w.writerow(['frame','seconds','mean_abs_Y','max_abs_Y','pixels_over_10','std_Y','repeat']);w.writerows(rows)
 diff=np.array([x[2] for x in rows])
 t=np.array(caps);mask=(np.quantile(t[30:80],.1,axis=0)>204)&(np.median(t[:12],axis=0)<160)
 score=(t[:,mask]>200).mean(1)
 x,y=audio(a),audio(b)
 result=dict(count=len(rows),preMax=float(diff[:360].max()),postMin=float(diff[360:].min()),firstLarge=int(np.where(diff>10)[0][0]),changedFrames=int((diff>10).sum()),exact=int((diff==0).sum()),audioCorr=[float(np.corrcoef(x[i:j].ravel(),y[i:j].ravel())[0,1]) for i,j in [(0,44100*12-2048),(44100*12+2048,44100*15)]],captionFirst=int(np.where(score>.8)[0][0]),captionScore=score[:23].round(2).tolist(),black=[r[0] for r in rows if r[5]<3],repeats=[r[0] for r in rows if r[6]])
 print(result)
 (folder/'result.json').write_text(json.dumps(result,indent=2))
 sheet=Image.new('RGB',(960,4*157),'#181818')
 for i,n in enumerate([max(0,result['captionFirst']-1),result['captionFirst'],60,110,210,300,359,360]):
  for j,path in enumerate((a,b)):
   data=ffread(path,'-vf',f'select=eq(n\\,{n}),scale=240:135','-frames:v','1','-pix_fmt','rgb24','-f','rawvideo')
   xy=(i%2*480+j*240,i//2*157)
   sheet.paste(Image.frombytes('RGB',(240,135),data),xy)
   ImageDraw.Draw(sheet).text((xy[0]+8,xy[1]+138),('BEFORE' if j==0 else 'AFTER')+'   F%03d'%n)
 sheet.save(folder/'native.png')
if __name__=='__main__':run(*map(Path,sys.argv[1:]))

