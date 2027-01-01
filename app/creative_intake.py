"""Local file intake and material-based rough planning for the four creation modes."""
import base64
import csv
import io
import math
import re
from pathlib import Path
from zipfile import ZipFile


def document(name, content):
    data = base64.b64decode(content, validate=True)
    if len(data) > 12 * 1024 * 1024:
        raise ValueError('脚本请控制在 12 MB 以内')
    src = io.BytesIO(data)
    ext = Path(name).suffix.lower()
    if ext in ('.xlsx', '.docx'):
        with ZipFile(src) as z:
            if sum(f.file_size for f in z.infolist()) > 80 * 1024 * 1024:
                raise ValueError('文档解压后过大')
    if ext == '.pdf':
        from pypdf import PdfReader
        reader = PdfReader(src)
        if len(reader.pages) > 160:
            raise ValueError('请按章节上传 PDF，每次最多 160 页')
        text = '\n'.join(page.extract_text() or '' for page in reader.pages)
    elif ext == '.docx':
        import docx
        doc = docx.Document(src)
        chunks = []
        for item in doc.iter_inner_content():
            if hasattr(item, 'rows'):
                chunks.extend(' | '.join(c.text for c in row.cells) for row in item.rows)
            else:
                chunks.append(item.text)
        text = '\n'.join(chunks)
    elif ext == '.xlsx':
        import openpyxl
        book = openpyxl.load_workbook(src, read_only=True, data_only=True, keep_links=False)
        try:
            if book.active.max_row and book.active.max_row > 3000:
                raise ValueError('请分批导入表格，每次最多 3000 行')
            text = table(book.active.iter_rows(values_only=True, max_col=64))
        finally:
            book.close()
    elif ext in ('.txt', '.md', '.csv', '.vtt', '.srt'):
        try:
            text = data.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = data.decode('gb18030')
        if ext == '.csv':
            text = table(csv.reader(io.StringIO(text)))
        if ext in ('.srt', '.vtt'):
            text = '\n'.join(x for x in text.splitlines()
                             if '-->' not in x and not x.strip().isdigit() and x.strip()!='WEBVTT')
    else:
        raise ValueError('不支持此脚本格式')
    if not text.strip():
        raise ValueError('未提取到文字，扫描件请先识别文字')
    if len(text) > 50000:
        raise ValueError('超过 5 万字，请按章节导入')
    return dict(text=text.strip())


def table(rows):
    def clean(row):
        return [str(value if value is not None else '').strip().replace('\n', ' ') for value in row]
    names = clean(next(rows, []))
    view = next((i for i,v in enumerate(names) if v in ('画面','画面描述','镜头描述','分镜','场景描述')), None)
    sub = next((i for i,v in enumerate(names) if v in ('字幕','台词','旁白','文案')), None)
    result = []
    def add(row):
        if view is None:
            cols = [c for c in row if c]
        else:
            cols = [row[i] for i in (view, sub) if i is not None and i < len(row) and row[i]]
        if cols:
            result.append(' | '.join(cols))
    if view is None:
        add(names)
    for row in rows:
        add(clean(row))
    return '\n'.join(result)


def timed_cuts(count, seconds, beats):
    """Use the nearest real beat only if adjacent cuts remain separated."""
    cuts = [0]
    gap = seconds/count
    for i in range(1, count):
        anchor = gap*i
        candidates = [t for t in beats if abs(t-anchor) <= min(.38,gap*.24)]
        cuts.append(min(candidates, key=lambda t: abs(t-anchor), default=anchor))
    return cuts + [seconds]


def visual_evidence(videos,goal=""):
    import visual
    labels = ['环境远景','人物交流','人物表情特写','活动现场人群','舞台演讲','室外建筑全景',
              '产品细节特写','手部操作演示','自然风光','交通街景','店铺展台','观众反应',
              '运动中的人物','图文屏幕','静物与材质','美食制作','采访对话','集体合影','品牌标志']
    hints = [s for s in re.split('[，。；,;\\n]',goal) if 1<len(s)<32][:6]
    queries = visual.words(visual.w, labels+hints)
    evidence=[]
    for a in videos:
        file = Path(a['path'])
        key = visual.key(file)
        old = visual.ROOT/'.director-projects/index-v2'/(key+'.npz')
        if old.exists():
            with visual.np.load(old, allow_pickle=False) as data:
                vectors = data['feats']
        else:
            _,vectors = visual.features(visual.w,file,key,a['duration'] if a['type']=='video' else 0)
        scores = (queries @ vectors.T).max(axis=1)
        evidence.append((scores,a))
    return labels, evidence

def analyze_sources(b):
    import core, visual
    from production import source_files, studio
    from studio_flow import worker, media_path
    core.probe = __import__('pathlib').Path(__import__('shutil').which('ffprobe') or 'ffprobe.exe')
    paths = source_files(b)
    videos = [a for a in core.scan(paths) if a['type']=='video' and a['duration']>=1]
    if not videos:
        raise ValueError('请选择至少一段 1 秒以上的本机视频')
    style = b.get('style','')
    goal = b.get('note','').strip()
    labels, evidence = visual_evidence(videos,goal)
    # Distinguish an unusually strong subject from a feature common across the collection.
    avg = visual.np.mean([row[:len(labels)] for row,_ in evidence], axis=0)
    candidates = []
    for scores,a in evidence:
        raw = scores[:len(labels)]
        ranked = raw + (raw-avg)*.6
        goal_score = float(scores[len(labels):].max())*.55 if len(scores)>len(labels) else 0
        for index in visual.np.argsort(-ranked)[:4]:
            if raw.max()-raw[index]>.035:continue
            label = labels[index]
            score = float(ranked[index])+goal_score
            if style in ('商业宣传','产品种草','高级品牌广告') and index in (6,7,10,14,18):
                score += .04
            candidates.append((label,score,a))
    evidence = candidates
    music = worker(dict(op='sound',path=media_path(b['music']))) if b.get('music') else {}
    pace = {'快节奏卡点':1.5,'短视频爆款':1.8,'纪录片':4,'电影叙事':4.5,'高级品牌广告':3.8,'极简高级':4}.get(style,3)
    if music.get('bpm') and not style:
        pace = max(1.6,min(4,360/music['bpm']))
    total = sum(a['duration'] for a in videos)
    seconds = float(b.get('seconds') or min(30,int(total),max(3,round(len(videos)*pace))))
    if not 1<=seconds<=600 or seconds>total+.001:
        raise ValueError('目标时长需在 1–600 秒且不超过原片总长 %.1f 秒'%total)
    count = min(len(videos),int(seconds),max(1,round(seconds/pace)))
    while count<min(len(videos),int(seconds)) and sum(a['duration']>=seconds/count for a in videos)<count:
        count+=1
    if seconds/count>30:
        count=math.ceil(seconds/30)
    # Select for coverage and relevance, then order the selected shots.
    picked=[]
    for i in range(count):
        best=max(evidence,key=lambda x:(x[2]['duration']>=seconds/count,
                 x[1]-.10*sum(item[0]==x[0] for item in picked)))
        picked.append(best)
        evidence=[x for x in evidence if x[2]['id']!=best[2]['id']] or candidates
    first = ('产品细节特写','手部操作演示') if style in ('产品种草','短视频爆款') else ('环境远景','室外建筑全景','活动现场人群')
    picked.sort(key=lambda x:0 if x[0] in first else 2 if x[0] in ('品牌标志','集体合影') else 1)
    return dict(seconds=seconds, count=len(videos), bpm=music.get('bpm'),
                cuts=timed_cuts(count,seconds,music.get('beats',[])),
                script='\n'.join(x[0] for x in picked),
                evidence=[dict(name=a['name'],label=label) for label,_,a in picked])
