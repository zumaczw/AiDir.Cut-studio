"""Run in the isolated Skill interpreter. No host commands, PR storage or model fallback."""

import hashlib
import json
import math
import re
from pathlib import Path

import art
import clockrate
import commercial as cm
import editable as e
import visual_memory as vm
from project_chat import save
from workflow import check

RATIOS = {"16:9": (1920, 1080), "9:16": (1080, 1920), "1:1": (1080, 1080), "2:1": (1920, 960)}
AXES = list(art.AXES)


def code_hash(p):
    return hashlib.sha256(
        b"".join((p / name).read_bytes() for name in ("index.jsx", "Design.jsx", "package.json"))
    ).hexdigest()


def bind(p, meta, urls):
    """Refresh expiring in-memory media leases without embedding the original media."""
    if not meta.get("images"):
        return
    if len(urls) != len(meta["images"]):
        raise ValueError("本工程所用图片需要重新关联")
    paired = dict(zip(meta["images"], urls, strict=True))
    if (p / "commercial.json").exists():
        spec = e.read(p / "commercial.json")
        value = paired if spec["kind"] in cm.FORMATS else urls[0]
        if spec.get("asset") != value:
            save(p / "commercial.json", dict(spec, asset=value))
    else:
        save(p / "linked.json", {"image": urls[0]})


def register(p, kind, images, urls, pulse=None):
    if kind in e.CINE and images:
        source = (p / "Design.jsx").read_text("utf8")
        source = source.replace(
            'const ASSET=""', "import linked from './linked.json'\nconst ASSET=linked.image"
        )
        source = source.replace("im.src=ASSET", "im.crossOrigin='anonymous';im.src=ASSET")
        (p / "Design.jsx").write_text(source, encoding="utf8")
    meta = dict(kind=kind, images=images, code=code_hash(p))
    if kind == "声音脉冲" and pulse:
        meta["pulse"] = pulse
    save(p / "studio.json", meta)
    bind(p, meta, urls)
    return p


def revision(p):
    # Expiring link URLs are transport, not artistic changes.
    cmdata = e.read(p / "commercial.json") if (p / "commercial.json").exists() else {}
    if cmdata.get("kind") != "声音脉冲":
        cmdata.pop("asset", None)
    return hashlib.sha256(
        json.dumps(
            [
                code_hash(p),
                e.read(p / "params.json"),
                e.read(p / "studio.json"),
                e.read(p / "format.json"),
                cmdata,
            ],
            sort_keys=True,
        ).encode()
    ).hexdigest()


def info(p):
    meta = e.read(p / "studio.json")
    params = e.read(p / "params.json")
    cfg = e.read(p / "format.json")
    return dict(
        id=p.name,
        kind=meta["kind"],
        pulse=meta.get("pulse"),
        text=params["主文案"],
        seconds=params["时长秒"],
        frames=round(params["时长秒"] * cfg["fps"]),
        alpha=bool(params.get("透明通道")),
        folder=str(p),
        modified=code_hash(p) != meta["code"],
        axes={k: params[k] for k in AXES if k in params},
        issues=art.audit(params),
        sourceHash=code_hash(p),
        rev=revision(p),
        updated=p.stat().st_mtime,
    )


def configure(w, x, p):
    name = x["kind"]
    check(name in e.CINE + cm.MOTION + cm.TYPE, "未知动画类型")
    seconds = float(x.get("seconds", 4))
    body = str(x.get("text", "")).strip()
    check(0.1 <= seconds <= 15 and len(body) <= 160, "动画时长 0.1 至 15 秒，文案最多 160 字")
    if name in cm.TYPE:
        check(body and seconds <= 5, "花字需要原文，最长 5 秒")
    if name in ("数字冲击", "数据叙事动画"):
        check(re.search(r"\d", body), "请填写真实数字")
    if name in art.UI + art.TYPE:
        check(len(re.split(r"[|｜\n]", body)) <= 6, "交互场景最多六条信息")
    focus = x.get("focus", [34, 43])
    check(
        isinstance(focus, list)
        and len(focus) == 2
        and all(type(n) is int and 5 <= n <= 95 for n in focus),
        "聚焦点应在 5% 至 95%",
    )
    speed = float(x.get("speed", 1))
    check(0.6 <= speed <= 2, "动画速度为 0.6 至 2 倍")
    p.update(
        镜头=name,
        时长秒=seconds,
        透明通道=name in cm.TYPE or x.get("alpha") is True,
        动画速度=speed,
        锚点X=focus[0],
        锚点Y=focus[1],
        反向=x.get("reverse") is True,
        循环=name == "无缝循环动画",
        主文案=body,
        副标题=str(x.get("sub", ""))[:120],
        品牌署名="",
        关键词="",
    )
    if name == "关键词重构":
        p["关键词"] = re.split(r"[，。！？\s]+", body.strip("，。！？ "))[-1][-5:]
    art.defaults(p, name, w)
    if name == "声音脉冲":
        import sound

        sound.get = lambda _: (None, dict(rev="local", items=[dict(path=x["audioPath"])]))
        return cm.pulse_asset(
            w, dict(pulse=dict(index=0, rev="local", start=x.get("offset", 0))), seconds
        )
    return ""


def revise(w, p, x):
    if x.get("proposal"):
        import astra

        # The host already obtained a structured answer through the bound Agent.
        astra.select = lambda _: None
        astra.single = lambda *args, **kw: x["proposal"]
    draft, note = art.polish(
        w,
        p,
        dict(
            mode=x.get("mode", "自动优化"),
            agent=bool(x.get("proposal")),
            note=x.get("note", ""),
            axes=x.get("axes", {}),
        ),
    )
    return draft, note


def run(b, w):
    import animation_audio

    x = b["data"]
    op = x["action"]
    w.scope = b["key"]
    w.d = Path(b["folder"])
    e.HOME = Path(b["env"]).resolve()
    check(re.fullmatch(r"[a-f0-9]{32}", w.scope), "项目无效")
    size = RATIOS.get(x.get("ratio", "16:9"))
    check(size, "请选择工作台画幅")
    clockrate.configure(8467200000, f"{size[0]}x{size[1]}")
    brand = b.get("brand") or {}
    vm.profile = lambda _: brand
    vm.root = lambda _: Path(b["library"])
    if op == "catalog":
        return dict(
            formats={k: v[1].split("|") for k, v in cm.FORMATS.items()},
            motions=cm.MOTION,
            titles=cm.TYPE,
            cinema=e.CINE,
            modes=art.MODES,
            presets=art.UI,
            axes=AXES,
        )
    if op == "direction":
        import shot_design

        text = str(x.get("text", ""))[:8000]
        rows = x.get("shots") or []
        plan = dict(shots=[dict(desc=v, original=v, line="", voice="", move="") for v in rows])
        return dict(
            recipe=cm.recipe(text),
            guide=art.guide(text),
            axes=art.axes(text),
            boards=[
                dict(design=shot_design.design(plan, i), route=vm.classify(v)[0])
                for i, v in enumerate(rows)
            ],
        )
    if op == "list":
        items = []
        for f in sorted(
            (e.HOME / "projects" / w.scope).glob("*/studio.json"),
            key=lambda a: a.stat().st_mtime,
            reverse=True,
        ):
            try:
                p = e.folder(w.scope, f.parent.name)
                items.append(info(p))
            except (ValueError, OSError, KeyError, TypeError):
                continue
        return dict(items=items)
    urls = b.get("urls", [])
    images = b.get("images", {})
    if op == "create":
        kind = x.get("kind", "")
        if kind in cm.FORMATS:
            params = {k: x.get(k, "") for k in ("text", "sub", "body", "weights", "table", "excel")}
            paths, errors = cm.campaign(w, dict(params, format=kind, seconds=x.get("seconds", 20)))
            for p in paths:
                register(p, e.read(p / "commercial.json")["kind"], images, urls)
        else:
            params = {}
            if brand.get("font"):
                params["字体"] = brand["font"]
            for label, color in zip(
                ["强调色", "背景色", "文字色"], brand.get("colors", []), strict=False
            ):
                params[label] = color
            asset = configure(w, x, params)
            paths = [
                register(
                    e.create(w.scope, params, *size, 30, asset), kind, images, urls, x.get("pulse")
                )
            ]
            errors = []
        return dict(drafts=[info(p) for p in paths], errors=errors)
    if op == "reuse":
        src = b["template"]
        v = src["params"]
        kind = src["kind"]
        check(kind in [*cm.FORMATS, *cm.TYPE, *cm.MOTION, *e.CINE], "模板已不兼容")
        if x.get("text"):
            v["主文案"] = str(x["text"])[:160]
        if kind == "声音脉冲":
            pulse = configure(w, dict(x, kind=kind, text=v["主文案"], seconds=v["时长秒"]), {})
        else:
            pulse = ""
        p = register(
            e.create(w.scope, dict(v, 镜头=kind), *size, 30, pulse),
            kind,
            images,
            urls,
            x.get("pulse"),
        )
        return dict(drafts=[info(p)], errors=[])
    p = e.folder(w.scope, x["id"])
    check((p / "studio.json").is_file(), "未找到本项目的源工程")
    meta = e.read(p / "studio.json")
    if op == "source":
        return dict(
            source=(p / "Design.jsx").read_text("utf8"),
            entry=(p / "index.jsx").read_text("utf8"),
            draft=info(p),
        )
    e.sync(p)
    cfg = e.read(p / "params.json")
    check(isinstance(cfg["主文案"], str) and math.isfinite(cfg["时长秒"]), "Studio 参数无效")
    if op == "read":
        return dict(draft=info(p), params=cfg)
    if op == "store":
        return dict(kind=meta["kind"], params=cfg)
    authorized = meta["code"] == code_hash(p) or x.get("approvedHash") == code_hash(p)
    check(authorized, "工程源码已更改，请先审阅并确认信任")
    bind(p, meta, urls)
    if op == "polish":
        new, note = revise(w, p, x)
        return dict(draft=info(new), note=note)
    if op == "open":
        return dict(url=e.preview(p, lambda _: None), draft=info(p))
    if op == "snapshot":
        if meta["kind"] == "声音脉冲":
            check(
                meta.get("pulse") and round(cfg["时长秒"] * 30) == meta["pulse"]["frames"],
                "时长已变化或缺少声音记录，请按本版时长重新读取声音",
            )
        check(x.get("confirmed") is True and (p / ".port").exists(), "请先在 Studio 预览并确认渲染")
        check(meta["kind"] not in cm.TYPE or cfg["时长秒"] <= 5, "花字不能超过 5 秒")
        check(meta["kind"] != "声音脉冲" or cfg["时长秒"] <= 15, "声音脉冲最长 15 秒")
        check(str(x.get("rev", "")) == revision(p), "参数或源码已更新，请读取最新参数后再确认")
        spec = e.read(p / "commercial.json") if (p / "commercial.json").exists() else {}
        draft = info(p)
        events = animation_audio.events(meta["kind"], cfg, draft["frames"], spec)
        diff = e.read(p / "refine.json") if (p / "refine.json").is_file() else {}
        if diff:
            diff = dict(
                kind=meta["kind"],
                mode=str(diff.get("mode", ""))[:40],
                before={k: diff.get("before", {}).get(k) for k in AXES},
                after=draft["axes"],
            )
        return dict(draft=draft, format=e.read(p / "format.json"), events=events, refine=diff)
    raise ValueError("未知源工程操作")
