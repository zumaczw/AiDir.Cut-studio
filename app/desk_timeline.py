"""Revision-checked edits to workbench tracks, independent of any external NLE."""

import re
import uuid

import edit_grid
from core import stamp

SOUNDS = {
    "点击": "点击|鼠标|click|tap",
    "输入": "键盘|打字|typing|keyboard",
    "通知": "通知|消息|提示音|message|notify|notification",
    "弹出": "弹出|气泡|pop",
    "滑动": "滑动|转场|掠过|whoosh|swipe",
    "冲击": "冲击|撞击|重击|impact|hit",
    "揭晓": "揭晓|标志|logo|reveal",
    "数字": "计数|滴答|tick",
}


def find(s, catalog, uid):
    a = next((a for a in s["assets"] + catalog["items"] if a["id"] == uid), None)
    if not a or stamp(a["path"]) != a["stamp"]:
        raise ValueError("素材未登记或已变动")
    return a


def add(s, a, at, n, role, source=0, **kw):
    slots, total = edit_grid.spans(s)
    if not 0 <= at < at + n <= total:
        raise ValueError("播放头到片尾不足以容纳完整素材，已保留候选")
    if any(
        v["locked"] and start < at + n and start + length > at
        for v in s["shots"]
        for start, length in [slots[v["id"]]]
    ):
        raise ValueError("目标区间包含锁定镜头")
    if a["type"] != "image" and (source < 0 or source + n > int(a["duration"] * 30 + 0.03)):
        raise ValueError("素材余量不足")
    row = dict(uid=uuid.uuid4().hex, assetId=a["id"], role=role, inSec=source / 30, gain=1, **kw)
    occupied = edit_grid.occupied(s)
    prefix = "A" if a["type"] == "audio" else "V"
    highest = max(
        [
            int(layer[1:])
            for layer, spans in occupied.items()
            if layer.startswith(prefix) and any(z > at and y < at + n for y, z in spans)
        ]
        + [1]
    )
    lane = max(highest + 1, 3 if role == "music" else 2)
    if role == "freeVoice":
        lane = 1
        while any(z > at and y < at + n for y, z in occupied.get("A" + str(lane), ())):
            lane += 1
    edit_grid.place(s, row, a, at, n, prefix + str(lane))
    if all(v["id"] != a["id"] for v in s["assets"]):
        s["assets"].append(a)
    s.setdefault("layers", []).append(row)
    return row


def missing(s):
    items = []
    for layer in s.get("layers", []):
        for i, (offset, name) in enumerate(layer.get("events", [])):
            if i not in layer.get("handled", []) and 0 <= offset < round(layer["duration"] * 30):
                items.append(
                    dict(
                        id=layer["uid"] + ":" + str(i),
                        at=round(layer["start"] * 30) + offset,
                        name=name,
                    )
                )
    return items


def match(s, catalog, only=None, choices=None):
    rows = {layer["uid"]: layer for layer in s.get("layers", [])}
    used = {s.get("voiceId"), s.get("musicId")} | {
        layer["assetId"]
        for layer in rows.values()
        if layer["role"] in ("voice", "freeVoice", "music")
    }
    audio = {
        a["id"]: a
        for a in s["assets"] + catalog["items"]
        if a["type"] == "audio" and a["id"] not in used and 0 < a["duration"] <= 12
    }
    total = edit_grid.spans(s)[1]
    for event in missing(s):
        uid, index = event["id"].split(":")
        if only and uid != only:
            continue
        if choices is not None:
            a = audio.get(choices.get(event["id"]))
        else:
            pattern = SOUNDS.get(event["name"], re.escape(event["name"]))
            a = next((a for a in audio.values() if re.search(pattern, a["name"], re.I)), None)
        if not a:
            continue
        at = event["at"]
        try:
            asset = find(s, catalog, a["id"])
            add(
                s,
                asset,
                at,
                min(total - at, int(30 * asset["duration"] + 0.03)),
                "sfx",
                cue=event["id"],
            )
        except (OSError, ValueError):
            continue
        rows[uid].setdefault("handled", []).append(int(index))


def apply(path, s, b, catalog):
    from studio_creative import render_history, token

    op = b["op"]
    if op == "foley":
        match(s, catalog, choices=b.get("choices"))
    elif op == "placeBatch":
        from auto6 import read

        if b.get("confirmed") is not True:
            raise ValueError("请确认采用到 A1 空位")
        if not isinstance(b.get("jobs"), list) or not 1 <= len(b["jobs"]) <= 200:
            raise ValueError("请先选择配音候选")
        failures = []
        for uid in b["jobs"]:
            try:
                r = read(path.parent / "jobs" / token(uid) / "request.json")
                if (
                    r["project"] != b["key"]
                    or r["kind"] != "voice"
                    or r["status"] != "ready"
                    or r.get("free")
                ):
                    raise ValueError("不是当前项目的分镜配音")
                shot = next(v for v in s["shots"] if v["slateId"] == r.get("shot"))
                a = find(s, catalog, r["uid"])
                if a["type"] != "audio" or r.get("stamp", a["stamp"]) != a["stamp"]:
                    raise ValueError("声音已变化")
                edit_grid.apply(
                    s, dict(op="insert", role="voice", id=shot["id"], uid=a["id"]), catalog
                )
            except (ValueError, OSError, StopIteration, KeyError) as exc:
                failures.append(dict(job=uid, error=str(exc) or "未找到对应的分镜"))
        s["voicePending"] = failures
    elif op == "graphicPlace":
        a = find(s, catalog, b["uid"])
        if a.get("origin") != "generated" or a["type"] != "video":
            raise ValueError("需要本项目已生成的画面")
        at = int(b["frame"])
        n = round(a["duration"] * 30)
        if any(
            row["assetId"] == a["id"] and round(row["start"] * 30) == at
            for row in s.get("layers", [])
        ):
            raise ValueError("该位置已采用该动画")
        add(s, a, at, n, "visual", full=True)
    elif op == "supplement":
        if not isinstance(b["rows"], list) or not 1 <= len(b["rows"]) <= 200:
            raise ValueError("请先确认本批补充素材")
        failures = []
        for row in b["rows"]:
            try:
                a = find(s, catalog, row["uid"])
                at, n, source = (int(row.get(k, 0)) for k in ("frame", "frames", "source"))
                if n < 1 or source < 0:
                    raise ValueError("请检查源入点和时长")
                role = row.get("role", "visual")
                if (role in ("music", "sfx")) != (a["type"] == "audio") or role not in (
                    "music",
                    "sfx",
                    "visual",
                ):
                    raise ValueError("请检查轨道类型")
                add(s, a, at, n, role, source, full=role == "visual")
            except (ValueError, OSError) as exc:
                failures.append(dict(row, error=str(exc)))
        s["pendingAdditions"] = failures
    elif op == "placeFree":
        a = find(s, catalog, b["uid"])
        if a["type"] != "audio":
            raise ValueError("请选择声音候选")
        add(s, a, int(b["frame"]), int(a["duration"] * 30 + 0.03), "freeVoice")
    elif op == "voiceSpan":
        manual_voice(path, s, b, catalog)
    elif op == "replaceAudio":
        if b.get("confirmed") is not True:
            raise ValueError("请确认替换选定的声音落点")
        row = next((x for x in s.get("layers", []) if x["uid"] == b.get("target")), None)
        if not row or not row["track"].startswith("A") or row["role"] not in ("music", "sfx"):
            raise ValueError("请选择一个独立的音乐或音效落点")
        slots, _ = edit_grid.spans(s)
        at, n = edit_grid.frames(row["start"]), edit_grid.frames(row["duration"])
        if any(
            v["locked"] and slots[v["id"]][0] < at + n and sum(slots[v["id"]]) > at
            for v in s["shots"]
        ):
            raise ValueError("替换范围涉及锁定镜头")
        a = find(s, catalog, b["uid"])
        take = int(b.get("sourceFrame", 0))
        if a["type"] != "audio" or take < 0 or take + n > int(a["duration"] * 30 + 0.03):
            raise ValueError("新音频不足以覆盖原落点，请核对入点和时长")
        if all(item["id"] != a["id"] for item in s["assets"]):
            s["assets"].append(a)
        row.update(assetId=a["id"], inSec=take / 30)
    elif op == "replaceLine":
        slots, _ = edit_grid.spans(s)
        v = next((v for v in s["shots"] if v["id"] == b["id"]), None)
        if not v or v["locked"]:
            raise ValueError("镜头已变更或锁定")
        at, n = slots[v["id"]]
        a = find(s, catalog, b["uid"])
        length = int(a["duration"] * 30 + 0.03)
        row = next((x for x in s.get("layers", []) if x["uid"] == b.get("target")), None)
        if (
            not row
            or row["track"] != "A1"
            or row["role"] != "voice"
            or round(row["start"] * 30) != at
            or round(row["duration"] * 30) != length
            or length > n
            or a["type"] != "audio"
        ):
            raise ValueError("仅支持等区间替换 A1 单句，请保留原片段")
        if a not in s["assets"]:
            s["assets"].append(a)
        row.update(assetId=a["id"], inSec=0)
    elif op == "artPlace":
        rec = next((r for r in render_history(path.parent) if r["uid"] == b["uid"]), None)
        a = find(s, catalog, b["uid"])
        if not rec or rec["stamp"] != a["stamp"] or a["type"] != "video":
            raise ValueError("成品已改变，请重新核对渲染版本")
        if rec.get("pulse"):
            p = rec["pulse"]
            audio = find(s, catalog, p["uid"])
            if audio.get("stamp") != p["stamp"] or p["frames"] != rec["frames"]:
                raise ValueError("声源或时长已变更，请重新分析")
        if b.get("target"):
            row = next(
                (layer for layer in s.get("layers", []) if layer["uid"] == b["target"]), None
            )
            if (
                not row
                or row.get("sourceId") != rec["id"]
                or row["inSec"]
                or round(row["duration"] * 30) != rec["frames"]
            ):
                raise ValueError("仅能等长更新同一源工程的完整片段")
            slots, _ = edit_grid.spans(s)
            at = round(row["start"] * 30)
            for v in s["shots"]:
                a0, n = slots[v["id"]]
                if v["locked"] and a0 < at + rec["frames"] and a0 + n > at:
                    raise ValueError("覆盖区间已锁定")
            if a not in s["assets"]:
                s["assets"].append(a)
            row.update(assetId=a["id"])
        else:
            if any(
                v["assetId"] == a["id"] and round(v["start"] * 30) == int(b["frame"])
                for v in s.get("layers", [])
            ):
                raise ValueError("该版本已在当前位置采用")
            row = add(
                s,
                a,
                int(b["frame"]),
                rec["frames"],
                "visual",
                full=True,
                sourceId=rec["id"],
                events=rec["events"] if b.get("foley") is True else [],
            )
            if row["events"]:
                match(s, catalog, only=row["uid"])
    else:
        raise ValueError("未知的时间轴操作")
    edit_grid.validate(s)


def manual_voice(path, s, b, catalog):
    from auto6 import read
    from studio_creative import token

    if b.get("confirmed") is not True:
        raise ValueError("请确认只修改所选 A1 区间")
    req = read(path.parent / "jobs" / token(b["job"]) / "request.json")
    if (
        req.get("project") != b["key"]
        or req.get("kind") != "voice"
        or req.get("status") != "ready"
        or req.get("free")
    ):
        raise ValueError("请选择本项目的分镜配音候选")
    shot = next((v for v in s["shots"] if v["slateId"] == req.get("shot")), None)
    if not shot or shot["locked"]:
        raise ValueError("镜头不存在或已锁定")
    slots, total = edit_grid.spans(s)
    pos, n = slots[shot["id"]]
    start, end = int(b["start"]), int(b["end"])
    if not pos <= start < end <= pos + n:
        raise ValueError("入出点不能超出对应镜头")
    take = find(s, catalog, req["uid"])
    if take["type"] != "audio" or req.get("stamp", take["stamp"]) != take["stamp"]:
        raise ValueError("候选文件已变动")
    length = int(take["duration"] * 30 + 0.03)
    if not 0 < length <= end - start:
        raise ValueError("选区无法容纳完整台词，请延长范围或适配镜长")
    layers = s.get("layers", [])[:]
    if s.get("voiceId"):
        a = next(x for x in s["assets"] if x["id"] == s["voiceId"])
        size = min(int(a["duration"] * 30 + 0.03), total)
        if size > start:
            s.pop("voiceId")
            layers.append(
                dict(
                    uid=uuid.uuid4().hex,
                    assetId=a["id"],
                    track="A1",
                    role="voice",
                    duration=size / 30,
                    start=0,
                    inSec=0,
                    gain=1,
                )
            )
    keep = []
    for row in layers:
        a = edit_grid.frames(row["start"])
        z = a + edit_grid.frames(row["duration"])
        if row["track"] != "A1" or z <= start or a >= end:
            keep.append(row)
            continue
        if row["role"] != "voice" or row.get("voiceShot") not in (None, shot["slateId"]):
            raise ValueError("该位置已被其他声音占用")
        if a < start:
            keep.append(dict(row, duration=(start - a) / 30))
        if z > end:
            keep.append(
                dict(
                    row,
                    uid=uuid.uuid4().hex,
                    start=end / 30,
                    duration=(z - end) / 30,
                    inSec=(edit_grid.frames(row["inSec"]) + end - a) / 30,
                )
            )
    if not any(x["id"] == take["id"] for x in s["assets"]):
        s["assets"].append(take)
    keep.append(
        dict(
            uid=uuid.uuid4().hex,
            assetId=take["id"],
            track="A1",
            role="voice",
            voiceShot=shot["slateId"],
            duration=length / 30,
            start=start / 30,
            inSec=0,
            gain=1,
        )
    )
    s["layers"] = keep
