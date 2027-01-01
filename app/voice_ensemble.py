"""Make a single candidate only after every authorized cast member succeeds."""

import re
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

import agent_jobs
import project_cut
import voice_workbench as wb
from auto6 import save
from core import ff


def validate(key, row):
    import local_voice
    from voice_suite import check_request

    check_request(row)
    cast = row.get("cast")
    role = str(row.get("role", ""))
    names = list(dict.fromkeys(x.strip() for x in re.split("[、+＋]", role) if x.strip()))
    if not (isinstance(cast, list) and 2 <= len(cast) == len(names) <= 12):
        raise ValueError("合读需要为 2 至 12 个角色逐一指定音色。")
    checked = []
    for name, item in zip(names, cast, strict=True):
        if (
            len(name) > 32
            or not isinstance(item, dict)
            or item.get("role") != name
            or not item.get("cloneId")
        ):
            raise ValueError("合读角色及顺序已变化，请重新分配音色。")
        check_request(item)
        v = local_voice.load(key, item["cloneId"])
        if v.get("archived"):
            raise ValueError(name + " 的音色已归档，请先恢复或重新选择。")
        checked.append(dict(role=name, cloneId=v["id"], engine=v["engine"]))
    return checked


def render(b, lock):
    import local_voice

    key, text = b["key"], b.get("text")
    if b.get("confirmed") is not True or not isinstance(text, str) or not re.search(r"\w", text):
        raise ValueError("请确认合读授权，核对台词后再开始。")
    with lock:
        project_cut.load(key)
        cast = validate(key, b)
    with tempfile.TemporaryDirectory(prefix="chorus-", dir=agent_jobs.folder(key)) as folder:
        inputs = []
        for i, member in enumerate(cast):
            stem = Path(folder) / f"{i}.wav"
            take = dict(
                op="speakClone",
                key=key,
                confirmed=True,
                **member,
                text=text,
                shot=b.get("shot", ""),
                words=b.get("words", ""),
                style="",
                free=bool(b.get("free")),
            )
            if "fit" in b:
                take["fit"] = b["fit"]
            local_voice.handle(take, lock, stem=stem)
            inputs.extend(["-i", str(stem)])
        mix = Path(folder) / "ensemble.wav"
        subprocess.run(
            [
                ff,
                "-nostdin",
                "-v",
                "error",
                *inputs,
                "-filter_complex",
                f"amix=inputs={len(cast)}:duration=longest:normalize=1:dropout_transition=0",
                "-ar",
                "48000",
                "-ac",
                "1",
                "-c:a",
                "pcm_s16le",
                str(mix),
            ],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            check=True,
            capture_output=True,
            timeout=90,
        )
        with lock:
            project_cut.load(key)
            if validate(key, b) != cast:
                raise ValueError("合读角色有变动，请核对。")
            uid = uuid.uuid4().hex
            path = agent_jobs.folder(key) / uid
            path.mkdir()
            dest = path / ("ensemble-" + uid[:10] + ".wav")
            wb.frame_aligned_take(mix, dest)
            media = agent_jobs.register(key, dest)
            job = dict(
                project=key,
                job=uid,
                role=b["role"],
                kind="voice",
                shot=b.get("shot", ""),
                text=text,
                engine="ensemble",
                cast=cast,
                castKey="+".join(v["cloneId"] for v in cast),
                referenceId="",
                style="",
                segments=[],
                status="ready",
                free=bool(b.get("free")),
                uid=media["id"],
                stamp=media["stamp"],
                created=time.time(),
                duration=media["duration"],
            )
            save(path / "request.json", job)
            return dict(uid=media["id"], job=uid)
