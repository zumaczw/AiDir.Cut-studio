"""On-demand local Graphify reader and bounded document index for AiDir.Cut.

A graph is data, never a source of commands, paths to open outside the chosen
directory, or authorization to post its contents. Fallback text stays in memory.
"""
import argparse
import collections
import csv
import io
import itertools
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import threading
import functools
import unicodedata
import zipfile

_MIB = 1024 * 1024
_DOCS = frozenset(('.md', '.txt', '.csv', '.docx', '.xlsx', '.pdf'))
_SKIP = frozenset(('node_modules', '__pycache__', 'graphify-out', 'venv', 'vendor',
                   'appdata', 'programdata', 'windows', 'program files', 'program files (x86)'))
_PRIVATE = re.compile(r'密码|密钥|私钥|验证码|凭据|凭证|口令|身份证|银行卡|通讯录|'
                      r'password|passwd|credentials?|cookies?|secrets?|tokens?|'
                      r'api[ _-]?keys?|private[ _-]?key|id_rsa|\.env\b', re.I)
_SECRET = re.compile(r'(?:密码|密钥|私钥|凭证|验证码|口令|authorization|密码提示|'
                     r'bearer|password|passwd|cookie|access[ _-]?key|api[ _-]?key|token)'
                     r'["\s]*[:=：]|-----BEGIN [^-\n]{0,45}PRIVATE KEY|'
                     r'(?:bearer\s+|sk-|ghp_|github_pat_)[\w.-]{12,}', re.I)
_TAG = re.compile(r'(?<![a-z0-9])s\d{1,5}(?![a-z0-9])|《[^》]{2,40}》|\[\[[^\]]{2,40}\]\]|#[\w-]{2,24}', re.I)
_CACHE = collections.OrderedDict()
_MUTEX = threading.Lock()


def _clean(s):
    return ' '.join(str(s).split())


def _fold(s):
    return unicodedata.normalize('NFKC', _clean(s)).casefold()


def _bad(name):
    return (not name or name[0] in '.~' or name.casefold() in _SKIP
            or ':' in name or name[-1] in ' .' or _PRIVATE.search(name))


def _unsafe(st, hidden=True):
    mask = 0x400 | 0x1000 | 0x40000 | 0x400000   # reparse, offline, cloud recall
    if hidden:
        mask |= 0x2 | 0x4
    return stat.S_ISLNK(st.st_mode) or getattr(st, 'st_file_attributes', 0) & mask


def _root(raw):
    p = Path(str(raw).strip().strip('"'))
    if (not p.is_absolute() or p == p.parent or '..' in p.parts
            or str(p).startswith(('\\\\', '//')) or any(':' in k for k in p.parts[1:])):
        raise ValueError('请选择本机的具体项目文件夹，不支持盘符根目录、网络路径或相对路径')
    if os.name == 'nt':
        import ctypes
        if not re.fullmatch('[A-Za-z]:', p.drive) or ctypes.windll.kernel32.GetDriveTypeW(str(p.anchor)) not in (2, 3):
            raise ValueError('请选择本机磁盘或移动盘内的项目文件夹')
    if _bad(p.name) or p in (Path.home(), Path.home().parent):
        raise ValueError('请限定到项目资料子目录，排除个人、系统或私密目录')
    try:
        for a in reversed([p, *p.parents]):
            if _unsafe(a.lstat(), hidden=a == p):
                raise ValueError('请直接选择可访问的本地目录，不支持链接、联接点或云端占位文件')
        if not p.is_dir():
            raise ValueError('请指定目录，不要指定单个文件')
    except OSError:
        raise ValueError('资料目录不存在或无法访问，请检查路径和读取权限') from None
    return p


def _stamp(p):
    st = p.lstat()
    if _unsafe(st) or not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
        raise ValueError('跳过隐藏文件、链接或不在本机的文件')
    return st.st_ino, st.st_size, st.st_mtime_ns


def _bytes(p, size):
    with p.open('rb') as f:
        buf = f.read(size + 1)
    if len(buf) != size:
        raise ValueError('文件已更改')
    return buf


def _source(root, value):
    # A node may point at code, a document or media. Verify attribution only,
    # never open media, run links or follow graph-specified paths.
    if not isinstance(value, str) or not value or len(value) > 900:
        return ''
    path = Path(value.replace('\\', '/'))
    if path.is_absolute():
        path = path.relative_to(root)
    if path.anchor or not path.parts or len(path.parts) > 9 or any(_bad(k) for k in path.parts):
        return ''
    item = root
    for folder in path.parts[:-1]:
        item /= folder
        if _unsafe(item.lstat()):
            return ''
    _stamp(root / path)
    return path.as_posix()


def _engine(tools):
    if not tools:
        if not os.environ.get('APPDATA'):
            return None
        binding = Path(os.environ['APPDATA']) / 'AIcutDirector' / 'root.txt'
        try:
            tools = Path(binding.read_text('utf-8-sig').strip()).parent.parent / '.director-tools'
        except (OSError, ValueError):
            return None
    lib = Path(tools) / 'graph-py'
    if not lib.is_absolute() or str(lib).startswith(('\\\\','//')):
        return None
    try:
        if any(_unsafe(item.lstat(), False) for item in (lib, lib.parent, lib / 'graphify', lib / 'networkx')):
            return None
        if all((lib / f).is_file() for f in ('graphify/paths.py', 'networkx/__init__.py')):
            return lib
    except OSError:
        pass
    return None


@functools.lru_cache(maxsize=3)
def _neighbors(lib, count, edges):
    # Import only the trusted glue in an isolated child, no project paths on
    # sys.path. Graphify receives numeric adjacency only, never document text.
    job = subprocess.run([sys.executable, '-I', '-S', '-B', '-X', 'utf8', str(Path(__file__).resolve()),
                          '--neighbors', str(lib)], input=json.dumps([count, edges]).encode(),
                         cwd=lib, capture_output=True, timeout=4, check=True,
                         creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    return json.loads(job.stdout)


def _link(nodes, edges, lib, stats):
    labels = {}
    local = collections.defaultdict(list)
    for i, j, tag in edges:
        if i != j and (i,j) not in labels:
            local[i].append(j)
            local[j].append(i)
            labels[i,j] = '→ ' + tag
            labels[j,i] = '← ' + tag
    if lib:
        try:
            graph = _neighbors(lib, len(nodes), tuple((i,j) for i,j in labels if i < j))
            stats['engine'] = 'Graphify'
        except (ValueError, OSError, subprocess.SubprocessError):
            graph = None
    else:
        graph = None
    for i, n in enumerate(nodes):
        peers = graph[i] if graph is not None else local.get(i, [])
        for j in peers[:4]:
            peer = nodes[j]
            n['related'].append(f"{labels[i,j]} · {peer['text'][:60]} · {peer['file']} · {peer['location']}")


def _graph(root, stats, lib):
    directory = root / 'graphify-out'
    path = directory / 'graph.json'
    try:
        if _unsafe(directory.lstat()):
            return []
        _, size, _ = _stamp(path)
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        stats['skipped'] += 1
        return []
    if size > 8 * _MIB:
        stats['limited'] = True
        return []
    data = json.loads(_bytes(path, size).decode('utf-8-sig'))
    if not isinstance(data, dict) or not isinstance(data.get('nodes'), list):
        raise ValueError('图谱数据不完整')
    nodes = {}
    sources = {}
    links = data.get('links') or data.get('edges') or []
    if not isinstance(links, list):
        raise ValueError('图谱关系格式错误')
    if len(data['nodes']) > 5000 or len(links) > 20000:
        stats['limited'] = True
    for n in data['nodes'][:5000]:
        if not isinstance(n, dict) or not isinstance(n.get('id'), (str, int)):
            continue
        raw = n.get('source_file')
        if not isinstance(raw, str):
            continue
        if raw not in sources:
            try:
                sources[raw] = _source(root, raw)
            except (ValueError, OSError):
                sources[raw] = ''
        file = sources[raw]
        fields = [n.get(k) for k in ('label', 'description', 'summary')]
        line = _clean(' · '.join(dict.fromkeys(v for v in fields if isinstance(v, str) and v)))[:600]
        at = _clean(n.get('source_location') or n.get('location') or '图谱节点')[:90]
        if not file or not line or _SECRET.search(line + ' ' + at):
            stats['skipped'] += 1
            continue
        nodes[n['id']] = dict(file=file, location=at, text=line, related=[])
    ids = {k:i for i,k in enumerate(nodes)}
    edges = []
    for link in links[:20000]:
        if not isinstance(link, dict):
            continue
        a, b = link.get('source'), link.get('target')
        if not all(isinstance(k, (str, int)) and k in nodes for k in (a, b)) or a == b:
            continue
        tag = _clean(link.get('relation') or '关联')[:48]
        if _SECRET.search(tag):
            continue
        status = str(link.get('confidence', '')).upper()
        if status != 'EXTRACTED':
            tag += '（推测）' if status == 'INFERRED' else '（待核）'
        edges.append((ids[a], ids[b], tag))
    _link(list(nodes.values()), edges, lib, stats)
    stats['scanned'] = len({v['file'] for v in nodes.values()})
    return list(nodes.values())


def _rows(buf, ext):
    stream = io.BytesIO(buf)
    if ext in ('.docx', '.xlsx'):
        with zipfile.ZipFile(stream) as archive:
            if len(archive.filelist) > 1000 or sum(i.file_size for i in archive.filelist) > 24 * _MIB:
                raise ValueError('压缩文件展开过大')
    if ext == '.docx':
        import docx
        doc = docx.Document(stream)
        for i, part in enumerate(doc.paragraphs, 1):
            yield f'段落 {i}', part.text
        for j, table in enumerate(doc.tables, 1):
            for i, row in enumerate(table.rows, 1):
                yield f'表 {j} · 行 {i}', ' | '.join(cell.text for cell in row.cells[:36])
    elif ext == '.xlsx':
        from openpyxl import load_workbook
        book = load_workbook(stream, read_only=True, data_only=True, keep_links=False)
        try:
            limited = len(book.worksheets) > 20
            for sheet in book.worksheets[:20]:
                if sheet.sheet_state != 'visible':
                    continue
                limited |= (sheet.max_row or 0) > 1000 or (sheet.max_column or 0) > 36
                for i, row in enumerate(sheet.iter_rows(max_col=36, max_row=min(1000, sheet.max_row or 1000), values_only=True), 1):
                    yield f'{sheet.title} · 行 {i}', ' | '.join(str(v) for v in row if v is not None)
            if limited:
                yield None, None
        finally:
            book.close()
    elif ext == '.pdf':
        from pypdf import PdfReader
        doc = PdfReader(stream, strict=False)
        if doc.is_encrypted:
            raise ValueError('跳过加密文件')
        for i, page in enumerate(itertools.islice(doc.pages, 36), 1):
            for line in (page.extract_text() or '').splitlines():
                yield f'页 {i}', line
        if len(doc.pages) > 36:
            yield None, None
    else:
        if buf.startswith((b'\xff\xfe', b'\xfe\xff')):
            text = buf.decode('utf-16')
        else:
            try:
                text = buf.decode('utf-8-sig')
            except UnicodeDecodeError:
                text = buf.decode('gb18030')
        if '\x00' in text:
            raise ValueError('无法读取二进制文本')
        if ext == '.csv':
            for i, row in enumerate(csv.reader(io.StringIO(text)), 1):
                yield f'记录 {i}', ' | '.join(row[:36])
        else:
            for i, line in enumerate(text.splitlines(), 1):
                yield f'行 {i}', line


def _parse(path, size):
    rows = []
    count = 0
    for i, (location, value) in enumerate(_rows(_bytes(path, size), path.suffix.lower())):
        if location is None or i >= 4000:
            return rows, True
        value = _clean(value)
        if not value or _SECRET.search(value) or _SECRET.search(location):
            continue
        for start in range(0, len(value), 500):
            snippet = value[start:start + 520]
            count += len(snippet)
            if count > 64000 or len(rows) >= 700:
                return rows, True
            rows.append((location, snippet))
    return rows, False


def _read_batch(todo):
    # Isolate complex parsers and bound total wait, keeping all completed rows.
    if not todo:
        return {}
    try:
        result = subprocess.run([sys.executable, '-I', '-B', '-X', 'utf8', str(Path(__file__).resolve()), '--read-batch'],
            input=json.dumps(todo).encode(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=8, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        output = result.stdout
    except subprocess.TimeoutExpired as exc:
        output = exc.stdout or b''
    found = {}
    for line in output.splitlines():
        try:
            name, rows, limited = json.loads(line)
            found[name] = (rows, limited)
        except (TypeError, ValueError):
            continue
    return found


def _worker():
    todo = json.load(sys.stdin)
    chars = entries = 0
    for path, size in todo:
        try:
            if size > 5 * _MIB or _stamp(Path(path))[1] != size:
                continue
            rows, limited = _parse(Path(path), size)
        except Exception:
            continue
        chars += sum(len(r[1]) for r in rows)
        entries += len(rows)
        full = chars >= 660000 or entries >= 4800
        print(json.dumps((path, rows, limited or full)), flush=True)
        if full:
            break


def _files(root, work, stats):
    todo = [(root, 0)]
    seen = 0
    while todo:
        folder, depth = todo.pop(0)
        try:
            with os.scandir(folder) as it:
                entries = list(itertools.islice(it, 3001 - seen))
        except OSError:
            stats['skipped'] += 1
            continue
        for entry in sorted(entries, key=lambda x: x.name.casefold()):
            seen += 1
            if seen > 3000:
                stats['limited'] = True
                return
            path = Path(entry.path)
            if path == work or _bad(path.name):
                if path.suffix.lower() in _DOCS:
                    stats['skipped'] += 1
                continue
            try:
                if entry.is_dir(follow_symlinks=False):
                    if depth < 4 and not _unsafe(path.lstat()):
                        todo.append((path, depth + 1))
                    elif depth >= 4:
                        stats['limited'] = True
                elif path.suffix.lower() in _DOCS:
                    yield path, _stamp(path)
            except (OSError, ValueError):
                stats['skipped'] += 1
        if seen == 3000 and todo:
            stats['limited'] = True
            break


def _contains(word, text):
    if re.fullmatch(r's\d{1,5}', word):
        return bool(re.search(r'(?<![a-z0-9])' + word + r'(?![a-z0-9])', text))
    return word in text


def _local(root, work, stats, lib, query):
    scope = (work, root)
    with _MUTEX:
        old = _CACHE.get(scope, {})
    plan = {}
    changed = []
    total = 0
    for path, stamp in _files(root, work, stats):
        size = stamp[1]
        if size > 5 * _MIB or total + size > 24 * _MIB or len(plan) >= 80:
            stats['skipped'] += 1
            stats['limited'] = True
            continue
        total += size
        plan[path] = stamp
        if path not in old or old[path][0] != stamp:
            changed.append((str(path), size))
    fresh = _read_batch(changed)
    data = {}
    nodes = []
    tags = collections.defaultdict(list)
    chars = 0
    for path, stamp in plan.items():
        try:
            if stamp != _stamp(path):
                raise ValueError
            if path in old and old[path][0] == stamp:
                rows, limited = old[path][1:]
                stats['cached'] += 1
            else:
                rows, limited = fresh[str(path)]
            if not rows:
                raise ValueError
        except (OSError, ValueError, KeyError):
            stats['skipped'] += 1
            continue
        if limited:
            stats['limited'] = True
        name = path.relative_to(root).as_posix()
        data[path] = (stamp, rows, limited)
        stats['scanned'] += 1
        for location, text in rows:
            node = dict(file=name, location=location, text=text, related=[])
            nodes.append(node)
            chars += len(text)
            key = _fold(text)
            for tag in sorted(set(_TAG.findall(key)))[:12]:
                tags[tag].append(len(nodes)-1)
            if 2 <= len(query) <= 30 and _contains(_fold(query), key):
                tags['共现词 ' + query].append(len(nodes)-1)
        if len(nodes) >= 4800 or chars >= 660000:
            stats['limited'] = True
            break
    with _MUTEX:
        _CACHE[scope] = data
        _CACHE.move_to_end(scope)
        while len(_CACHE) > 3:
            _CACHE.popitem(last=False)
    edges = []
    for tag, hits in tags.items():
        if len(edges) >= 12000:
            stats['limited'] = True
            break
        if 2 <= len(hits) <= 48:
            for a,b in itertools.combinations(hits, 2):
                if nodes[a]['file'] != nodes[b]['file']:
                    edges.append((a,b,tag if tag.startswith('共现词 ') else '同标记 ' + tag))
    _link(nodes, edges, lib, stats)
    return nodes


def _rank(nodes, query):
    query = _fold(query)
    parts = list(dict.fromkeys(re.findall(r'[\u3400-\u9fff]+|[a-z0-9_.+-]+', query)))[:14]
    if not parts:
        raise ValueError('请填写镜号、角色、产品名或检索关键词')
    phrases = list(dict.fromkeys(p[i:i + 2] for p in parts if len(p) >= 3 and p[0] >= '\u3400'
                                  for i in range(len(p) - 1)))[:36]
    def score(n):
        text = _fold(n['text'])
        body = text + ' ' + _fold(n['file'] + ' ' + n['location'])
        direct = sum(_contains(p, body) for p in parts)
        grams = sum(p in body for p in phrases)
        if not direct and (not grams or grams < min(2, len(phrases))):
            return 0
        return 9 * (query in text) + 3 * direct + grams + int(query in body)
    ranked = [(score(n), n) for n in nodes]
    hits = [n for v, n in sorted(ranked, key=lambda x: -x[0]) if v][:10]
    return hits


def lookup(w, folder, query):
    """Read one explicit local directory. Never mutates sources or calls a model."""
    if not isinstance(query, str) or not 0 < len(query.strip()) <= 160:
        raise ValueError('请输入检索关键词，最多 160 字')
    _rank([], query)
    root = _root(folder)
    work = Path(w.d) if getattr(w, 'd', None) else None
    if work and (root == work or work in root.parents):
        raise ValueError('请选择原始资料目录，不要选择当前工作台缓存')
    lib = _engine(getattr(w, 'tools', None))
    out = dict(mode='已有图谱', engine='本地', scanned=0, skipped=0, cached=0, limited=False)
    try:
        graph = _graph(root, out, lib)
    except (OSError, ValueError, RecursionError, OverflowError):
        graph = []
        out['skipped'] += 1
    hits = _rank(graph, query)
    if not hits:
        out.update(mode='文档关联', engine='本地', scanned=0)
        hits = _rank(_local(root, work, out, lib, query), query)
    out['matches'] = hits
    notes = []
    if graph and out['mode'] == '已有图谱':
        notes.append('使用已有图谱，标签和关系请对照源文件')
    if out['limited']:
        notes.append('已达到部分检索上限，建议缩小目录')
    if out['skipped']:
        notes.append('已跳过不可读、空白、私密或超限项')
    if not hits:
        notes.append('未找到匹配内容，请换关键词或缩小资料范围')
    out['mode'] = out['engine'] + ' · ' + out['mode']
    out['notice'] = '。'.join(notes)
    return out


if __name__ == '__main__':
    if sys.argv[1:2] == ['--neighbors'] and sys.flags.isolated:
        sys.path.insert(0, sys.argv[2])
        from graphify.paths import load_node_link_graph
        count, edges = json.load(sys.stdin)
        g = load_node_link_graph(dict(nodes=[dict(id=i) for i in range(count)],
                                      links=[dict(source=i,target=j) for i,j in edges]))
        print(json.dumps([list(g.neighbors(i)) for i in range(count)]))
    elif sys.argv[1:] == ['--read-batch'] and sys.flags.isolated:
        _worker()
    else:
        parser = argparse.ArgumentParser(description='查找已有 Graphify 索引或指定目录中的项目资料')
        parser.add_argument('--folder', required=True)
        parser.add_argument('--query', required=True)
        parser.add_argument('--tools', help='可信的 .director-tools 目录')
        args = parser.parse_args()
        try:
            print(json.dumps(lookup(args, args.folder, args.query), ensure_ascii=False, indent=2))
        except (OSError, ValueError) as error:
            parser.error(str(error))

