"""Editorial changes scoped to the Studio revision."""

import edit_grid
from core import stamp


def apply(s, b, catalog):
    shots = s["shots"]
    op = b["op"]
    if op == "retime":
        slots, total = edit_grid.spans(s)
        left = int(b["frames"]) - sum(slots[v["id"]][1] for v in shots if v["locked"])
        if total != int(b["frames"]) and any("transitionAt" in row for row in s.get("layers", [])):
            raise ValueError("调整时长会改变已合成转场的剪点，请先移除对应转场")
        if s.get("voiceId") and int(b["frames"]) < min(
            total, int(next(a for a in s["assets"] if a["id"] == s["voiceId"])["duration"] * 30)
        ):
            raise ValueError("新片长会截断已采用的旁白")
        editable = [v for v in shots if not v["locked"]]
        duration = sum(slots[v["id"]][1] for v in editable)
        if not editable or left < len(editable):
            raise ValueError("可用时长不足")
        done = assigned = 0
        lengths = {}
        for v in editable:
            done += slots[v["id"]][1]
            n = round(left * done / duration)
            lengths[v["id"]] = n - assigned
            assigned = n
        for v in editable:
            v["duration"] = lengths[v["id"]] / 30
        updated, end = edit_grid.spans(s)
        for v in shots:
            if v["locked"] and slots[v["id"]] != updated[v["id"]]:
                raise ValueError("会移动锁定镜头")
        for layer in [*s.get("layers", []), s.get("overlay"), s.get("sfx")]:
            if not layer or layer.get("role") == "music":
                continue
            at = round(30 * layer["start"])
            k = next(k for k, (start, n) in slots.items() if start <= at < start + n)
            off = at - slots[k][0]
            if off >= updated[k][1] or (
                layer.get("role") == "voice" and off + round(layer["duration"] * 30) > updated[k][1]
            ):
                raise ValueError("镜长不足以保留关联包装或配音")
            layer["start"] = (updated[k][0] + off) / 30
        return
    if op == "soundMode":
        for v in shots:
            if not v["locked"]:
                v["gain"] = 1 if b["live"] else 0
        return
    v = next(x for x in shots if x["id"] == b["id"])
    if v["locked"]:
        raise ValueError("此镜已锁定")
    if op == "adjustShot":
        a = next((a for a in s["assets"] + catalog["items"] if a["id"] == b["assetId"]), None)
        if not a or a["type"] == "audio" or stamp(a["path"]) != a["stamp"]:
            raise ValueError("画面素材无效或已更改")
        t = int(b["sourceFrame"])
        if int(b["outFrame"]) - t != round(v["duration"] * 30):
            raise ValueError("请保持原镜时长，改时长请使用波纹修剪")
        if not any(item["id"] == a["id"] for item in s["assets"]):
            s["assets"].append(a)
        if not any(item["id"] == a["id"] for item in v["ranking"]):
            v["ranking"].append(dict(id=a["id"], score=0, warning="手选", start=t / 30))
        v.update(
            assetId=a["id"],
            start=t / 30,
            decisionSource="手动",
            visionReason="保留原镜长和相邻剪点",
        )
    elif op == "effects":
        for k in ["zoom", "startZoom", "x", "endX", "y", "rotation", "fade", "saturation", "gain"]:
            v[k] = float(b[k])
    elif op == "directorFields":
        for field in [
            "visualBrief",
            "framing",
            "motionNote",
            "fxNote",
            "titleNote",
            "voiceRole",
            "speech",
            "pronunciation",
        ]:
            if field in b:
                v[field] = str(b[field])[:1500]
        if b.get("linkCaption"):
            v.pop("captionParts",None)
            v.setdefault("captionBase", v["caption"])
            v["customCaption"] = v["caption"] = v["speech"]
    else:
        raise ValueError("未知后期操作")


def validate(v, n):
    for k, lo, hi in [
        ("startZoom", 1, 1.5),
        ("zoom", 1, 1.5),
        ("x", -1, 1),
        ("y", -1, 1),
        ("endX", -1, 1),
        ("rotation", -180, 180),
        ("saturation", -1, 1),
        ("fade", 0, n - 1),
        ("gain", 0, 1.5),
    ]:
        if k in v and not lo <= v[k] <= hi:
            raise ValueError(v["id"] + " 运镜、过渡或声音参数超出范围")
