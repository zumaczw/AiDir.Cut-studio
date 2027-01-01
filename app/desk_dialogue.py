"""Translate the workbench timeline to the installed Skill's local dialogue matcher."""

import copy
import re
import tempfile
import time
from pathlib import Path


def pack(s, folder, target="", alternate=""):
    from auto6 import read, version
    from edit_grid import frames, spans

    named = {
        a["id"]: ("V" if a["type"] != "audio" else "A") + str(i + 1)
        for i, a in enumerate(s["assets"])
    }
    assets = {
        named[a["id"]]: dict(
            key=a["id"],
            path=a["path"],
            secs=a["duration"],
            role="sound" if a["type"] == "audio" else "scene",
            still=a["type"] == "image",
            sound=a["type"] != "image",
        )
        for a in s["assets"]
    }
    slots, total = spans(s)
    clips = []
    words = {}

    def cached(uid, src, length):
        a = next(x for x in s["assets"] if x["id"] == uid)
        p = (
            folder
            / "asr-022"
            / (version([a["path"], a["stamp"], src, round(length, 6), "cn022-2"]) + ".json")
        )
        if p.is_file():
            k = named[uid]
            tokens = words.setdefault(k, [])
            tokens.extend([[src + left, src + r, t] for left, r, t in read(p).get("words", [])])

    def audio(uid, t, n, src):
        clips.append(dict(src=named[uid], a=t, b=t + n, begin=src, end=src + n / 30))
        cached(uid, src, n / 30)

    if s.get("voiceId"):
        uid = s["voiceId"]
        audio(uid, 0, min(total, frames(assets[named[uid]]["secs"])), 0)
    for layer in s.get("layers", []):
        if layer["track"] == "A1" and layer.get("role") == "voice" and layer.get("gain", 1):
            audio(
                layer["assetId"], frames(layer["start"]), frames(layer["duration"]), layer["inSec"]
            )
    if not clips:
        raise ValueError("请先在 A1 采用整轨或单句对白")
    locks = {}
    script = []
    cuts = []
    for v in s["shots"]:
        uid = v["assetId"]
        k = named[uid]
        a, n = slots[v["id"]]
        desc = v.get("visualBrief") or v.get("text", "")
        display = v.get("screen") or (
            "reaction"
            if re.search("倾听|听者|反应镜头", desc)
            else "insert"
            if re.search("空镜|插入画面|非讲话", desc)
            else ""
        )
        if target and target == v["id"] and not display:
            display = "talk"
        begin = frames(v["start"])
        if (
            v.get("locked")
            or target
            and target != v["id"]
            or v.get("decisionSource", "").startswith("手动")
            and not target
        ):
            locks[v["id"]] = dict(key=uid, off=begin)
        cached(uid, v["start"], n / 30)
        alts = v.get("dialogueAlternates") or []
        if target == v["id"] and alternate:
            if (
                named.get(alternate) is None
                or assets[named[alternate]]["still"]
                or not named[alternate].startswith("V")
            ):
                raise ValueError("备选画面无效")
            alts = [alternate]
        script.append(dict(id=v["id"], role=v.get("voiceRole") or "", line=v.get("speech") or ""))
        cuts.append(
            dict(
                src=k,
                a=a,
                b=a + n,
                shot=v["id"],
                off=begin,
                offset=begin / 30,
                until=(a + n) / 30,
                why=desc,
                screen=display,
                speaker=v.get("speaker", ""),
                alternates=" ".join(named[x] for x in alts if x in named),
            )
        )
    if target and target not in slots:
        raise ValueError("目标镜头未找到")
    if target and target in locks:
        raise ValueError("请先核对锁定状态")
    return dict(
        op="dialogueLocal",
        cache=str(folder),
        locks=locks,
        media=assets,
        cuts=cuts,
        script=script,
        clips=clips,
        total=total,
        tokens={k: sorted(v) for k, v in words.items()},
    )


def run(b, w):
    """Run waveform comparison and reuse transcripts without new ASR or project writes."""
    import clockrate
    import dialogue_sync as ds
    import director_flow as df

    clockrate.configure(8467200000, "1920x1080")
    w.d = Path(b["cache"])
    w.d.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=w.d) as t:
        d = Path(t)
        docs = dict(
            brief=dict(audioMode="voice", script=b["script"]),
            final=dict(cuts=b["cuts"]),
            media=b["media"],
            speech={},
            tokens=b["tokens"],
            audio=dict(clips=b["clips"], total=b["total"]),
        )
        docs["01全局导演"] = dict(strategy="", dialogue=[])
        for k, v in docs.items():
            df.save(d, k, v)
        result = ds.compute(
            w,
            d,
            dict(audio="voice", locks=b["locks"]),
            lambda _: None,
            deadline=time.monotonic() + 8,
        )
    if not result:
        raise ValueError("没有适合定位的片段")
    _, report = result
    for row in report["entries"]:
        for side in ("before", "after"):
            row[side][0] = b["media"][row[side][0]]["key"]
    return report


def apply(plan, report, chosen=None):
    import integrated

    by_id = {v["id"]: v for v in plan["shots"]}
    changes = 0
    for entry in report["entries"]:
        if chosen is not None and entry["shot"] not in chosen:
            continue
        if entry["before"] == entry["after"]:
            continue
        if chosen is None and entry["method"] not in ("同源", "波形", "备选波形"):
            continue
        shot = by_id[entry["shot"]]
        if shot["locked"] or [shot["assetId"], round(shot["start"] * 30)] != entry["before"]:
            raise ValueError("画面已更换或锁定，请重新对齐")
        if any("transitionAt" in layer for layer in plan.get("layers", [])):
            raise ValueError("已有烘焙方向转场，请先检查并移除转场")
        uid, at = entry["after"]
        shot.update(
            assetId=uid,
            start=at / 30,
            decisionSource="对白定位 · " + entry["method"],
            syncNote=entry["method"],
        )
        changes += 1
    integrated.validate(plan)
    return changes


def initial(s, folder):
    """Quick pass. Never block a first cut on inconclusive alignment."""
    if not s.get("voiceId") or not any(
        v.get("speech") or re.search("口型|对话|讲话|主持人|负责人|说话|反问|接答|讲解", v["text"])
        for v in s["shots"]
    ):
        return
    import subprocess

    import studio_flow

    try:
        report = studio_flow.run_worker(pack(s, folder), 10)
        candidate = copy.deepcopy(s)
        count = apply(candidate, report)
        candidate["dialogueReport"] = dict(report, applied=count)
        s.update(candidate)
    except (ValueError, RuntimeError, TimeoutError, subprocess.TimeoutExpired, OSError, KeyError):
        s["dialogueReport"] = dict(
            summary="未能及时确认同源对白，保留初剪画面", entries=[], applied=0
        )
