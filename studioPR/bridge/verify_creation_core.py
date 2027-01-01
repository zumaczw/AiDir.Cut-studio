"""Offline integration checks for creation routing and first-cut learning."""
from tempfile import TemporaryDirectory
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import art, astra, craft, cut_learning as cl, edit_recipe as er, reference_cut as ref, visual_memory as vm

with TemporaryDirectory() as tmp, patch.object(astra,'decide',side_effect=AssertionError('unexpected AI')):
 d=Path(tmp)
 w=SimpleNamespace(d=d,tools=d/'tools',target=('project','sequence'),scope='S')
 assert craft.reference_scope('只借鉴卡点，不要沿用画面')['rhythmOnly']
 assert not craft.reference_scope('不要只参考节奏，运镜也要')['rhythmOnly']
 assert craft.reference_scope('只参考运镜，节奏按原台词')['axes']==['movement']
 assert craft.reference_scope('只参考节奏，也参考构图')['axes']==['rhythm','framing']
 assert not craft.reference_scope('',previous={'axes':[]})['axes']
 assert craft.selected(w,dict(style='expo-dialogue',rhythmOnly=True))==dict(median=2.52,long=4.16)
 assert not craft.brief('音乐',stage='audio')['guides']
 plan=craft.brief('只参考节奏，不要水墨，展示LOGO','水墨','剪辑')
 assert 'IP as Logo' in plan['methods'] and 'Video Shotcraft' in plan['methods']
 assert 'Ink in Motion' not in plan['methods'] and 'hypit' not in plan['methods']
 craft.trace(w,'生成任务',['Taste Skill','Agent'],'test')
 craft.trace(w,'渲染',['Motion Graphics','Remotion'],'test')
 one,two=vm.read(d/'method-log.json',[])
 assert not one['executed'] and two['executed']==['Remotion'] and two['guidance']==['Motion Graphics']
 k='1'*64
 er.save_json(d/'ref-cache'/(k+'.json'),dict(assets=[],sourceAssets=['private'],rhythm='slow',referenceScope=plan['referenceScope']))
 s=dict(shots=[{}],directorDraft='draft',cutEpoch='one')
 ref.attach(w,s,dict(reference=k))
 assert s['referenceTempo']=='slow' and not s['refAssets']
 ref.attach(w,s,dict(reference=k,rhythmOnly=False,referenceRequest='替换人物'))
 assert s['refAssets']==['private']
 er.save_json(vm.root(w)/'finishing'/'general.json',dict(s=[dict(kind='test',after={'运动强度':7}),dict(kind='test',after={'运动强度':80})]))
 assert art.defaults({},'test',w)['运动强度']==7
 assert art.defaults({'运动强度':4},'test',w)['运动强度']==4
 er.save_json(d/'visual-use.json',[dict(brand='other',file='private')])
 assert vm.learn(w,[])==0
 w.clips=[['V1',0,1,'main',0,'online','main.mov','1']]
 cl.capture(w,s)
 w.clips.extend([['A10',0,1,'sound',0,'online','sound.wav','2'],['V2',0,1,'manual',0,'online','manual.mov','3']])
 rows=[dict(lane='A10',a=0,b=25,file='sound.wav'),dict(lane='V2',a=0,b=25,file='missing.mov')]
 assert cl.capture_layers(w,dict(s,directorDraft='other'),rows)==0
 assert cl.capture_layers(w,s,rows)==1
 assert cl.capture_layers(w,s,rows)==0
 assert [a[0] for a in cl.original(w,s)['clips']]==['V1','A10']
 print('PASS routing, scopes, reference isolation, traces, learned defaults, initial cut and verified extra lanes')
