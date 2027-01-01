"""Project decisions independent of cut history. Never writes to a connected NLE."""

import copy
import re
import time
import uuid

import desk_media
import integrated
import project_cut
from auto6 import read, save, version
from core import stamp


def location(key):
    return desk_media.index_path(key).with_name("decisions.json")


def preferences(key):
    f = location(key)
    return read(f) if f.is_file() else dict(paused=False, manual=False, clips=[])


def guard(b):
    key = b.get("key")
    if not isinstance(key, str) or not re.fullmatch("[a-f0-9]{32}", key):
        return
    d = preferences(key)
    op = b.get("op")
    if d["manual"] and (
        op in ("director", "planCut", "deepCut", "plan", "alternate", "variant")
        or op == "vision"
        and not b.get("id")
        or op == "direct"
        and not (len(b.get("shots", [])) == 1 and b.get("individual"))
    ):
        raise ValueError(
            "项目已转人工精修，整片自动导演已关闭。可使用单镜工具，或在新项目启动导演。"
        )
    if not d["paused"]:
        return
    metered = {
        "splitScript",
        "dialogue",
        "motionCode",
        "author",
        "director",
        "repair",
        "learn",
        "vision",
        "translate",
        "image",
        "chat20",
        "tool20",
        "review21",
        "voiceDirection",
        "soundVoices",
        "captionProof",
        "deepCut",
        "mediaJob",
        "arrangeDesk",
        "recommendVoice",
        "promptAssist",
    }
    if op in metered or b.get("repeats") or b.get("agent") or b.get("interpret"):
        raise ValueError("当前项目已暂停 Agent 和外部生成，请在审片返修中恢复后再提交。")


def state(key):
    d = preferences(key)
    directory = location(key).parent / "editions"
    records = []
    for f in sorted(directory.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True):
        r = read(f)
        plan = r["plan"]
        records.append(
            dict(
                id=f.stem,
                title=r["title"],
                revision=plan["revision"],
                rev=version(plan),
                created=r["created"],
                frames=sum(round(v["duration"] * 30) for v in plan["shots"]),
                size=plan.get("canvasSize", [1920, 1080]),
                style=plan.get("variant", {}).get("style", ""),
            )
        )
    return dict(**d, token=version(d), editions=records)


def record(path, plan, title):
    directory = path.parent / "editions"
    directory.mkdir(exist_ok=True)
    save(
        directory / (uuid.uuid4().hex + ".json"),
        dict(created=time.time(), title=title[:64], plan=plan),
    )


def locked_conflict(before, after):
    start = 0
    locked = {}
    for v in before["shots"]:
        if v["locked"]:
            locked[v["slateId"]] = (start, v)
        start += round(v["duration"] * 30)
    start = 0
    for v in after["shots"]:
        uid = v["slateId"]
        if uid in locked and locked.pop(uid) != (start, v):
            return True
        start += round(v["duration"] * 30)
    return bool(locked)


def restore(path, plan, b):
    if b.get("confirmed") is not True or not re.fullmatch("[a-f0-9]{32}", b["id"]):
        raise ValueError("请确认载入的版本")
    item = read(path.parent / "editions" / (b["id"] + ".json"))
    target = item["plan"]
    if (
        target["slateProject"] != b["key"]
        or target["revision"] != plan["revision"]
        or version(target) != b["version"]
    ):
        raise ValueError("项目、剧本或剪辑版本改变，请重新核对")
    if locked_conflict(plan, target):
        raise ValueError("载入此版本将改动锁定镜头，请先核对")
    integrated.validate(target)
    if target != plan:
        record(path, plan, "载入「" + item["title"] + "」前")
    return target


def suggest(s, index):
    # Incrementally check source ranges so a valid suggestion is applicable as a group.
    test = copy.deepcopy(s)
    integrated.validate(test)
    assets = {a["id"]: a for a in s["assets"]}
    picks = []
    for shot in test["shots"]:
        if shot["locked"]:
            continue
        opts = [
            x
            for x in shot.get("ranking", [])
            if x.get("id") != shot["assetId"] and not x.get("warning")
        ]
        opts = opts[index % len(opts) :] + opts[: index % len(opts)] if opts else []
        for x in opts:
            original = shot["assetId"], shot["start"]
            shot["assetId"], shot["start"] = x["id"], round(x["start"] * 30) / 30
            at = round(shot["start"] * 30)
            end = at + round(shot["duration"] * 30)
            a = assets.get(x["id"])
            if (
                not a
                or a["type"] == "audio"
                or at < 0
                or (
                    a["type"] == "video"
                    and (
                        end > int(a["duration"] * 30 + 0.001)
                        or any(
                            v is not shot
                            and v["assetId"] == a["id"]
                            and round(v["start"] * 30) < end
                            and round((v["start"] + v["duration"]) * 30) > at
                            for v in test["shots"]
                        )
                    )
                )
            ):
                shot["assetId"], shot["start"] = original
                continue
            picks.append(
                dict(
                    id=shot["id"],
                    assetId=x["id"],
                    start=shot["start"],
                    reason="本机候选重排 · 版本 " + str(index + 1),
                )
            )
            break
    if not picks:
        raise ValueError("暂无不重叠的其他可用候选，保留当前剪点。")
    integrated.validate(test)
    return picks


def handle(b, lock):
    key = b["key"]
    action = b["action"]
    with lock:
        path, s = project_cut.load(key)
        if action == "read":
            return state(key)
        if not s or b.get("rev") != version(s):
            raise ValueError("剪辑已更新，请刷新")
        if action == "suggest":
            guard(dict(op="alternate", key=key))
            return dict(shots=suggest(s, int(b.get("index", 0))))
        old = preferences(key)
        if b.get("token") != version(old):
            raise ValueError("其他窗口已更新项目决策，请刷新")
        if action == "save":
            title = str(b.get("title", "")).strip()
            if not title:
                raise ValueError("请输入版本名")
            record(path, s, title)
            return state(key)
        if action == "clip":
            from desk_timeline import find

            asset = find(s, desk_media.catalog(key), b["uid"])
            start, end = int(b["start"]), int(b["end"])
            if asset["type"] != "video" or not 0 <= start < end <= round(asset["duration"] * 30):
                raise ValueError("请核对视频入出点")
            clip = dict(
                id=version([asset["id"], asset["stamp"], start, end]),
                uid=asset["id"],
                stamp=stamp(asset["path"]),
                name=asset["name"],
                start=start,
                end=end,
            )
            old["clips"] = [clip] + [x for x in old["clips"] if x["id"] != clip["id"]]
        elif action == "removeClip":
            old["clips"] = [x for x in old["clips"] if x["id"] != b["id"]]
        elif action in ("pause", "resume", "manual"):
            if b.get("confirmed") is not True:
                raise ValueError("请先确认项目状态")
            if action == "manual":
                if not old["manual"]:
                    record(path, s, "进入人工精修前")
                    old.update(manual=True, at=version(s))
            else:
                old["paused"] = action == "pause"
        else:
            raise ValueError("未知的项目操作")
        save(location(key), old)
        return state(key)
