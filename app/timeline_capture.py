"""Measure the fitted timeline in the calibrated 2560 x 1392 Jianying editor."""
import numpy as np
from PIL import Image
def measure(file,frames):
 im=np.asarray(Image.open(file).convert('RGB'),dtype=float)
 if im.shape[:2]!=(1392,2560):raise ValueError('请重新校准时间线尺寸')
 def runs(mask):
  indexes=np.flatnonzero(mask[178:2340])+178
  return [(int(p.min()),int(p.max())+1) for p in np.split(indexes,np.where(np.diff(indexes)>1)[0]+1) if len(p)>25]
 def track(top,bottom,channel,threshold):
  a=im[top:bottom].mean(0)
  return runs(a[:,channel]>threshold)
 raw={'V1':track(1145,1158,1,70),'Sub':track(1003,1023,0,105)}
 for name,y,z in [('V2',1067,1079),('A1',1220,1266),('A2',1165,1206),('A3',1276,1320)]:
  a=im[y:z].mean(0)
  raw[name]=runs(a[:,2]-a[:,0]>28)
 print(raw)
 if not raw['V1']:raise ValueError('未识别主画面')
 first=raw['V1'][0][0];last=raw['V1'][-1][1]
 if abs(first-183)>4 or abs(last-2308)>5:raise ValueError('未适配全片')
 return {k:[[round((x-first)*frames/(last-first)),round((y-first)*frames/(last-first))] for x,y in spans] for k,spans in raw.items()}
if __name__=='__main__':
 for f in ['trim10','reopen10','final10']:print(measure('wip/'+f+'.jpg',450))
