"""Explicit Studio -> local project publishing. No Agent calls, never copy media."""

import copy
import json
import os
import re
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

import publish

import integrated
from auto6 import read, save, version
from draft_sync import FILES

CONTENT, META, STORE = FILES
INDEX = "Timelines/project.json"
LAYOUT = "timeline_layout.json"


def manifest(p):
    return p.parent / "studio-sync.json"


def state(p):
    f = manifest(p)
    return read(f) if f.exists() else None


def project_path(record):
    path = Path(record["path"])
    if (
        path.resolve().parent != integrated.drafts.resolve()
        or path.name != record["name"]
        or not path.is_dir()
    ):
        raise ValueError("已同步工程已移走，未修改其他草稿")
    return path


def nested(uid):
    if not re.fullmatch("[a-fA-F0-9-]{32,36}", uid):
        raise ValueError("时间线标识无效")
    return "Timelines/" + uid + "/" + CONTENT


def document(path, rel):
    f = path / rel
    if not f.resolve().is_relative_to(path.resolve()) or f.is_symlink():
        raise ValueError("工程内文件路径无效")
    try:
        obj = read(f)
        if not isinstance(obj, dict):
            raise ValueError()
        return obj
    except (OSError, ValueError) as e:
        raise ValueError("已保留原稿。剪映保存的正文不可直接读取，不能自动推断人工改动。请在客户端核对后使用独立复核版本。") from e


def version_of(path, rel):
    return version(document(path, rel))


def selected(path, record):
    uid = record["timeline"]
    if record.get("legacy"):
        return document(path, CONTENT)
    member = record["hash"]
    idx = document(path, INDEX)
    if not any(x["id"] == uid and not x.get("is_marked_delete") for x in idx["timelines"]):
        raise ValueError("剪映中已找不到对应时间线")
    doc = document(path, nested(uid))
    if uid == idx["main_timeline_id"]:
        main = document(path, CONTENT)
        if main != doc:
            if version(doc) == member:
                return main
            if version(main) != member:
                raise ValueError("主时间线有两个不同的保存版本，请先在剪映中核对")
    return doc


def opened(path):
    # A request to the local client is distinct from a verified open.
    exe = Path(
        os.environ.get("AICUT_JIANYING_EXE")
        or integrated.drafts.parent / "JianyingPro" / "JianyingPro.exe"
    )
    if not exe.is_absolute() or not exe.is_file() or exe.name.lower() != "jianyingpro.exe":
        return "草稿已同步，未找到本机剪映程序"
    try:
        subprocess.Popen(
            [str(exe), str(path)],
            cwd=exe.parent,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        return "草稿已同步，剪映启动失败"
    try:
        result = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-File",
                str(Path(__file__).with_name("Open-StudioDraft.ps1")),
                "-DraftName",
                path.name,
            ],
            capture_output=True,
            timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if result.stdout.strip() == b"title":
            return "剪映窗口已显示当前草稿名称"
        if result.stdout.strip() == b"invoked":
            return "已在剪映中请求打开同名草稿，未确认时间线"
    except (OSError, subprocess.TimeoutExpired):
        pass
    return "已请求剪映打开工程，客户端未确认打开结果"


def unlocked(path):
    if any(
        (path / k).exists()
        for k in (
            ".locked",
            ".lock",
            "draft.lock",
            "draft_content.json.lock",
            "draft_content.json.tmp",
            "writing.lock",
            "draft_edit_lock",
        )
    ):
        raise ValueError("草稿正在使用，请先在剪映中保存并退出此工程")
    if os.name == "nt":
        import ctypes

        for name in (CONTENT, META, INDEX, LAYOUT):
            if (path / name).exists() and ctypes.windll.kernel32.GetFileAttributesW(
                str(path / name)
            ) & 1:
                raise ValueError("草稿文件只读，停止同步")


def apply_files(path, changes, expected, backup):
    """Stage JSON only, snapshot existing bytes, recheck revisions, restore on failure."""
    unlocked(path)
    backup.mkdir(parents=True, exist_ok=False)
    originals = {}
    for rel in changes:
        f = path / rel
        if not f.resolve().is_relative_to(path.resolve()):
            raise ValueError("同步范围异常")
        if f.exists():
            if rel not in expected:
                raise ValueError("同步目标已存在")
            originals[rel] = f.read_bytes()
            file = backup / rel
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(originals[rel])
    committed = []
    with tempfile.TemporaryDirectory(dir=path) as d:
        for rel, data in changes.items():
            f = Path(d) / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            save(f, data)
            if read(f) != data:
                raise ValueError("暂存内容回查失败")
        unlocked(path)
        if any(version_of(path, k) != v for k, v in expected.items()):
            raise ValueError("同步期间工程已变化，未写入")
        try:
            for rel in changes:
                f = path / rel
                if (f.read_bytes() if f.exists() else None) != originals.get(rel):
                    raise ValueError("同步期间项目文件已变化")
                f.parent.mkdir(parents=True, exist_ok=True)
                (Path(d) / rel).replace(f)
                committed.append(rel)
            if any(document(path, k) != v for k, v in changes.items()):
                raise ValueError("同步后回查异常")
        except Exception:
            for rel in reversed(committed):
                f = path / rel
                if read(f) != changes[rel]:
                    continue
                if rel in originals:
                    tmp = Path(d) / "recovery"
                    tmp.write_bytes(originals[rel])
                    tmp.replace(f)
                else:
                    f.unlink()
            raise


def merge_bins(meta, store, new_meta, new_store, doc):
    def rows(o, k, t):
        return next(x["value"] for x in o[k] if x["type"] == t)

    target = rows(meta, "draft_materials", 0)
    ids = {Path(x["file_Path"]): x["id"] for x in target if x.get("file_Path")}
    added = set()
    for entry in rows(new_meta, "draft_materials", 0):
        path = Path(entry["file_Path"])
        if path in ids:
            continue
        ids[path] = entry["id"]
        added.add(entry["id"])
        target.append(entry)
    for name in ("videos", "audios"):
        for x in doc["materials"][name]:
            x["local_material_id"] = ids[Path(x["path"])]
    rows(store, "draft_virtual_store", 1).extend(
        x for x in rows(new_store, "draft_virtual_store", 1) if x["child_id"] in added
    )


def adopt(p, s, b):
    """Attach an exact, earlier Studio delivery on request. Do not change it during attachment."""
    current = version(s)
    receipt = p.parent / (current + ".json")
    if state(p) or not receipt.exists():
        raise ValueError("没有可关联的本版交付记录")
    value = read(receipt)
    path = project_path(value)
    unlocked(path)
    doc = document(path, CONTENT)
    base = document(integrated.DB / "builds" / path.name, CONTENT)
    if base["id"] != doc["id"]:
        raise ValueError("交付记录与实际草稿不匹配")
    uid = doc["id"]
    nested(uid)
    legacy = not (path / "Timelines").exists() and not (path / LAYOUT).exists()
    if legacy:
        title = "时间线01"
        count = 1
    else:
        index = document(path, INDEX)
        if index["main_timeline_id"] != uid or document(path, LAYOUT)["activeTimeline"] != uid:
            raise ValueError("请先切换至最初交付的主时间线，关闭后再关联")
        title = next(x["name"] for x in index["timelines"] if x["id"] == uid)
        count = len(index["timelines"])
    gen = uuid.uuid4().hex
    record = dict(
        name=path.name,
        path=str(path),
        rev=current,
        title=title,
        tracks=len(base["tracks"]),
        count=count,
        timeline=uid,
        projectId=uid,
        generation=gen,
        hash=version(base),
        legacy=legacy,
    )
    target = p.parent / "sync-history" / gen
    target.mkdir(parents=True)
    save(target / CONTENT, base)
    save(target / "studio.json", s)
    save(target / "receipt.json", record)
    save(manifest(p), record)


def sync(p, s, b):
    import project_cut

    if b.get("intent") not in ("sync", "append") or b.get("explicit") is not True:
        raise ValueError("请明确选择同步方式")
    append = b["intent"] == "append"
    rev = version(s)
    old = state(p)
    if (old or {}).get("generation", "") != b.get("generation", ""):
        raise ValueError("同步记录已更新，请刷新时间线")
    if append and not old:
        raise ValueError("请先同步一次，建立对应的剪映工程")
    from studio22 import hosts
    if 'jy' not in hosts():raise ValueError('当前为 PR 模式')
    integrated.validate(s)
    if old:
        path = project_path(old)
        unlocked(path)
        active = selected(path, old)
        if not append and old["rev"] == rev and version(active) == old["hash"]:
            return dict(**old, openStatus=opened(path), reused=True)
        if not append and version(active) != old["hash"]:
            raise ValueError("剪映中有人工修改。请回读后另建时间线，避免覆盖")
        if old.get("legacy"):
            if (path / "Timelines").exists() or (path / LAYOUT).exists():
                raise ValueError("剪映已创建时间线，请重新核对")
            uid = old["timeline"]
            now = time.time_ns() // 1000
            index = dict(
                config=dict(
                    color_space=0,
                    hdr_vivid=False,
                    mixed_track_mode_on=False,
                    render_index_track_mode_on=False,
                    use_float_render=False,
                ),
                create_time=now,
                id=uid,
                main_timeline_id=uid,
                version=0,
                timelines=[
                    dict(
                        id=uid,
                        name=old["title"],
                        create_time=now,
                        update_time=now,
                        is_marked_delete=False,
                    )
                ],
            )
            layout = dict(
                activeTimeline=uid,
                dockItems=[
                    dict(dockIndex=0, ratio=1, timelineIds=[uid], timelineNames=[old["title"]])
                ],
                layoutOrientation=1,
            )
            existing = {k: document(path, k) for k in (CONTENT, META, STORE)}
            expected = {k: version(v) for k, v in existing.items()}
            if expected[CONTENT] != version(active):
                raise ValueError("草稿已变化")
        else:
            index = document(path, INDEX)
            layout = document(path, LAYOUT)
            if index["id"] != old["projectId"] or layout["activeTimeline"] != old["timeline"]:
                raise ValueError("剪映项目或当前时间线已切换，停止写入")
            existing = {
                k: document(path, k)
                for k in (CONTENT, META, STORE, INDEX, LAYOUT, nested(old["timeline"]))
            }
            expected = {k: version(v) for k, v in existing.items()}
            if (
                version(index) != expected[INDEX]
                or version(layout) != expected[LAYOUT]
                or version(active) != version(selected(path, old))
            ):
                raise ValueError("剪映在保存中，请稍后重试")
    built = publish.generate(s, False)
    work = Path(built["path"])
    doc, media, store = [read(work / k) for k in FILES]
    now = time.time_ns() // 1000
    if not old:
        path = integrated.drafts / work.name
        if not path.parent.is_dir() or path.exists():
            raise ValueError("剪映草稿目录不可用")
        uid = doc["id"]
        index = dict(
            config=dict(
                color_space=0,
                hdr_vivid=False,
                mixed_track_mode_on=False,
                render_index_track_mode_on=False,
                use_float_render=False,
            ),
            create_time=now,
            id=uid,
            main_timeline_id=uid,
            timelines=[],
            version=0,
        )
        layout = dict(
            activeTimeline=uid,
            dockItems=[dict(dockIndex=0, ratio=1, timelineIds=[], timelineNames=[])],
            layoutOrientation=1,
        )
    else:
        uid = str(uuid.uuid4()).upper() if append else old["timeline"]
        meta, lib = existing[META], existing[STORE]
        merge_bins(meta, lib, media, store, doc)
        media, store = meta, lib
    if append or not old:
        title = f"时间线{len(index['timelines']) + 1:02d}"
        index["timelines"].append(
            dict(id=uid, name=title, create_time=now, update_time=now, is_marked_delete=False)
        )
        dock = next(
            (x for x in layout["dockItems"] if layout["activeTimeline"] in x["timelineIds"]),
            layout["dockItems"][0],
        )
        dock["timelineIds"].append(uid)
        dock["timelineNames"].append(title)
    row = next(x for x in index["timelines"] if x["id"] == uid)
    row["update_time"] = index["update_time"] = now
    layout["activeTimeline"] = uid
    doc.update(id=uid, name=row["name"])
    media.update(
        tm_draft_modified=now,
        draft_name=path.name,
        draft_fold_path=path.as_posix(),
        draft_root_path=path.parent.as_posix(),
    )
    changes = {nested(uid): doc}
    if append and not old.get('legacy') and old['timeline']==index['main_timeline_id']:
        # Keep the two representations of the previous main sequence consistent.
        if existing[nested(old['timeline'])]!=active:changes[nested(old['timeline'])]=active
        if existing[CONTENT]!=active:changes[CONTENT]=active
    if append and old.get("legacy"):
        changes[nested(old["timeline"])] = active
    if uid == index["main_timeline_id"]:
        changes[CONTENT] = doc
        media["tm_duration"] = doc["duration"]
    changes.update({META: media, STORE: store, INDEX: index, LAYOUT: layout})
    if version(project_cut.load(b["key"])[1]) != rev:
        raise ValueError("同步时工作台已更改")
    generation = uuid.uuid4().hex
    snap = p.parent / "sync-history" / generation
    snap.mkdir(parents=True)
    save(snap / "studio.json", s)
    save(snap / CONTENT, doc)
    if not old:
        with tempfile.TemporaryDirectory(dir=path.parent) as stage:
            bundle = Path(stage) / path.name
            for rel, data in changes.items():
                f = bundle / rel
                f.parent.mkdir(parents=True, exist_ok=True)
                save(f, data)
                if read(f) != data:
                    raise ValueError("新建工程校验失败")
            bundle.rename(path)
    else:
        apply_files(path, changes, expected, snap / "before")
    info = dict(
        name=path.name,
        path=str(path),
        rev=rev,
        timeline=uid,
        title=row["name"],
        tracks=len(doc["tracks"]),
        count=len(index["timelines"]),
        projectId=index["id"],
        generation=generation,
        hash=version(doc),
    )
    save(snap / "receipt.json", info)
    save(manifest(p), info)
    return dict(**info, openStatus="首剪后台建稿" if b.get("initial") else opened(path))


def inspect(p):
    import draft_sync

    record = state(p)
    if not record:
        raise ValueError("当前项目没有已绑定的剪映工程")
    path = project_path(record)
    doc = selected(path, record)
    out = draft_sync.view(manifest(p), doc)
    out.update(title=record["title"], changed=version(doc) != record["hash"], studio=True)
    return out


def pull(p, s, b):
    """Merge supported edits only. Never project unknown native structures onto studio cuts."""
    rec = state(p)
    if not rec:raise ValueError("缺少同步记录")
    if rec["rev"] != version(s):
        from aidir_core import merge
        baseline=read(p.parent/"sync-history"/rec["generation"]/"studio.json")
        if version(baseline)!=rec["rev"]:raise ValueError("基线无效")
        combined=merge(baseline,s,pull(p,baseline,b))
        integrated.validate(combined)
        return combined
    doc = selected(project_path(rec), rec)
    if inspect(p)["token"] != b["token"]:
        raise ValueError("回读版本已变化")
    src = read(p.parent / "sync-history" / rec["generation"] / CONTENT)
    if version(src) != rec["hash"]:
        raise ValueError("缺少可核对的同步基线")
    if [t["name"] for t in src["tracks"]] != [t["name"] for t in doc["tracks"]]:
        raise ValueError("有新增或重排轨道，仅支持查看")
    out = copy.deepcopy(s)

    def texts(obj):
        return {m["id"]: json.loads(m["content"])["text"] for m in obj["materials"]["texts"]}

    from aidir_core.native import reshape,animation
    structured=reshape(src,doc,out)
    newtexts = texts(doc)
    captions = iter(
        (x, part)
        for x in out["shots"]
        for part in x.get("captionParts", [None] if x.get("caption", "").strip() else [])
    )
    for t, u in zip(src["tracks"], doc["tracks"], strict=True):
        if structured and t["name"]=="Sub":continue
        old = t["segments"]
        new = u["segments"]
        if [x["id"] for x in old] != [x["id"] for x in new]:
            raise ValueError("镜头已拆分或重排，请保留剪映版本")
        for i, (a, z) in enumerate(zip(old, new, strict=True)):
            if (a["material_id"] != z["material_id"] and t["name"]!="V1") or (t["name"]!="V1" and z.get("speed",1)!=1) or z.get("reverse"):
                raise ValueError("剪映已替换素材或改变速度，暂只读")
            if t["name"] == "V1":
                v = out["shots"][i]
                rate=float(z.get("speed",1))
                if not .25<=rate<=4 or abs(z["target_timerange"]["duration"]*rate-z["source_timerange"]["duration"])>1200:raise ValueError("变速与源时长不一致")
                if any(m.get('curve_speed') for m in doc['materials'].get('speeds',[]) if m['id'] in z.get('extra_material_refs',[])):raise ValueError('曲线变速仅供查看')
                if abs(rate-1)>1e-5 or v.get('speed22'):v['speed22']=rate
                if z["target_timerange"] != a["target_timerange"]:
                    raise ValueError("主轨剪点已变化，暂只读")
                from core import stamp
                media=next((m for m in doc['materials']['videos'] if m['id']==z['material_id']),None)
                if not media or not media.get('path'):raise ValueError('缺少本地媒体路径')
                matched=[x for x in out['assets'] if Path(x['path']).resolve()==Path(media['path']).resolve()]
                if len(matched)!=1 or stamp(matched[0]['path'])!=matched[0]['stamp']:raise ValueError('原片未登记或已变化')
                if matched[0]['id']!=v['assetId']:
                    if v.get('locked'):raise ValueError('锁定镜头不允许替换')
                    v.update(assetId=matched[0]['id'],visionReason='剪映人工替换')
                if a != z and v["locked"]:
                    raise ValueError("锁定镜头存在差异")
                if z.get("common_keyframes") != a.get("common_keyframes"):
                    animation(v,z)
                v["start"] = round(z["source_timerange"]["start"] * 0.00003) / 30
                if a.get("volume") != z.get("volume"):
                    v["gain"] = z["volume"]
                if a["clip"] != z["clip"]:
                    test = copy.deepcopy(a["clip"])
                    test["transform"] = z["clip"]["transform"]
                    if test != z["clip"]:
                        raise ValueError("暂不能合并该变换")
                    v.update(x=test["transform"]["x"], y=test["transform"]["y"])
            elif t["name"] == "Sub":
                v, part = next(captions)
                text = newtexts[z["material_id"]]
                if part is not None:
                    if a == z and part["text"].strip() == text:
                        continue
                    if v["locked"] or z["target_timerange"] != a["target_timerange"]:
                        raise ValueError("锁定或改动逐句字幕边界，请保留剪映版本")
                    part.update(text=text, y=z["clip"]["transform"]["y"])
                    continue
                if a == z and v["caption"].strip() == text:
                    continue
                if v["locked"]:
                    raise ValueError("锁定镜头字幕已修改")
                r = z["target_timerange"]
                r0 = a["target_timerange"]
                if r["start"] + r["duration"] != r0["start"] + r0["duration"]:
                    raise ValueError("字幕出点变化，暂只读")
                v.setdefault("captionBase", v["caption"])
                v.update(
                    caption=text,
                    customCaption=text,
                    captionY=z["clip"]["transform"]["y"],
                    captionDelayFrames=v.get("captionDelayFrames", 0)
                    + round((r["start"] - r0["start"]) * 0.00003),
                )
            elif a != z:
                layer = next(
                    (
                        layer
                        for layer in out.get("layers", [])
                        if layer["track"] == t["name"]
                        and round(layer["start"] * 30)
                        == round(a["target_timerange"]["start"] * 0.00003)
                    ),
                    None,
                )
                if layer is None:
                    field={'V2':'overlay','A2':'sfx'}.get(t['name'])
                    fixed=out.get(field) if field else None
                    if fixed and round(fixed.get('start',0)*30)==round(a['target_timerange']['start']*.00003):
                        allowed={'source_timerange','target_timerange'}|({'volume'} if field=='sfx' else set())
                        if any(z.get(k)!=a.get(k) for k in set(a)|set(z) if k not in allowed):raise ValueError("固定轨效果仅供查看")
                        fixed.update(start=round(z['target_timerange']['start']*.00003)/30,duration=round(z['target_timerange']['duration']*.00003)/30,inSec=round(z['source_timerange']['start']*.00003)/30)
                        if field=='sfx':out.setdefault('mix',{})['fx']=z['volume']*100
                        continue
                    if t['name']=='A3' and out.get('musicId') and dict(a,volume=z.get('volume'))==z:
                        out.setdefault('mix',{})['music']=z['volume']*100
                        continue
                    raise ValueError("固定轨道存在人工修改，保留原版本")
                layer.update(
                    start=round(z["target_timerange"]["start"] * 0.00003) / 30,
                    duration=round(z["target_timerange"]["duration"] * 0.00003) / 30,
                    inSec=round(z["source_timerange"]["start"] * 0.00003) / 30,
                )
                if t["type"] == "audio":
                    layer["gain"] = z["volume"]
    if version(selected(project_path(rec), rec)) != version(doc):
        raise ValueError("合并期间数据变化")
    integrated.validate(out)
    return out


def links(p, s):
    import secrets

    key = s["slateProject"]
    rev = version(s)
    current = state(p)
    ticket = secrets.token_urlsafe(24)
    save(
        p.parent / "pending-sync.json",
        dict(
            key=key,
            rev=rev,
            generation=(current or {}).get("generation", ""),
            ticket=ticket,
            expires=time.time() + 3600,
        ),
    )
    return {
        intent: f"http://127.0.0.1:{os.environ.get('AIDIR_PORT','18842')}/?project={key}&workspace=edit&intent={intent}&revision={rev}#studio-ticket={ticket}"
        for intent in (["sync", "append"] if current else ["sync"])
    }


def redeem(p, s, b):
    import secrets

    file = p.parent / "pending-sync.json"
    pending = read(file) if file.is_file() else {}
    if not (
        pending.get("key") == b["key"]
        and pending["rev"] == version(s)
        and pending["expires"] >= time.time()
        and secrets.compare_digest(pending["ticket"], str(b.get("ticket", "")))
    ):
        raise ValueError("此同步选项已过期或使用过，请在工作台核对后重新选择")
    file.unlink()
    return sync(p, s, dict(b, generation=pending["generation"], explicit=True))
