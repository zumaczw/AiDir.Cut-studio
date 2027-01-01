"""Read linked audio on the studio host. Local reference analysis only."""
import subprocess

import project_cut
from core import ff, stamp
from desk_media import catalog


def resolve(key, uid):
    _, plan = project_cut.load(key)
    # A relinked catalog item takes precedence over a stale copy in the cut.
    ref = next((a for a in catalog(key)['items'] + (plan or {}).get('assets', [])
                if a['id'] == uid), None)
    if not ref or ref.get('type') != 'audio':
        raise ValueError('参考音频未关联到本项目，请重新选择。')
    return ref


def verify(ref):
    try:
        if stamp(ref['path']) != ref['stamp']:
            raise ValueError('参考音频已变动，请重新关联后检查。')
    except (OSError, KeyError) as exc:
        raise ValueError('无法读取原位置的参考音频，请检查磁盘、权限或重新关联。') from exc


def analyze(ref):
    import numpy as np
    verify(ref)
    offset, length = 0, 90
    if ref.get("span"):
        first, last = map(int, ref["span"])
        if first < 0 or not 120000 <= last - first <= 360000:
            raise ValueError("请选取 5 至 15 秒样声")
        offset, length = first / 24000, (last - first) / 24000
    try:
        raw = subprocess.run([
            str(ff), '-v', 'error', '-nostdin', '-xerror', '-threads', '2',
            '-protocol_whitelist','file,pipe','-ss',str(offset),'-i', ref['path'],
                 '-map', '0:a:0', '-t', str(length), '-ar', '16000',
            '-ac', '1', '-f', 's16le', 'pipe:1'
        ], capture_output=True, check=True, timeout=35,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout
    except subprocess.TimeoutExpired as exc:
        raise ValueError('本机读取参考音频超时，请检查文件是否可用。') from exc
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ValueError('本机无法解码参考音频，请检查音轨或文件是否损坏。') from exc
    verify(ref)
    # 20 ms RMS bins. Only numeric summaries leave the local decoder.
    x = np.frombuffer(raw, dtype='<i2').astype('float32') / 32768
    if len(x) < 8000:
        raise ValueError('参考音频不足半秒，无法分析停顿。')
    rms = np.sqrt(np.mean(x[:len(x)//320*320].reshape(-1, 320)**2, axis=1))
    peak = float(np.percentile(rms, 98))
    if peak < .0003:
        raise ValueError('参考音频中没有检测到足够的有效声音。')
    active = rms > max(peak * .085, .0002)
    hits = np.flatnonzero(active)
    holes = np.diff(hits)-1
    gaps = holes[holes >= 9] * .02
    levels = 20*np.log10(rms[active])
    dynamic = float(np.percentile(levels, 90)-np.percentile(levels, 10))
    return dict(seconds=round(len(x)/16000, 2), truncated=ref.get('duration',0)>90.01,
                pauses=int(len(gaps)), pauseMs=int(round(float(np.median(gaps))*1000)) if len(gaps) else 0,
                activePercent=round(float(active.mean())*100), dynamicsDb=round(dynamic,1))


def read_voices():
    """Block previously published clients from requesting a remote narration service."""
    from voice_suite import QWEN_ONLY

    raise ValueError(QWEN_ONLY)
