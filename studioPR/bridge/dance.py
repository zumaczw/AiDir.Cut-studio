"""Offline onset estimates for visual choreography. No audio or paths in shared templates."""
from pathlib import Path
import math
from workflow import check
TITLE='音乐驱动动画'
def analyse(samples,seconds,rate):
 import numpy as np
 # 40 ms Hann windows at 10 ms intervals; sample times refer to the window centre.
 y=np.asarray(samples,dtype='float32')
 check(0<len(y)<=360000 and np.isfinite(y).all() and np.max(abs(y))>1e-5,'音频选段无声，请更换起点')
 size=960;hop=240
 frames=np.lib.stride_tricks.sliding_window_view(np.pad(y,(480,480)),size)[::hop]
 mag=abs(np.fft.rfft(frames*np.hanning(size)))
 bins=np.fft.rfftfreq(size,1/24000)
 band=np.stack([np.linalg.norm(mag[:,(bins>=a)&(bins<b)],axis=1) for a,b in [(35,210),(210,2600),(2600,11000)]],axis=1)
 power=np.linalg.norm(band,axis=1)
 peak=float(power.max())
 check(peak>.001,'选段没有有效频带')
 norm=np.clip(band/np.maximum(np.percentile(band,96,axis=0),peak*.1),0,1)
 flux=np.maximum(0,np.diff(norm,axis=0,prepend=np.zeros((1,3))))
 events=[];end=max(1,round(seconds*rate))
 for channel in range(3):
  strength=flux[:,channel]
  threshold=max(.10,float(np.median(strength)+1.32*np.std(strength)))
  hits=[]
  for i in np.argsort(-strength):
   if strength[i]<threshold:break
   if any(abs(i-j)<13 for j in hits):continue
   hits.append(i)
   events.append(dict(frame=min(end-1,round(int(i)*rate/100)),band=channel,weight=round(float(min(1,strength[i]*1.4)),3)))
 events.sort(key=lambda e:e['frame'])
 # Prefer a strong, isolated onset with room for anticipation and a readable hold.
 candidates=[e for e in events if .32*end<=e['frame']<=.75*end]
 anchor=max(candidates,key=lambda e:e['weight']*(1.15 if e['band']==0 else 1)-.35*abs(e['frame']/end-.56),default={'frame':round(end*.56)})['frame']
 pauses=[]
 edges=np.flatnonzero(np.diff(np.r_[False,power<peak*.035,False].astype(int)))
 for lo,hi in edges.reshape(-1,2):
  if hi-lo>=16:pauses.append([round(int(lo)*rate/100),min(end,round(int(hi)*rate/100))])
 return dict(events=events,pauses=pauses,anchor=anchor,frames=end,levels=(norm[::2]*255).round().astype(int).tolist())
def prepare(w,x,p,rate):
 import sound,numpy as np
 opts=x.get('pulse')
 check(isinstance(opts,dict),'请先选择本工程音乐候选')
 _,bank=sound.get(w)
 i=opts.get('index');start=opts.get('start');seconds=p['时长秒']
 check(opts.get('rev')==bank['rev'] and type(i) is int and 0<=i<len(bank['items']),'音频候选已变更，请重新读取')
 check(type(start) in (int,float) and 0<=start<=86400 and math.isfinite(seconds) and .4<=seconds<=15,'音频起点须为非负秒数，音乐动效时长 0.4 至 15 秒')
 f=Path(bank['items'][i]['path'])
 check(f.is_file() and sound.EXT.get(f.suffix.lower(),'').startswith('audio/'),'本地音频不可用，请重新选择')
 st=f.stat()
 result=sound.ff(w,'-protocol_whitelist','file,pipe','-ss',start,'-i',f,'-vn','-t',seconds,'-ac',1,'-ar',24000,'-f','s16le','pipe:1')
 check(result.returncode==0 and len(result.stdout)>=.12*48000,'未读到有效音频，请检查起点')
 check(f.stat().st_mtime_ns==st.st_mtime_ns and f.stat().st_size==st.st_size and sound.get(w)[1]['rev']==bank['rev'],'音频已变更，请重新读取')
 y=np.frombuffer(result.stdout,dtype='<i2').astype('float32')/32768
 score=analyse(y[:360000],seconds,rate)
 score.update(start=start,actual=len(y)/24000)
 if len(y)/24000+.05<seconds:
  last=round(len(y)*rate/24000)
  if score['pauses'] and score['pauses'][-1][1]>=last:score['pauses'][-1][1]=score['frames']
  else:score['pauses'].append([last,score['frames']])
 if opts.get('listen') is True:score['_pcm']=result.stdout
 return score
def setup(project,asset):
 import wave
 asset=asset.copy()
 samples=asset.pop('_pcm',None)
 if samples:
  with wave.open(str(project/'public/listen.wav'),'wb') as f:
   f.setparams((1,2,24000,0,'NONE','not compressed'));f.writeframes(samples)
  asset['listen']=True
 else:asset.pop('listen',None)
 return asset
