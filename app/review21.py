"""Compare the rendered shot with unused sources, then apply at most one edit."""
import base64,subprocess
from auto6 import version,save,read
import project_cut,desk_media,screened
from core import ff

def review(b,lock,worker):
    if b.get('confirmed') is not True:raise ValueError('请确认发送所选镜头和候选缩略图')
    key=b['key']
    with lock:
        path,s=project_cut.load(key)
        if not s or version(s)!=b['rev']:raise ValueError('时间线已更新')
        v=next((v for v in s['shots'] if v['id']==b['id']),None)
        if not v or v['locked']:raise ValueError('请选择未锁定的镜头')
        used={x['assetId'] for x in s['shots']}|{x['assetId'] for x in s.get('layers',[])}
        used.update(v.get('retired',[]))
        unused=[a for a in s['assets'] if a['type']=='video' and a['id'] not in used and a['duration']>=v['duration']+.05]
        order={x['id']:i for i,x in enumerate(v.get('ranking',[]))}
        unused.sort(key=lambda x:order.get(x['id'],999))
        if not unused:raise ValueError('无未使用且时长足够的候选，请先关联更多素材')
    if not screened.local_preview(key,b['rev']):desk_media.preview(key,b['rev'])
    movie=screened.local_preview(key,b['rev'])
    t=sum(x['duration'] for x in s['shots'][:s['shots'].index(v)])
    frames=[]
    for fraction in (.15,.5,.85):
        blob=subprocess.check_output([ff,'-v','error','-ss',str(t+fraction*v['duration']),'-i',movie,'-frames:v','1','-vf','scale=480:-2','-f','image2pipe','-vcodec','mjpeg','-'],timeout=20)
        frames.append(base64.b64encode(blob).decode())
    for a in unused[:8]:
        frames.append(base64.b64encode(project_cut.still_source(a,int(a['duration']*15))).decode())
    row=dict(shot=v['id'],brief=v.get('visualBrief') or v['text'],caption=v['caption'],indices=[1,*range(3,len(frames))],request='审片。图0、1、2为当前合成前中后帧，3起为未用素材。仅当明显改善主体遮挡、运动连贯性或叙事时换片，否则选1保留。'+str(b.get('text',''))[:500])
    result=worker(dict(op='vision',key=key,rows=[row],images=frames))['choices'][0]
    n=result['choice']
    if type(n)!=int or n not in [-1,*row['indices']]:raise ValueError('候选越界，原剪辑已保留')
    reason=str(result['reason'])[:900]
    with lock:
        if version(project_cut.load(key)[1])!=b['rev']:raise ValueError('审片期间时间线变化，未覆盖人工修改')
        changed=n>=3
        if changed:
            a=unused[n-3]
            project_cut.edit(
                dict(
                    key=key,
                    rev=b["rev"],
                    op="direct",
                    individual=True,
                    shots=[
                        dict(
                            id=v["id"],
                            assetId=a["id"],
                            start=(a["duration"] - v["duration"]) / 2,
                            reason=reason,
                        )
                    ],
                )
            )
        rev=version(project_cut.load(key)[1])
        record=dict(text='审片返修 · '+v['id'],reply=('已替换。' if changed else '已保留。')+reason,id=v['id'],rev=rev)
        f=path.with_name('dialogue.json')
        save(f,((read(f) if f.exists() else [])+[record])[-60:])
    if changed:desk_media.preview(key,rev)
    return dict(**record,changed=changed)
