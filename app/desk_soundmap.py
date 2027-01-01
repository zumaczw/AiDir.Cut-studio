"""Import a local narration or a contiguous edit list as a previewed A1 edit."""

import copy
import csv
import math
import re
from pathlib import Path

import core
import edit_grid
import integrated
import post_tools
import project_cut
from auto6 import studio, version

AUDIO = (".wav", ".mp3", ".aac", ".m4a", ".flac")


def local(text):
    path = Path(str(text).strip().strip('"'))
    if not path.is_absolute() or not re.fullmatch("[a-zA-Z]:", path.drive) or not path.exists():
        raise ValueError("请选择本机音频或配音剪辑点 CSV 的完整路径")
    path = path.resolve(strict=True)
    if not re.fullmatch("[a-zA-Z]:", path.drive):
        raise ValueError("只允许本机文件")
    return path


def parse(path, base):
    if path.suffix.lower() != ".csv":
        if path.suffix.lower() not in AUDIO:
            raise ValueError("请选择 WAV、MP3、AAC、M4A、FLAC 或配音剪辑点 CSV")
        return [(path, 0, None, 0)]
    if path.stat().st_size > 2_000_000:
        raise ValueError("剪辑点文件过大，请分批处理")
    root = local(base) if base else path.parent
    if not root.is_dir():
        raise ValueError("来源目录无效")
    header = ["来源", "源入秒", "源出秒", "试听入秒", "试听出秒"]
    rows = []
    expected = 0
    with path.open(encoding="utf-8-sig", newline="") as file:
        table = csv.DictReader(file)
        if not all(k in (table.fieldnames or []) for k in header):
            raise ValueError("CSV 需要 " + "、".join(header))
        for i, row in enumerate(table, 2):
            if len(rows) >= 500:
                raise ValueError("单次最多 500 行配音")
            src = Path((row["来源"] or "").strip())
            if src.drive or src.root or ".." in src.parts or src.suffix.lower() not in AUDIO:
                raise ValueError(f"第 {i} 行请填写目录内音频的相对路径")
            src = (root / src).resolve()
            if not src.is_relative_to(root) or not src.is_file():
                raise ValueError(f"第 {i} 行来源音频位置无效")
            try:
                left, right, a, z = [float(row[k]) for k in header[1:]]
            except (ValueError, TypeError) as e:
                raise ValueError(f"第 {i} 行时间不是秒数") from e
            if not (
                0 <= left < right
                and 0 <= a < z <= 3600
                and all(math.isfinite(v) for v in (left, right))
                and abs(right - left - (z - a)) < 0.04
            ):
                raise ValueError(f"第 {i} 行源时长与目标区间不匹配")
            start, end = round(a * 30), round(z * 30)
            if start != expected or end <= start:
                raise ValueError(f"第 {i} 行请按连续时间顺序排列，第一条从 0 秒开始")
            expected = end
            rows.append((src, start, end - start, round(left * 30)))
    if not rows:
        raise ValueError("剪辑点文件为空")
    return rows


def plan(s, b):
    source = local(b.get("path", ""))
    if not source.is_file():
        raise ValueError("请选择文件")
    rows = parse(source, b.get("base", ""))
    core.probe = __import__('pathlib').Path(__import__('shutil').which('ffprobe') or 'ffprobe.exe')
    media = {
        Path(a["path"]): a
        for a in core.scan(list(dict.fromkeys(r[0] for r in rows)))
        if a["type"] == "audio"
    }
    old = s.get("layers", [])
    exists = bool(s.get("voiceId")) or any(x["track"] == "A1" for x in old)
    if exists and not b.get("replace"):
        raise ValueError("当前 A1 已有声音。请确认是否允许替换 A1。")
    slots, total = edit_grid.spans(s)
    prior = [t for _, t in edit_grid.occupied(s).get("A1", [])]
    s["layers"] = [x for x in old if x["track"] != "A1"]
    s.pop("voiceId", None)
    result = []
    for path, at, n, offset in rows:
        a = media.get(path)
        if not a:
            raise ValueError("无法读取音频 " + path.name)
        n = n if n is not None else int(a["duration"] * 30 + 0.03)
        if n < 1 or n + offset > int(a["duration"] * 30 + 0.03):
            raise ValueError(path.name + " 的源区间超出文件")
        if not any(i["id"] == a["id"] for i in s["assets"]):
            s["assets"].append(a)
        result.append(
            dict(
                assetId=a["id"], name=a["name"], stamp=a["stamp"], frame=at, frames=n, source=offset
            )
        )
    length = result[-1]["frame"] + result[-1]["frames"]
    if any(v["locked"] and slots[v["id"]][0] < max([length, *prior]) for v in s["shots"]):
        raise ValueError("配音替换范围包含锁定镜头，请先核对")
    if length != total and b.get("follow"):
        post_tools.apply(s, dict(op="retime", frames=length), {})
    elif length > total:
        raise ValueError("所选配音比画面长，请选择按配音调整画面时长或先补充视频")
    for row in result:
        uid = version(["cue", row])
        s["layers"].append(
            dict(
                uid=uid,
                assetId=row["assetId"],
                start=row["frame"] / 30,
                duration=row["frames"] / 30,
                inSec=row["source"] / 30,
                gain=1,
                role="voice",
                track="A1",
            )
        )
    integrated.validate(s)
    updated, end = edit_grid.spans(s)
    return dict(
        token=version(s),
        rows=result,
        replace=exists,
        total=end,
        length=length,
        shots=[dict(id=k, frame=a, frames=n) for k, (a, n) in updated.items()],
    )


def preview(b, lock):
    with lock:
        _, s = project_cut.load(b["key"])
        if not s or version(s) != b.get("rev"):
            raise ValueError("剪辑已更新，请刷新")
    return plan(copy.deepcopy(s), b)


def apply(s, b):
    if b.get("confirmed") is not True or plan(s, b)["token"] != b.get("token"):
        raise ValueError("音频、剪辑点或原剪辑已改变，请重新预览")
