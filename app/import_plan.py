from pathlib import Path
import sys,json
from core.project_workspaces import ProjectWorkspaceStore
from core.director_proposals.script import SceneProposal,ShotProposal,ShotSegmentProposal,StructuredDirectorScriptProposal
from server.writer import SingleWriterLease
def adapt(plan):
 assets={a['id']:a['name'] for a in plan['assets']}
 result=[]
 from itertools import groupby
 for group,items in groupby(plan['shots'],lambda v:v.get('scene') or '现场纪实'):
  rows=list(items)
  shots=[];segments=[]
  for i,v in enumerate(rows):
   desc=v['id']+' · '+v['caption']
   src=assets[v['assetId']]+' · 入点 %.3fs'%v['start']
   shots.append(ShotProposal(visible_character_ids=(),composition=src,camera_movement='原片运动，结束缩放 %.0f%%'%(100*v['zoom']),action=desc,audio_direction='保留现场声，配乐衬底。',transition_in=None))
   segments.append(ShotSegmentProposal(shot_indexes=(i,),duration_estimate_seconds=v['duration'],action=desc,dialogue_lines=(),boundary_from_previous=None))
  if rows:result.append(SceneProposal(title=group,summary=' / '.join(v['caption'] for v in rows),setting=group,shots=tuple(shots),segments=tuple(segments),narration_cues=()))
 return StructuredDirectorScriptProposal(scenes=tuple(result))
