"""Shot-local branch history. Graph saves never mutate the cut."""
import uuid,json,math
import project_cut,desk_media
from auto6 import read,save,version

def handle(b,lock):
    with lock:
        key=b['key']
        path,s=project_cut.load(key)
        shot=next((v for v in s['shots'] if v['id']==b['id']),None)
        if not shot:raise ValueError('镜头不存在')
        f=path.parent/'boards'/(version([shot['slateId']])+'.json')
        state=read(f) if f.exists() else dict(head='',versions=[])
        if b['op']=='boardRead':return state
        if b['rev']!=version(s) or b['head']!=state['head']:raise ValueError('画布或时间线已变化，请重新打开')
        graph=b['graph']
        nodes=graph['nodes']
        if len(nodes)>50 or len(json.dumps(graph))>48000:raise ValueError('请精简画布')
        ids={n['id'] for n in nodes}
        if len(ids)!=len(nodes) or not all(isinstance(i,str) and i for i in ids):raise ValueError('节点编号冲突')
        media={a['id'] for a in s['assets']+desk_media.catalog(key)['items'] if a['type']!='audio'}
        for n in nodes:
            if n['kind'] not in ['素材','描述','图片','视频','包装','时间线'] or not isinstance(n['text'],str):raise ValueError('节点类型无效')
            if n['kind']=='素材' and n.get('uid') not in media:raise ValueError('素材已移除')
            if not all(math.isfinite(n[k]) and 0<=n[k]<=4000 for k in ('x','y')):raise ValueError('坐标无效')
        edges={i:set() for i in ids}
        for a,z in graph['edges']:
            if a not in ids or z not in ids or z in edges[a]:raise ValueError('连线冲突')
            edges[a].add(z)
        while edges:
            leaves={i for i,v in edges.items() if not v}
            if not leaves:raise ValueError('请先断开循环连线')
            edges={i:v-leaves for i,v in edges.items() if i not in leaves}
        parent=b.get('parent','')
        if parent and not any(x['id']==parent for x in state['versions']):raise ValueError('所选版本已过期')
        state['head']=uuid.uuid4().hex[:12]
        state['versions']=(state['versions']+[dict(id=state['head'],parent=parent,graph=graph)])[-30:]
        f.parent.mkdir(exist_ok=True)
        save(f,state)
        return state
