"""Fixture-only. Never contact the live bridge or a model."""
from pathlib import Path
src=Path(__file__).with_name('verify_panel.py').read_text('utf8').split(' direct.invoke=invoke')[0]
exec(src+r'''
 import variants,reference_cut,io
 from types import SimpleNamespace
 seq[0]='B'
 mcp.root=lambda:d
 def fake(op,sequence_key=None):
  if op=='timeline-write':
   lines=(d/'jobs'/(sequence_key+'.tsv')).read_text('utf8').splitlines()
   assert lines[1]==seq[0] and lines[4].startswith('VARIANT1')
   seq[0]='C' if seq[0]=='B' else 'D'
   return 'VARIANT1\t'+seq[0]+'\t0'
  return '\t'.join(['25',str(d/'project.prproj'),seq[0],'0','1920x1080' if seq[0]=='B' else '1080x1920',seq[0],'3','3','8467200000','TIMELINE2','free','free','VONLY1','PCM1','NATIVE1','VARIANT1'])+'\nV1\t0\t2\tA\t0\tonline\t'+source+'\t24'
 direct.invoke=fake
 base=review.baseflow
 w=resolve(base,contexts.info()['scope'])
 direct.current(w)
 s=studio.read(w);s['shots']=[];studio.save(w,s)
 def send(path,headers):
  return reference_cut.handle(w,SimpleNamespace(headers=dict(headers,**{'X-Name':path.name}),rfile=io.BytesIO(path.read_bytes())),path.stat().st_size)
 key=send(fixture,{'X-Asset':'1'})['key']
 astra.decide=lambda *a:[dict(strategy='保留人物',shots='test',story=[dict(picture='test',line='test',seconds=2)])]
 args={'X-Assets':key,'X-Brief':'只参考节奏'}
 rec=send(Path(source),args)
 assert send(Path(source),args)['cached'] and not rec['assets']
 reference_cut.attach(w,s,dict(reference=rec['key']))
 assert len(s['shots'])==1
 rec=send(Path(source),{'X-Assets':key})
 reference_cut.attach(w,s,dict(reference=rec['key']))
 assert s['refAssets']==[key]
 studio.save(w,s)
 assert variants.dimensions('方形')==(1080,1080)
 assert variants.dimensions('横屏 16:9')==(1920,1080)
 out=variants.create(w,dict(op='create',style='更改画幅比例',request='竖屏',version=w.ledger()['version']),base)
 child=contexts.selected.get()
 assert child.scope!=w.scope and studio.read(child)['shots'][0]['pick'] and studio.read(w)==s
 astra.decide=lambda *a:[dict(start=0,looks=[dict(i=0,x=.5,y=.5,zoom=1.2)])]
 variants.create(child,dict(op='create',style='商业宣传',label='商业宣传',version=child.ledger()['version']),base)
 assert seq[0]=='D'
 import continuity,cast
 rows=[dict(originalRow='1',picture='办公室'),dict(originalRow='2',picture='展馆')]
 units=[dict(kind='action'),dict(kind='action')]
 continuity.group(rows,units);assert units[0]['scene']!=units[1]['scene']
 actor=contexts.selected.get()
 astra.decide=lambda *a:[dict(lines=[dict(i=0,text='hello')])]
 seq[0]='B';w=resolve(base,contexts.info()['scope'])
 variants.create(w,dict(op='create',style='多语言改编',label='英语',request='英文',version=w.ledger()['version']),base)
 lang=contexts.selected.get();result=studio.read(lang)
 assert cast.turns(result)[0]['text']=='hello' and list(lang.d.glob('linked-*.srt'))
 print('PASS scenes, translated dialogue and SRT')
 print('PASS no script, rhythm isolation, cache, asset, variant sync, style and aspect')
''')
