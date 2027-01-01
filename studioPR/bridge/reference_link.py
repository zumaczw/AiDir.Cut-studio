"""Opt-in reference video intake. No cookies, shell, persistence or automatic scouting."""
from __future__ import annotations

import contextlib
import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import ssl
import subprocess
import sys
import tempfile
import time
from urllib.parse import parse_qs, quote, unquote, urljoin, urlsplit

LIMIT = 512 * 1024 ** 2
DEADLINE = 90
FALLBACK = '请改用公开 HTTPS 视频直链，或上传你有权使用的本地参考视频。'
_BILI = {'bilibili.com', 'www.bilibili.com', 'm.bilibili.com'}
_YT = {'youtube.com', 'www.youtube.com', 'm.youtube.com', 'youtu.be'}
_SHORT = {'b23.tv', 'www.b23.tv'}
_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'


class LinkError(ValueError):
    """Only fixed, local messages may cross the child process boundary."""


def _require(ok, message='链接格式无效'):
    if not ok:
        raise LinkError(message)


def _parse(url):
    _require(isinstance(url, str) and 0 < len(url) <= 8192)
    _require(not re.search(r'[\x00-\x20\x7f\\]', url))
    try:
        p = urlsplit(url)
        host = (p.hostname or '').encode('idna').decode('ascii').lower()
        port = p.port
    except (ValueError, UnicodeError):
        raise LinkError('链接格式无效') from None
    _require(p.scheme == 'https' and port in (None, 443) and p.username is None and p.password is None,
             '只支持无账号信息的 HTTPS 链接')
    _require(len(host) <= 253 and '.' in host and not host.endswith(('.local', '.localhost', '.internal', '.lan'))
             and all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', label) for label in host.split('.'))
             and not host.rsplit('.', 1)[-1].isdigit(), '仅支持公开域名')
    _require(not re.search(r'[\x00-\x1f\x7f\\]', unquote(p.path)))
    return host, p


def _share(text):
    _require(isinstance(text, str) and len(text) <= 12000)
    urls = re.findall(r'https://[^\s<>"“”「」【】《》，。！？；、]+', text, re.I)
    _require(len(urls) == 1, '请一次粘贴一条 HTTPS 参考视频链接')
    url = urls[0].rstrip('.,;!，。)）]』')
    _parse(url)
    return url


def _public(value):
    try:
        ip = ipaddress.ip_address(value)
    except ValueError:
        return False
    return (ip.is_global and not ip.is_loopback and not ip.is_reserved and not ip.is_multicast
            and not ip.is_link_local and not ip.is_unspecified
            and (ip.version == 4 or (not ip.ipv4_mapped and not ip.sixtofour and not ip.teredo
                 and ip not in ipaddress.ip_network('64:ff9b::/96'))))


# Windows clients sometimes synthesize DNS answers in 198.18/15. They are
# not public IPs. Never dial these addresses. Use the user's system HTTPS
# tunnel only for recognized video origins; verify TLS to the real hostname.
_MEDIA_DOMAINS = ('bilibili.com', 'b23.tv', 'bilivideo.com', 'bilivideo.cn', 'hdslb.com',
                  'youtube.com', 'youtu.be', 'youtubei.googleapis.com', 'googlevideo.com',
                  'ytimg.com', 'youtube-nocookie.com', 'developer.mozilla.org',
                  'interactive-examples.mdn.mozilla.net', 'videos.pexels.com',
                  'cdn.pixabay.com', 'videos.pixabay.com', 'vimeocdn.com')
_FAKE_NET = ipaddress.ip_network('198.18.0.0/15')


def _media_origin(host):
    return any(host == root or host.endswith('.' + root) for root in _MEDIA_DOMAINS)


def _system_tunnel(host):
    if sys.platform != 'win32' or not _media_origin(host):
        return None
    import urllib.request
    try:
        proxy = urlsplit(urllib.request.getproxies_registry().get('https', ''))
        if (proxy.scheme != 'http' or not proxy.port or proxy.username is not None
                or proxy.password is not None or proxy.hostname not in ('127.0.0.1', 'localhost')
                or proxy.path not in ('', '/') or proxy.fragment or proxy.query):
            return None
        answers = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP)
        if answers and all(ipaddress.ip_address(a[4][0]) in _FAKE_NET for a in answers):
            return ('127.0.0.1', proxy.port)
    except (OSError, ValueError, AttributeError):
        pass
    return None


def _connect(host, timeout):
    # Connect to the checked address, never resolve the hostname a second time.
    answers = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP)
    _require(answers and all(_public(a[4][0]) for a in answers), '禁止访问本机或私有网络')
    for family, kind, proto, _, address in answers[:4]:
        channel = socket.socket(family, kind, proto)
        try:
            channel.settimeout(timeout)
            channel.connect(address)
            return channel
        except OSError:
            channel.close()
    raise LinkError('参考站点连接失败')


@contextlib.contextmanager
def _open(url, headers):
    host, p = _parse(url)
    path = quote(p.path or '/', safe="/%:@!$&'()*+,;=-._~")
    if p.query:
        path += '?' + quote(p.query, safe="/%?:@!$&'()*+,;=-._~")
    ctx = ssl.create_default_context()
    tunnel = _system_tunnel(host)
    if tunnel:
        connection = http.client.HTTPSConnection(*tunnel, context=ctx, timeout=10)
        try:
            connection.set_tunnel(host, 443)
            connection.request('GET', path, headers=headers)
            with connection.getresponse() as response:
                yield response
        finally:
            connection.close()
        return
    connection = http.client.HTTPSConnection(host, context=ctx, timeout=10)
    try:
        with _connect(host, 10) as raw:
            connection.sock = ctx.wrap_socket(raw, server_hostname=host)
            connection.request('GET', path, headers=headers)
            with connection.getresponse() as response:
                yield response
    finally:
        connection.close()


def _platform(url):
    host, p = _parse(url)
    if host in _YT:
        if p.path == '/watch':
            ident = parse_qs(p.query).get('v', [''])[0]
        elif host == 'youtu.be':
            ident = p.path.strip('/')
        else:
            ident = re.sub(r'^/(?:shorts|embed|live)/', '', p.path).rstrip('/')
        _require(re.fullmatch(r'[\w-]{11}', ident, re.ASCII), '请选择单条公开视频')
        return 'YouTube', 'https://www.youtube.com/watch?v=' + ident
    if host in _BILI:
        match = re.fullmatch(r'/video/(BV[a-zA-Z0-9]{10}|av\d{1,16})/?', p.path, re.I)
        _require(match, '请选择 B 站单条公开视频')
        page = parse_qs(p.query).get('p', [''])[0]
        return 'B站', 'https://www.bilibili.com/video/' + match[1] + ('?p=' + page if re.fullmatch('[1-9][0-9]{0,3}', page) else '')
    _require(host != 'music.youtube.com' and not re.search(r'\.(mp3|flac|wav|ogg|aac|m4a|m3u8|mpd)$', p.path, re.I),
             '不支持歌曲、音频或播放清单链接')
    return None


def _metadata(canonical, tools):
    # Only canonical watch URLs reach the two site extractors. This runs exclusively
    # in the short-lived isolated worker. No ambient browser cookies, user options
    # or third-party downloader plugins. Limit all extractor sockets to public TLS.
    dependency = Path(tools) / 'reach-py'
    if (dependency / 'yt_dlp' / '__init__.py').is_file():
        sys.path.insert(0, os.fspath(dependency))
    try:
        from yt_dlp import YoutubeDL
    except ImportError:
        raise LinkError('本机缺少 Agent-Reach 视频解析依赖') from None
    tunnel = _system_tunnel(_parse(canonical)[0])
    def check_socket(event, args):
        if event == 'socket.connect':
            address = args[1]
            if tunnel and address == tunnel:
                return
            _require(isinstance(address, tuple) and address[1] == 443 and _public(address[0]), '仅允许公开 HTTPS 站点')
        if tunnel and event == 'http.client.send':
            data = args[1]
            if isinstance(data, bytes) and data.startswith(b'CONNECT '):
                dest = data.split(b' ', 2)[1].decode('ascii').lower()
                _require(dest.endswith(':443') and _media_origin(dest[:-4]), '平台跳转不支持')
    sys.addaudithook(check_socket)
    class Resolver(YoutubeDL):
        def urlopen(self, req):
            target, _ = _parse(req if isinstance(req, str) else req.url)
            _require(not tunnel or _media_origin(target), '平台跳转不支持')
            return super().urlopen(req)
    opts = dict(quiet=True, no_warnings=True, noprogress=True, skip_download=True,
                noplaylist=True, cachedir=False, proxy=('http://%s:%s' % tunnel if tunnel else ''), js_runtimes={}, remote_components=[],
                socket_timeout=8, retries=0, extractor_retries=0, geo_bypass=False,
                allowed_extractors=['Youtube', 'BiliBili'], compat_opts={'no-external-downloader-progress'})
    try:
        with Resolver(opts) as ydl:
            return ydl.extract_info(canonical, download=False, process=False)
    except LinkError:
        raise
    except Exception as exc:
        # Return only fixed text. Downloader errors may include signed URLs.
        if re.search(r'sign[ -]?in|confirm you|login|captcha|not a bot|登录|人机验证', str(exc), re.I):
            raise LinkError('平台要求登录或人机验证，无法匿名读取') from None
        raise LinkError('平台暂时无法读取这条视频') from None


def _format(info):
    _require(isinstance(info, dict) and info.get('_type', 'video') == 'video' and not info.get('is_live')
             and not info.get('has_drm') and info.get('availability') in ('public', 'unlisted', None),
             '需要登录、受保护或直播内容不支持')
    categories = {str(x).casefold() for x in info.get('categories') or []}
    _require(not categories.intersection({'音乐', 'music'}) and not info.get('track'), '不支持音乐作品链接')
    _require(float(info.get('duration') or 0) <= 300, '请选用 5 分钟以内的视频片段')
    options = []
    for item in info.get('formats') or [info]:
        if (not item.get('url', '').startswith('https://') or item.get('vcodec') == 'none'
                or item.get('has_drm') or item.get('fragments') or item.get('ext') != 'mp4'
                or item.get('protocol') not in (None, 'https') or item.get('manifest_url')
                or (item.get('filesize') or item.get('filesize_approx') or 0) > LIMIT):
            continue
        _parse(item['url'])
        height = int(item.get('height') or 1080)
        # Prefer a small video-only stream for visual inspection. Never request
        # separate audio, playlists or merge a pair of platform downloads.
        options.append(((item.get('acodec') != 'none', abs(height - 360), item.get('filesize') or LIMIT), item))
    _require(options, '找不到可直接分析的 MP4 视频流')
    return min(options, key=lambda v: v[0])[1]


def _boxes(file, begin, end):
    # MP4 box walk bounded both by the input size and an explicit box limit.
    for _ in range(4096):
        if begin + 8 > end:
            return
        file.seek(begin)
        header = file.read(8)
        size = int.from_bytes(header[:4], 'big')
        data = begin + 8
        if size == 1:
            size = int.from_bytes(file.read(8), 'big')
            data += 8
        elif not size:
            size = end - begin
        _require(data <= begin + size <= end, '视频容器不完整')
        yield header[4:8], data, begin + size
        begin += size
    raise LinkError('视频容器结构异常')


def _movie(path):
    video = content = False
    with path.open('rb') as file:
        for box, start, end in _boxes(file, 0, path.stat().st_size):
            if box == b'mdat' and end > start:
                content = True
            if box != b'moov':
                continue
            for kind, x, y in _boxes(file, start, end):
                if kind == b'mvhd':
                    file.seek(x)
                    raw = file.read(32)
                    pos, size = (20, 8) if raw[:1] == b'\x01' else (12, 4)
                    scale = int.from_bytes(raw[pos:pos+4], 'big')
                    duration = int.from_bytes(raw[pos+4:pos+4+size], 'big')
                    _require(not scale or duration <= scale*300, '请选用 5 分钟以内的视频片段')
                if kind == b'trak':
                    for item, a, b in _boxes(file, x, y):
                        if item == b'mdia':
                            for tag, at, stop in _boxes(file, a, b):
                                if tag == b'hdlr' and at + 12 <= stop:
                                    file.seek(at + 8)
                                    video |= file.read(4) == b'vide'
    _require(video and content, '没有找到可分析的 MP4 视频画面')


def _fetch(url, dest, tools):
    headers = {'User-Agent': _AGENT, 'Accept-Encoding': 'identity'}
    provider = '视频直链'
    started = time.monotonic()
    for _ in range(7):
        host, p = _parse(url)
        if provider == '视频直链':
            site = _platform(url)
            if site:
                provider, canonical = site
                fmt = _format(_metadata(canonical, tools))
                url = fmt['url']
                if provider == 'B站':
                    headers['Referer'] = 'https://www.bilibili.com/'
                ua = (fmt.get('http_headers') or {}).get('User-Agent')
                if ua and re.fullmatch(r'[\x20-\x7e]{1,512}', ua):
                    headers['User-Agent'] = ua
                continue
        with _open(url, headers) as response:
            if response.status in (301, 302, 303, 307, 308):
                location = response.getheader('Location')
                _require(location, '参考站点返回空跳转')
                url = urljoin(url, location)
                next_host, _ = _parse(url)
                if host in _SHORT:
                    _require(next_host in _BILI | _SHORT, 'B 站短链接异常')
                continue
            _require(response.status == 200, '参考视频不可直接读取或需要登录')
            mime = (response.getheader('Content-Type') or '').split(';')[0].strip().lower()
            _require(mime in ('video/mp4', 'video/quicktime', 'application/octet-stream', 'binary/octet-stream', ''),
                     '链接指向网页、音频或不支持的视频格式')
            length = int(response.getheader('Content-Length') or 0)
            _require(0 <= length <= LIMIT, '参考视频超过 512 MB')
            first = response.read(12)
            _require(first[4:8] == b'ftyp', '链接没有返回可识别的 MP4 视频')
            count = len(first)
            with dest.open('wb') as stream:
                stream.write(first)
                while True:
                    _require(time.monotonic() - started < DEADLINE, '读取视频超时')
                    chunk = response.read(min(256 * 1024, LIMIT - count + 1))
                    if not chunk:
                        break
                    count += len(chunk)
                    _require(count <= LIMIT, '参考视频超过 512 MB')
                    stream.write(chunk)
            _require(not length or length == count, '参考视频下载不完整')
        _movie(dest)
        return {'label': provider + '参考.mp4', 'provider': provider, 'size': count}
    raise LinkError('参考链接跳转过多')


def fetch(url, dest, *, tools=None):
    """Read one user-provided reference into a new caller-owned temporary file."""
    dest = Path(dest).resolve()
    base = Path(tools).resolve() if tools is not None else Path(__file__).resolve().parents[2] / '.director-tools'
    try:
        url = _share(url)
        _require(not dest.exists(), '临时文件路径已占用')
        # Keep signed URLs off the command line. A process boundary bounds DNS,
        # TLS, extractor and slow response time together. No user configs or logs.
        with tempfile.TemporaryDirectory(dir=dest.parent) as work:
            env = {key: os.environ[key] for key in ('SYSTEMROOT', 'WINDIR', 'SYSTEMDRIVE', 'LANG', 'LC_ALL') if key in os.environ}
            env.update(TMP=work, TEMP=work, HOME=work, USERPROFILE=work, LOCALAPPDATA=work, APPDATA=work, YTDLP_NO_PLUGINS='1')
            out = Path(work) / 'video.mp4'
            result = subprocess.run([sys.executable, '-I', '-B', str(Path(__file__).resolve()), '--worker'],
                input=json.dumps([url, str(out), str(base)]).encode('ascii'), cwd=work,
                env=env, capture_output=True, timeout=DEADLINE, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            _require(result.returncode == 0 and result.stdout, '参考链接读取失败')
            info = json.loads(result.stdout)
            if info.get('error'):
                raise LinkError(info['error'])
            _require(out.is_file() and out.stat().st_size == info['size'] and not dest.exists(), '参考视频临时文件异常')
            out.rename(dest)
            return info
    except LinkError as exc:
        raise ValueError(str(exc) + '。' + FALLBACK) from None
    except subprocess.TimeoutExpired:
        raise ValueError('参考视频读取超时。' + FALLBACK) from None
    except (OSError, ValueError, KeyError, TypeError):
        raise ValueError('参考视频临时文件不可用。' + FALLBACK) from None


if __name__ == '__main__' and sys.argv[1:] == ['--worker']:
    try:
        url, dest, tools = json.load(sys.stdin)
        with contextlib.redirect_stdout(sys.stderr):
            response = _fetch(url, Path(dest), tools)
    except LinkError as error:
        response = dict(error=str(error))
    except Exception:
        response = dict(error='站点不支持、网络受限或视频不可用')
    print(json.dumps(response))
