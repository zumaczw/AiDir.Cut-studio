"""Search an already authorized, local VideoSeek index during stage 03."""
import argparse, json, http.client, sys
from pathlib import Path
from director import require

def request(route, payload=None):
    c=http.client.HTTPConnection("127.0.0.1",8765,timeout=60)
    try:
        c.request('POST' if payload else 'GET','/api/v1/'+route,
                  json.dumps(payload).encode() if payload else None,
                  {'Content-Type':'application/json'})
        r=c.getresponse()
        require(r.status==200,f'VideoSeek {route} HTTP {r.status}')
        return json.loads(r.read())
    finally: c.close()

def metadata(value):
    # Older search services can include thumbnails even when not requested.
    if isinstance(value,dict):return {k:metadata(v) for k,v in value.items() if 'thumb' not in k.lower() and 'base64' not in k.lower()}
    if isinstance(value,list):return [metadata(v) for v in value]
    if isinstance(value,str) and value.lower().startswith('data:image/'):return None
    return value

def search(project, library, query, api=request, inspect=None):
    s=json.loads((project/'director.json').read_text(encoding='utf8'))
    require(s['stage']==3 and s['state']=='draft','仅限本地匹配草稿')
    require(library.is_absolute() and library.is_dir() and query.strip(),'需要指定本地库及查询')
    require(api('health').get('index_ready'),'索引未就绪')
    result=api('search',dict(query=query,query_type='text',search_kind='visual',
        top_k=12,return_thumbs=inspect is not None,thumb_mode='strip',thumb_limit=4,text_enhance=False,
        scope=dict(library_paths=[str(library)],use_saved_scope=False)))
    require(result.get('meta',{}).get('scope_applied'),'接口未确认检索范围')
    if inspect is not None:inspect(result)
    result=metadata(result)
    import uuid
    dest=project/s['version']/('候选-'+uuid.uuid4().hex[:10]+'.json')
    with dest.open('x',encoding='utf8') as f:
        json.dump(dict(query=query,library=str(library),response=result),f,ensure_ascii=False,indent=2)
    return dest

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('project',type=Path)
    ap.add_argument('library',type=Path)
    ap.add_argument('query')
    args=ap.parse_args()
    try: print(search(args.project,args.library,args.query))
    except (OSError,ValueError,http.client.HTTPException) as e: sys.exit(str(e))
