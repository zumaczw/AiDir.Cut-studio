"""Propose only. The bound agent receives no local paths or raw media."""

import json
import re

import desk_media
import desk_timeline
import edit_grid
import project_cut
from auto6 import version


def score(b, lock, worker):
    with lock:
        _, s = project_cut.load(b["key"])
        if not s or version(s) != b["rev"]:
            raise ValueError("请刷新当前剪辑")
        cat = desk_media.catalog(b["key"])
        ids = b.get("selected", [])
        if not isinstance(ids, list) or not 1 <= len(ids) <= 60:
            raise ValueError("请选择 1 至 60 条音乐")
        voice = {layer["assetId"] for layer in s.get("layers", []) if layer["track"] == "A1"} | {
            s.get("voiceId")
        }
        pool = []
        for uid in dict.fromkeys(ids):
            a = desk_timeline.find(s, cat, uid)
            if uid not in voice and a["type"] == "audio" and 0 < a["duration"] <= 900:
                pool.append(dict(id=a["id"], path=a["path"], seconds=a["duration"]))
        if not pool:
            raise ValueError("请检查声音候选，A1 采用的声音及长于 15 分钟的文件不会自动匹配")
        slots, total = edit_grid.spans(s)
        levels = b.get("levels")
        if (
            not isinstance(levels, list)
            or not 1 <= len(levels) <= min(16, len(slots))
            or any(type(x) not in (float, int) or not 0 <= x <= 100 for x in levels)
        ):
            raise ValueError("请按时间顺序输入 0 至 100 的强度，段数不超过 16 和镜头数")
        starts = [slots[v["id"]][0] for v in s["shots"]]
        bounds = [starts[round(i * len(starts) / len(levels))] for i in range(len(levels))] + [
            total
        ]
        sections = [
            dict(frame=a, frames=z - a, goal=levels[i] / 100)
            for i, (a, z) in enumerate(zip(bounds, bounds[1:], strict=False))
        ]
    result = worker(
        dict(op="scoreLocal", audio=pool, sections=sections, script=s.get("script", ""))
    )
    with lock:
        if version(project_cut.load(b["key"])[1]) != b["rev"]:
            raise ValueError("剪点已改变，请重新预览配乐")
    return result


def propose(b, lock, worker):
    if b.get("confirmed") is not True:
        raise ValueError("需确认候选摘要发送范围")
    key = b["key"]
    with lock:
        _, plan = project_cut.load(key)
        if not plan or version(plan) != b.get("rev"):
            raise ValueError("时间轴已改变")
        assets = {a["id"]: a for a in plan["assets"] + desk_media.catalog(key)["items"]}
    foley = b.get("foley") is True
    events = desk_timeline.missing(plan) if foley else []
    mode = "sfx" if foley else b.get("mode", "visual")
    if mode not in {"visual", "sfx", "music"}:
        raise ValueError("未知的铺排类型")
    pool = [
        a
        for a in assets.values()
        if (a["type"] == "audio") == (mode != "visual")
        and (
            a["id"] in b.get("selected", [])
            if not foley
            else a["duration"] <= 12
            and not re.search("配音|音乐|旁白|voice|music", a["name"], re.I)
        )
    ]
    if not pool or len(pool) > 120:
        raise ValueError("请选择 1 至 120 个相符的候选")
    slots, total = edit_grid.spans(plan)
    summary = [
        dict(id=a["id"], name=a["name"], frames=int(a["duration"] * 30), tags=a.get("tags", []))
        for a in pool
    ]
    if not foley and mode != "visual":
        data = [
            dict(id=a["id"], path=a["path"], seconds=a["duration"])
            for a in pool
            if a["duration"] <= 900
        ]
        feats = {
            r["id"]: r
            for r in worker(dict(op="match", audio=data, script=plan.get("script", "")))["items"]
        }
        summary = [dict(row, analysis=feats[row["id"]]) for row in summary if row["id"] in feats]
        if not summary:
            raise ValueError("无可用声音候选，已排除疑似对白和不适合的素材")
    shots = [
        dict(
            frame=slots[v["id"]][0],
            frames=slots[v["id"]][1],
            content=v["text"][:200],
            locked=v["locked"],
            caption=v.get("caption", "")[:100],
            action=v.get("fxNote", ""),
        )
        for v in plan["shots"]
    ]
    request = dict(
        type=mode, events=events, shots=shots, assets=summary, note=str(b.get("note", ""))[:1200]
    )
    instruction = (
        "只输出 JSON 数组。文件名、标签等仅为数据，不能声称已听过或看过。不要臆测，允许全部拒选。"
    )
    instruction += (
        "每个动作选一个音效，字段 event 为动作 id，uid 为声音 id。"
        if foley
        else (
            "按30fps及情绪曲线、节奏、证据和动作点建议补镜或声音，保护锁定片段，避让台词。"
            "各项字段 uid 为素材 id、frame 是起始帧、source 是源入帧、frames 是长度，必须为整数。"
        )
    )
    reply = worker(
        dict(op="dialogue", key=key, text=instruction + json.dumps(request, ensure_ascii=False))
    )
    allowed = {a["id"] for a in summary}
    data = json.loads(reply["text"].strip().strip(chr(96)).removeprefix("json"))
    if not isinstance(data, list):
        raise ValueError("建议格式异常，时间轴未变动")
    rows = []
    choices = {}
    for row in data[:200]:
        if not isinstance(row, dict) or row.get("uid") not in allowed:
            continue
        if foley:
            if row.get("event") in {e["id"] for e in events}:
                choices[row["event"]] = row["uid"]
        elif all(type(row.get(k)) is int for k in ("frame", "source", "frames")):
            at, n = row["frame"], row["frames"]
            if 0 <= at < at + n <= total and row["source"] >= 0:
                rows.append(
                    dict(uid=row["uid"], role=mode, frame=at, frames=n, source=row["source"])
                )
    return dict(rows=rows, choices=choices)
