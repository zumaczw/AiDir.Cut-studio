"""Agent-side, visual-only link sampling using the panel's own reader and probe."""
import argparse, json, sys, tempfile
from pathlib import Path
from types import SimpleNamespace
import reference_link, reference_cut


def default_tools():
    import mcp
    try:
        return mcp.root().resolve().parent.parent / '.director-tools'
    except (OSError, ValueError):
        return Path(__file__).resolve().parents[2] / '.director-tools'


def collect(text, out, tools=None, level='auto'):
    out = Path(out).resolve()
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError('请指定空的参考分析目录，避免覆盖旧结果')
    tools = Path(tools).resolve() if tools else default_tools()
    w = SimpleNamespace(project=out, tools=tools)
    with tempfile.TemporaryDirectory(prefix='aidir-ref-') as tmp:
        media = Path(tmp) / 'reference.mp4'
        info = reference_link.fetch(text.strip(), media, tools=tools)
        meta, sheets = reference_cut.probe(w, media, level, online=True)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, sheet in enumerate(sheets, 1):
        p = out / f'contact-{i:02d}.jpg'
        with p.open('xb') as f:
            sheet.save(f, 'JPEG', quality=90)
        paths.append(str(p))
    return dict(meta, provider=info['provider'], visualOnly=True, sheets=paths)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description='从标准输入读取一条公开 HTTPS 视频链接，仅生成有时码的低分辨率分析图')
    p.add_argument('--out', required=True)
    p.add_argument('--tools', help='已安装的可信 .director-tools 目录')
    p.add_argument('--level', choices=['auto','low','medium','high'], default='auto')
    args = p.parse_args()
    try:
        text = sys.stdin.buffer.read(24577)
        if len(text) > 24576:
            raise ValueError('请只提供一条公开链接')
        result = collect(text.decode('utf-8-sig'), args.out, args.tools, args.level)
    except (ValueError, OSError, RuntimeError) as e:
        print(json.dumps({'error': str(e)}, ensure_ascii=False))
        sys.exit(1)
    print(json.dumps(result, ensure_ascii=False))
