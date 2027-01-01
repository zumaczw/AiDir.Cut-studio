from pathlib import Path
import tempfile,time
from types import SimpleNamespace
import visual_memory as vm,contexts,motion,studio,astra
from unittest.mock import patch
from PIL import Image
with tempfile.TemporaryDirectory() as temp:
 d=Path(temp)
 vm.er.library=lambda w:d/'library'
 contexts.verify=lambda w:None
 def workspace(name):
  root=d/name;root.mkdir()
  return SimpleNamespace(d=root,target=(name,'s'),scope=name)
 w=workspace('one');other=workspace('two')
 logo=d/'test.png';Image.new('RGB',(100,80),'red').save(logo)
 save=dict(op='save',name='Brand',colors='#BB4411 #222222 #FFFFFF',font='Microsoft YaHei',guide='东方',logo=str(logo))
 vm.manage(w,save)
 assert not vm.profile(other)
 assert str(logo) not in str(vm.summary(w))
 assert vm.route(dict(picture='产品'), 'dialogue')=='同期声实拍'
 assert vm.route(dict(picture='50000+增长'),'music')=='数据动画'
 assert vm.route(dict(picture='产品'),'music')=='产品实拍＋标注'
 assert vm.route(dict(picture='未来科技'),'music')=='概念图候选'
 assert vm.route(dict(picture='LOGO'),'ending')=='品牌定版'
 assert len(vm.INDEX)==152
 before=time.perf_counter()
 with patch.object(astra,'decide',side_effect=AssertionError('AI')):
  for i in range(250):vm.route(dict(picture='品牌产品数字增长'),'music')
 print('250 local suggestions ms',round((time.perf_counter()-before)*1000,2))
 with patch.object(studio,'read',return_value={'shots':[]}),patch.object(astra,'decide',side_effect=AssertionError('AI')):
  p=motion.design(w,dict(copy='A→B',kind='flow'),None,0,50)
 assert p['font']==save['font'] and p['accent']=='#BB4411' and not (w.d/'visual-use.json').exists()
 p['visual']=vm.design(w,'品牌LOGO定版',False)
 f=w.d/'clip.mov';vm.er.save_json(w.d/'recipe.json',p)
 assert not vm.record(w,f) and not vm.record(w,f)
 assert len(vm.read(w.d/'visual-use.json',[]))==1
 assert vm.design(w,'品牌LOGO定版',False)['recipe']!=p['visual']['recipe']
 assert vm.learn(w,[['V2','','','','','online',str(f)]])==1
 vm.manage(other,save)
 assert vm.design(other,'LOGO',False)['preferences'][0]['accent']=='#BB4411'
 vm.learn(w,[])
 assert not vm.design(other,'LOGO',False)['preferences']
 assert len(vm.stats(other,vm.profile(other)))==1
 vm.manage(other,dict(op='save',name=''))
 assert not vm.profile(other) and vm.profile(w)
 (w.d/'visual-use.json').write_text('broken')
 assert vm.design(w,'科技',False)['recipe']
 print('PASS isolation, render defaults, adoption, dedup, retention/removal, detach and damaged cache fallback')
