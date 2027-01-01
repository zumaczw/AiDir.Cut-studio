"""Agent session handoff. Localhost only, revision checked before applying."""
import json,urllib.request,urllib.error,sys
from decision import review
from pathlib import Path
import os
origin='http://127.0.0.1:'+os.environ.get('AIDIR_PORT','18842')
def call(op,**params):
 req=urllib.request.Request(origin+'/dir/cut',json.dumps(dict(op=op,**params)).encode(),headers={'Content-Type':'application/json','Origin':origin})
 try:
  with urllib.request.urlopen(req,timeout=300) as res:return json.load(res)
 except urllib.error.HTTPError as e:raise ValueError(e.read().decode()) from e
if __name__=='__main__':
 key=sys.argv[1];current=call('read',key=key)
 if len(sys.argv)==2 or sys.argv[2]=='--review':
  worklist=dict(key=key,rev=current['rev'],review=review(current['plan']))
  print(json.dumps(worklist if len(sys.argv)>2 else {**current,**worklist},ensure_ascii=False))
 else:
  if sys.argv[2]!='--links':
   packet=json.loads(Path(sys.argv[2]).read_text('utf-8-sig'))
   if packet['key']!=key or packet['rev']!=current['rev']:raise ValueError('项目或版本已更新')
   current=call('direct',**packet)
   print('decision',current['rev'])
  options=call('syncLinks',key=key,rev=current['rev'])['links']
  print('是否同步至剪映工程？')
  for mode,title in [('sync','同步至剪映'),('append','同步至剪映新时间线')]:
   if mode in options:print(f'[{title}]({options[mode]})')
  print(f'[暂不同步，留在工作台]({origin}/?project={key}&workspace=edit)')
