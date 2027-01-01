"""Cross-project pacing profiles containing timings and optional user-written principles."""

import math
import re
import statistics
import time

from auto6 import read, save, version


def profile(data):
    def seconds(n):
        if type(n) not in (int, float) or not math.isfinite(n) or not 0 <= n <= 600:
            raise ValueError("节奏数据包含无效时间")
        return round(float(n), 4)

    def points(key):
        a = data.get(key, [])
        if not isinstance(a, list) or len(a) > 12000:
            raise ValueError("节奏数据量异常")
        return [seconds(t) for t in a]

    end = seconds(data["seconds"])
    cuts = points("cuts")
    beats = points("beats")
    if (
        len(cuts) < 2
        or cuts[0]
        or cuts[-1] != end
        or any(a >= b for a, b in zip(cuts, cuts[1:], strict=False))
        or any(t > end for t in beats)
    ):
        raise ValueError("请先重新分析完整参考片")
    intervals = [z - a for a, z in zip(cuts, cuts[1:], strict=False)]
    data_out = dict(
        seconds=end,
        cuts=cuts,
        beats=beats,
        median=round(statistics.median(intervals), 3),
        count=len(intervals),
    )
    if data.get("principle"):
        note = str(data["principle"]).strip()[:700]
        if re.search(r"(?:[a-zA-Z]:[\\/]|\\\\|file://)", note, re.I):
            raise ValueError("请只写可复用原则，去掉具体文件路径")
        if note:
            data_out["principle"] = note
    return data_out


def item(root, uid):
    if not isinstance(uid, str) or not re.fullmatch(r"[a-f0-9]{12,64}", uid):
        raise ValueError("请选择节奏")
    p = root / "wip" / "studio-library" / "rhythms" / (uid + ".json")
    if not p.is_file():
        raise ValueError("节奏已变更，请刷新")
    d = read(p)
    if version([d["name"], profile(d)]) != uid:
        raise ValueError("节奏内容有变化，请重新保存")
    return p, d


def handle(root, b, lock):
    path = root / "wip" / "studio-library" / "rhythms"
    action = b.get("action", "list")
    with lock:
        result = {}
        if action in ("save", "learn"):
            if action == "learn":
                import edit_grid
                import integrated
                import project_cut

                _, s = project_cut.load(b["key"])
                if not s or version(s) != b.get("rev") or b.get("confirmed") is not True:
                    raise ValueError("请先确认保存当前剪辑经验")
                integrated.validate(s)
                slots, total = edit_grid.spans(s)
                if total > 18000:
                    raise ValueError("请先截取十分钟以内的版本保存节奏")
                cuts = [x[0] / 30 for x in slots.values()] + [total / 30]
                data = profile(
                    dict(seconds=total / 30, cuts=cuts, beats=[], principle=b.get("principle", ""))
                )
            else:
                data = profile(b["data"])
            name = str(b.get("name", "")).strip()[:60]
            if not name or any(c in name for c in "\\/\r\n"):
                raise ValueError("请填写名称，避免使用文件路径")
            uid = version([name, data])
            path.mkdir(parents=True, exist_ok=True)
            save(path / (uid + ".json"), dict(**data, id=uid, name=name, updated=time.time()))
            result["saved"] = uid
        elif action in ("archive", "restore", "use"):
            file, d = item(root, b["id"])
            if action == "use":
                return dict(**profile(d), images=[], name=d["name"], id=d["id"])
            d["archived"] = action == "archive"
            save(file, d)
        elif action != "list":
            raise ValueError("未识别的节奏操作")
        rows = []
        for f in path.glob("*.json"):
            try:
                _, d = item(root, f.stem)
                rows.append(
                    {
                        k: d.get(k)
                        for k in (
                            "name",
                            "id",
                            "count",
                            "median",
                            "seconds",
                            "updated",
                            "archived",
                            "principle",
                        )
                    }
                )
            except (ValueError, KeyError, TypeError, OSError):
                result["skipped"] = result.get("skipped", 0) + 1
        return dict(result, items=sorted(rows, key=lambda x: x.get("updated") or 0, reverse=True))


def timing(data, root, uid):
    """Map reference percentiles to current boundaries, respecting both locks and source ends."""
    import json

    from production import boundaries

    _, r = item(root, uid)
    spec = data["data"]
    rows = spec["shots"]
    bounds = data["bounds"]
    end = bounds[-1][1]
    proposed = boundaries(len(rows), end, json.dumps(r["cuts"]))
    cuts = [a for a, _ in bounds] + [end]

    def fits(i, duration):
        v = rows[i]
        total = spec["library"][v["pick"]]["seconds"]
        return duration >= 1 and (
            not total or round(30 * v["offset"]) + duration <= int(total * 30 + 0.001)
        )

    changed = 0
    for i in range(1, len(rows)):
        if rows[i - 1]["pinned"] or rows[i]["pinned"]:
            continue
        pos = proposed[i]
        if pos != cuts[i] and fits(i - 1, pos - cuts[i - 1]) and fits(i, cuts[i + 1] - pos):
            cuts[i] = pos
            changed += 1
    return dict(
        bounds=[list(tt) for tt in zip(cuts, cuts[1:], strict=False)],
        offsets=[v["offset"] for v in rows],
        notes=[
            f"{r['name']} · 依参考片镜长比例调整 {changed} 个剪点。"
            "总长不变，锁定镜头和源长度不足的接点保留。"
        ],
    )
